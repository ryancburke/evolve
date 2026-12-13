"""Offline controls. No live study or VM required."""

import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from evolve import analysis as stats
from evolve import calibration as cal
from evolve.accounting import Budget, Ledger, recover
from evolve.host_worker import COUNTS, TIME, encode


class CalibrationTests(unittest.TestCase):
    def test_schedule(self):
        plan = list(cal.plan())
        self.assertEqual(list(cal.plan()), plan)
        self.assertEqual(len(plan), 25)
        self.assertEqual(len({r[k] for r in plan for k in ("seed", "warm_seed")}), 50)
        self.assertGreater(len({tuple(r["cases"]) for r in plan}), 20)
        for block, count in cal.BLOCKS.items():
            orders = [r["order"] for r in plan if r["block"] == block]
            self.assertEqual(len(orders), count)
            self.assertEqual(abs(orders.count("AB") - orders.count("BA")), count % 2)

    def test_fixed_workers(self):
        data = b"banana"
        cases = [(data, COUNTS.pack(*cal.oracle(data)))] * 13
        for mode in ("counter", "count", "double-counter", "double-count", "transport"):
            with cal.deadline(5):
                arm = cal.measure(mode, cases)
            self.assertEqual(len(arm["pipe"]), 25)
            self.assertTrue(all(n > 0 for n in arm["pipe"]))
            self.assertEqual(any(arm["call"]), mode != "transport")

    def test_malformed_and_wrong_bins(self):
        for _, output in cal.negatives():
            try:
                reply = TIME.pack(1) + encode(output)
            except ValueError:
                continue
            proc = SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(reply))
            with self.assertRaises(ValueError):
                cal.exchange(proc, b"\0", COUNTS.pack(*cal.oracle(b"\0")), False)

    def test_short_and_invalid_duration(self):
        for reply in (b"", TIME.pack(0) + cal.ZERO, TIME.pack(2**63) + cal.ZERO):
            proc = SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(reply))
            with self.assertRaises(ValueError):
                cal.exchange(proc, b"", cal.ZERO, False)

    def test_paired_arms(self):
        spec = next(cal.plan())
        with patch.object(cal, "inputs", return_value=[b"abc"] * 13), \
                patch.object(cal, "measure", return_value={}) as run:
            cal.pair(spec, None)
        first, second = run.call_args_list
        self.assertIs(first.args[1], second.args[1])
        self.assertEqual([first.args[0], second.args[0]],
                         [cal.methods("selection", None)[a] for a in spec["order"]])

    def test_bootstrap(self):
        # With one AB and one BA every stratified resample includes both.
        self.assertEqual(stats.bootstrap([1, 3], ["AB", "BA"]), [2, 2])
        args = ([1, 2, 3, 4], ["AB", "AB", "BA", "BA"])
        self.assertEqual(stats.bootstrap(*args), stats.bootstrap(*args))
        self.assertEqual(stats.bootstrap(*args), [2, 3])
        with self.assertRaises(ValueError):
            stats.bootstrap([1, 1], ["AB", "AB"])

    def test_bad_samples(self):
        spec = next(cal.plan())
        base = dict(startup=5, pipe=[4] * 25, call=[2] * 25)
        arms = {"A": dict(base, mode="counter"), "B": dict(base, mode="count")}
        row = dict(spec, arms=arms, hashes=[])
        with patch.object(cal, "inputs", return_value=[]):
            stats.check_row(row, spec, None)
            for x in (True, 1.5, 0, -1, 5):
                arms["A"]["call"] = [x] * 25
                with self.assertRaises(ValueError):
                    stats.check_row(row, spec, None)
            with self.assertRaises(ValueError):
                stats.check_row(dict(row, arms={}), spec, None)

    def test_prespecified_gates(self):
        def row(a, b):
            return dict(cases=["x"], arms={"A": {"pipe": [0, a]}, "B": {"pipe": [0, b]}})
        same = [row(100, 100)] * 10
        self.assertTrue(all(cal.gates(same, [row(100, 120)] * 5).values()))
        self.assertFalse(cal.gates(same, [row(100, 119)] * 5)["slow"])
        self.assertFalse(cal.gates([row(106, 100)] * 10, [])["parity"])
        self.assertFalse(cal.gates(same[:5] + [row(112, 112)] * 5, [])["stable"])

    def test_damaged_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "samples"
            for data in (b"", b"{}\n", b"{}\n{}\n{}", b"{" * (cal.MAX_FILE + 1)):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    stats.replay(path)

    def test_budget_exhaustion(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger"
            ledger = Ledger(path, Budget(cal.PAIR_NS * 2, evaluations=1))
            try:
                self.assertFalse(cal.reserved(ledger, "pair", 2, self.fail, self.fail))
            finally:
                ledger.close()
            self.assertEqual(recover(path)["status"], "exhausted")

    def test_interrupted_measurement(self):
        for exc, outcome in ((KeyboardInterrupt, "cancelled"), (TimeoutError, "timeout")):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "ledger"
                ledger = Ledger(path, Budget(cal.PAIR_NS * 2, evaluations=2))
                try:
                    with self.assertRaises(exc):
                        cal.reserved(ledger, "pair", 2, lambda: self.interrupt(exc), self.fail)
                finally:
                    ledger.close()
                item = recover(path)["results"]["pair"]
                self.assertEqual(item["kind"], outcome)
                self.assertIsNone(item["observation"])

    @staticmethod
    def interrupt(exc):
        raise exc


class ArchiveTests(unittest.TestCase):
    path = cal.ROOT / "docs/evidence/phase-3a.jsonl"

    def test_exact_report_replay(self):
        import json
        expected = self.path.with_name("phase-3a-report.json").read_bytes()
        with patch.object(cal, "measure", side_effect=AssertionError):
            result = stats.report(self.path)
        actual = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
        self.assertEqual(actual.encode(), expected)

    def test_incomplete_or_corrupt_run(self):
        lines = self.path.read_bytes().splitlines(keepends=True)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "raw"
            for bad in (lines[:-1], lines[:-2] + lines[-1:], lines + lines[-1:],
                        [lines[0].replace(b"31001", b"31002")] + lines[1:]):
                target.write_bytes(b"".join(bad))
                with self.assertRaises(ValueError):
                    stats.replay(target)

    def test_semantic_drift_with_new_checksum(self):
        import json
        lines = self.path.read_bytes().splitlines(keepends=True)
        row = json.loads(lines[2])
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "raw"
            for patch_row in ({"order": "AA"}, {"cases": row["cases"][::-1]},
                              {"hashes": []}, {"id": "selection-1"}):
                lines[2] = cal.canonical(row | patch_row)
                footer = json.loads(lines[-1])
                footer["sha256"] = cal.sha(b"".join(lines[:-1]))
                target.write_bytes(b"".join(lines[:-1]) + cal.canonical(footer))
                with self.assertRaises(ValueError):
                    stats.replay(target)

    def test_stop_on_interrupted_collection(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "run"
            with patch.object(cal, "subprocess", **{"check_output.return_value": "offline"}), \
                    patch.object(cal, "validation", return_value=10), \
                    patch.object(cal, "environment", return_value={"ac": True, "load": 0.1}), \
                    patch.object(cal, "pair", side_effect=KeyboardInterrupt), \
                    self.assertRaises(KeyboardInterrupt):
                cal.run(directory)
            ledger = recover(directory / "budget.db")
            self.assertEqual(ledger["results"]["selection-0"]["kind"], "cancelled")
            with self.assertRaises(ValueError):
                stats.replay(directory / "timings.jsonl")

    def test_stop_before_dispatch_on_battery(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "run"
            with patch.object(cal, "subprocess", **{"check_output.return_value": "offline"}), \
                    patch.object(cal, "validation", return_value=10), \
                    patch.object(cal, "environment", return_value={"ac": False}), \
                    patch.object(cal, "pair") as pair:
                self.assertEqual(cal.run(directory), "unstable")
                pair.assert_not_called()
            with self.assertRaises(ValueError):
                stats.replay(directory / "timings.jsonl")

    def test_deadline_interrupts_bounded_wait(self):
        import time
        with self.assertRaises(TimeoutError), cal.deadline(0.01):
            time.sleep(0.25)
