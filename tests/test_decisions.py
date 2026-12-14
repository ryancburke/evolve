"""Offline-only checks for the Phase 4B planner and synthetic decision records."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from evolve import decisions as d
from evolve.accounting import Budget, Ledger, recover
from evolve.planning import DIMENSIONS, PILOT, SECOND, project, shortfall, total


class PlanningTests(unittest.TestCase):
    def test_infeasible_before_spending(self):
        plan = project()
        self.assertEqual(plan.status, "infeasible")
        self.assertEqual(plan.blocked, ("wall_ns",))
        self.assertEqual(plan.admitted, 0)
        self.assertEqual(plan.remaining, PILOT)
        self.assertEqual(plan.preparation, Budget(965 * SECOND, evaluations=55, launches=55))
        self.assertEqual(plan.protected, Budget(1114 * SECOND, evaluations=62, launches=62))
        self.assertEqual(plan.attempt, Budget(329 * SECOND, 1, 12, 12, 10240))
        self.assertEqual(total(plan.preparation, plan.attempt, plan.protected).wall_ns,
                         2408 * SECOND)

    def test_no_silent_expansion(self):
        for limit in (replace(PILOT, wall_ns=1800 * SECOND + 1), replace(PILOT, usd_micros=1)):
            with self.assertRaises(ValueError):
                project(limit)
        with self.assertRaises(ValueError):
            project(synthetic=1)

    def test_independent_dimensions(self):
        one = Budget(10, 1, 2, 2, 5, 8)
        tail = Budget(20, 0, 3, 3, 2, 1)
        enough = total(one, tail)
        self.assertFalse(shortfall(enough, one, tail))
        for key in DIMENSIONS:
            missing = replace(enough, **{key: getattr(enough, key) - 1})
            if key != "wall_ns":
                missing = replace(missing, wall_ns=1800 * SECOND)
            self.assertEqual(shortfall(missing, one, tail), (key,))

    def test_early_stop_even_when_fourth_action_fits_alone(self):
        plan = project(synthetic=True)
        self.assertEqual(plan.admitted, 3)
        self.assertEqual(plan.remaining.wall_ns, 667 * SECOND)
        self.assertFalse(shortfall(plan.remaining, plan.attempt))
        self.assertFalse(shortfall(plan.remaining, plan.protected))
        self.assertEqual(shortfall(plan.remaining, plan.attempt, plan.protected), ("wall_ns",))
        self.assertEqual(plan.remaining.tokens, 20480)

    def test_exact_tail_and_one_unit_short(self):
        p = project(synthetic=True)
        minimum = total(p.preparation, p.attempt, p.protected)
        exact = project(minimum, synthetic=True)
        self.assertEqual(exact.remaining, exact.protected)
        self.assertEqual(exact.admitted, 1)
        for key in DIMENSIONS:
            if getattr(minimum, key):
                lower = replace(minimum, **{key: getattr(minimum, key) - 1})
                refused = project(lower, synthetic=True)
                self.assertEqual(refused.status, "infeasible")
                self.assertEqual(refused.blocked, (key,))


class PolicyTests(unittest.TestCase):
    def rows(self, case="select"):
        return tuple(d._fixture(case, i) for i in range(1, 4))

    def test_exact_tie_earliest_with_same_public_rounding(self):
        rows = self.rows()
        self.assertEqual([r.statistic for r in rows], ["11041/10000", "5521/5000", "5521/5000"])
        self.assertEqual([d.feedback("select", r)["speedup_hundredths"] for r in rows],
                         [110, 110, 110])
        self.assertEqual(d.select("select", rows), rows[1])

    def test_incorrect_rejected_and_parity_abstain(self):
        rows = self.rows("abstain")
        self.assertTrue(rows[2].correct)
        self.assertEqual(rows[2].statistic, "1")
        self.assertIsNone(d.select("abstain", rows))
        for row in rows[:2]:
            self.assertNotIn("speedup_hundredths", d.feedback("abstain", row))

    def test_incomplete_and_slower_do_not_win(self):
        rows = self.rows("mixed")
        self.assertEqual(rows[0].reason, "incomplete")
        self.assertEqual(d.select("mixed", rows), rows[2])

    def test_invalid_evidence_invalidates_selection(self):
        a, b, c = self.rows()
        for change in (dict(attempt=True), dict(correct=1), dict(source_sha256=c.source_sha256),
                       dict(statistic="1.10"), dict(development_sha256=None),
                       dict(development_sha256=b.development_sha256), dict(pairs=()),
                       dict(pairs=a.pairs[:-1]), dict(pairs=((1, 0),)*5),
                       dict(pairs=((True, 1),)*5), dict(pairs=((1000001, 1),)*5),
                       dict(correct=False, reason="incorrect")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                d.select("select", (replace(a, **change), b, c))

    def test_attempt_sequence(self):
        a, b, c = self.rows()
        for invalid in ((a, b), (a, a, b), (a, c, b), (a, b, c, c)):
            with self.assertRaises(ValueError):
                d.select("select", invalid)

    def test_rehashed_favourable_replacement_rejected(self):
        a, b, c = self.rows()
        pairs = ((2, 1),) * 5
        later = replace(c, pairs=pairs, statistic="2",
                        development_sha256=d._reference(c.source_sha256, pairs))
        with self.assertRaises(ValueError):
            d.select("select", (a, b, later))
        with self.assertRaises(ValueError):
            d.feedback("select", later)

    def test_private_sentinels_excluded_from_history(self):
        forbidden = ("sealed_input", "seed", "confirmation", "statistic_private",
                     "evaluator", "stdout", "stderr", "stack", "credential", "diagnostic")
        sentinels = {k: "NEVER_SEND_" + k for k in forbidden}
        history = []
        for row in self.rows("abstain"):
            # Simulate private fields even if a future internal record grows.
            for k, v in sentinels.items():
                object.__setattr__(row, k, v)
            history.append(d.feedback("abstain", row))
        self.assertEqual(history, [
            {"attempt": 1, "outcome": "rejected"},
            {"attempt": 2, "outcome": "incorrect"},
            {"attempt": 3, "outcome": "development_valid", "speedup_hundredths": 100}])
        self.assertNotIn("NEVER_SEND", json.dumps(history))
        self.assertLess(len(d._line(history)), 256)

    def test_private_data_in_allowed_fields_fails_closed(self):
        rejected = self.rows("abstain")[0]
        for field in ("reason", "attempt", "statistic", "source_sha256"):
            with self.assertRaises(ValueError):
                d.feedback("abstain", replace(rejected, **{field: "NEVER_SEND"}))
        with self.assertRaises(ValueError):
            d.feedback("abstain", replace(rejected, reason="incorrect"))


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "decision"
        self.path = self.root / "decisions.jsonl"
        self.db = self.root / "budget.db"

    def test_independent_portable_examples(self):
        folder = Path(__file__).resolve().parents[1] / "docs/evidence/phase-4b"
        with patch.object(d, "recover", side_effect=AssertionError), \
                patch.object(d, "simulate", side_effect=AssertionError):
            for case, attempt in (("select", 2), ("mixed", 3), ("abstain", None)):
                path = folder / (case + ".jsonl")
                records = d.verify(path, case)
                self.assertEqual(records["lock"]["attempt"], attempt)
                self.assertEqual(records["lock"], d.verify(path, case)["lock"])
                with self.assertRaises(ValueError):
                    d.verify(path, "mixed" if case == "select" else "select")

    def test_substituted_complete_transcript_conflicts_with_ledger(self):
        d.simulate(self.root, "select")
        other = self.root.parent / "other"
        d.simulate(other, "mixed")
        self.path.write_bytes((other / self.path.name).read_bytes())
        with self.assertRaises(ValueError):
            d.replay(self.root, "mixed")

    def test_deterministic_replay_and_accounting(self):
        lock = d.simulate(self.root, "select")
        self.assertEqual(lock["attempt"], 2)
        self.assertEqual(lock["decision"], "selected")
        self.assertEqual(lock["statistic"], "5521/5000")
        self.assertEqual(d.hypothetical_finalist(self.root, "select"), lock["source_sha256"])
        state = recover(self.db)
        self.assertEqual(list(state["results"]), ["attempt-1", "attempt-2", "attempt-3", "lock"])
        self.assertEqual(state["spent"]["attempts"], 3)
        for key in ("launches", "tokens", "evaluations", "usd_micros"):
            self.assertEqual(state["spent"][key], 0)
        with patch.object(Ledger, "reserve", side_effect=AssertionError):
            for _ in range(2):
                self.assertEqual(d.replay(self.root, "select"), lock)
        other = self.root.parent / "second"
        self.assertEqual(d.simulate(other, "select"), lock)
        self.assertEqual((other / self.path.name).read_bytes(), self.path.read_bytes())

    def test_abstention_no_finalist_or_replacement(self):
        lock = d.simulate(self.root, "abstain")
        self.assertEqual(lock["decision"], "abstained")
        for key in ("attempt", "statistic", "development_sha256", "source_sha256"):
            self.assertIsNone(lock[key])
        self.assertEqual(recover(self.db)["spent"]["attempts"], 3)
        with self.assertRaises(ValueError):
            d.hypothetical_finalist(self.root, "abstain")
        with self.assertRaises(FileExistsError):
            d.simulate(self.root, "select")
        self.assertEqual(d.replay(self.root, "abstain"), lock)

    def test_invalid_scenario(self):
        with self.assertRaises(ValueError):
            d.simulate(self.root, "unreviewed")
        self.assertFalse(self.root.exists())

    def test_corruption_order_and_bound(self):
        d.simulate(self.root, "select")
        raw = self.path.read_bytes()
        header, a, b, c, lock = raw.splitlines(keepends=True)
        for altered in (raw[:-1], raw + lock, header + b + a + c + lock,
                        header + a + b + lock + c, header + a + c + lock,
                        raw.replace(b"synthetic-decisions/v1", b"live/v1"),
                        raw.replace(b'"attempt":1', b'"attempt":true'),
                        raw.replace(b'"tokens":51200', b'"tokens":51201'),
                        raw.replace(b'"decision":', b'"extra":1,"decision":'),
                        raw.replace(b'"decision":', b'"decision":0,"decision":'),
                        raw + b" " * d.MAX_BYTES):
            self.assertNotEqual(altered, raw)
            self.path.write_bytes(altered)
            with self.assertRaises(ValueError):
                d.replay(self.root, "select")

    def test_tied_runner_up_and_late_record_rejected(self):
        d.simulate(self.root, "select")
        lines = self.path.read_bytes().splitlines(keepends=True)
        later = json.loads(lines[3])["synthetic_development"]
        lock = json.loads(lines[-1])
        lock.update({k: later[k] for k in ("attempt", "source_sha256", "development_sha256")})
        self.path.write_bytes(b"".join(lines[:-1]) + d._line(lock))
        with self.assertRaises(ValueError):
            d.verify(self.path, "select")
        later.update(attempt=4, statistic="2")
        self.path.write_bytes(b"".join(lines) + d._line(later))
        with self.assertRaises(ValueError):
            d.hypothetical_finalist(self.root, "select")

    def test_missing_evidence_and_confirmation_before_lock(self):
        with self.assertRaises(FileNotFoundError):
            d.hypothetical_finalist(self.root, "select")
        with patch.object(d, "select", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            d.simulate(self.root, "select")
        self.assertEqual(recover(self.db)["incomplete"], "lock")
        with self.assertRaises(ValueError):
            d.hypothetical_finalist(self.root, "select")

    def test_torn_lock_write(self):
        append = d._append

        def torn(stream, event):
            if "decision" in event:
                stream.write(d._line(event)[:40])
                raise OSError("interrupted write")
            return append(stream, event)

        with patch.object(d, "_append", torn), self.assertRaises(OSError):
            d.simulate(self.root, "mixed")
        self.assertEqual(recover(self.db)["held"]["wall_ns"], d.LOCK.wall_ns)
        with self.assertRaises(ValueError):
            d.replay(self.root, "mixed")
        with self.assertRaises(FileExistsError):
            d.simulate(self.root, "mixed")

    def test_complete_bytes_without_settlement_never_grant_credit(self):
        settle = Ledger.settle

        def interrupt(ledger, key, *args, **kwargs):
            if key == "lock":
                raise KeyboardInterrupt
            return settle(ledger, key, *args, **kwargs)

        with patch.object(Ledger, "settle", interrupt), self.assertRaises(KeyboardInterrupt):
            d.simulate(self.root, "select")
        d.verify(self.path, "select")
        before = recover(self.db)
        self.assertEqual(before["incomplete"], "lock")
        for _ in range(2):
            with self.assertRaises(ValueError):
                d.hypothetical_finalist(self.root, "select")
        self.assertEqual(before, recover(self.db))

    def test_local_exhaustion_stops_before_decision(self):
        with patch.object(Ledger, "_elapsed", return_value=d.LOCAL.wall_ns), \
                patch.object(d, "_fixture", side_effect=AssertionError), self.assertRaises(RuntimeError):
            d.simulate(self.root, "mixed")
        self.assertEqual(recover(self.db)["status"], "exhausted")
        with self.assertRaises(ValueError):
            d.replay(self.root, "mixed")

    def test_lost_closure_blocks_finalist(self):
        with patch.object(Ledger, "finish", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            d.simulate(self.root, "select")
        self.assertEqual(recover(self.db)["status"], "interrupted")
        with self.assertRaises(ValueError):
            d.hypothetical_finalist(self.root, "select")

    def test_attempt_overrun_stops_search(self):
        with patch.object(Ledger, "_elapsed", side_effect=[0, 0, d.ATTEMPT.wall_ns + 1]), \
                self.assertRaises(RuntimeError):
            d.simulate(self.root, "select")
        state = recover(self.db)
        self.assertEqual(state["status"], "overrun")
        self.assertEqual(list(state["results"]), ["attempt-1"])
        self.assertIsNone(state["results"]["attempt-1"]["observation"])
        with self.assertRaises(ValueError):
            d.replay(self.root, "select")
