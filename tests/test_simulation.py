"""Offline only. Proposals are opaque data from the reviewed hand cases."""

import hashlib
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import patch

from evolve import simulation as sim
from evolve.accounting import Ledger, recover
from evolve.histogram import PROBLEM


class ProposalTests(unittest.TestCase):
    def test_digest_is_over_exact_immutable_bytes(self):
        proposal = sim.MockProposal(PROBLEM, b"abc")
        self.assertEqual(proposal.digest,
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        self.assertNotEqual(proposal.digest, sim.MockProposal(PROBLEM, b"abc\n").digest)
        with self.assertRaises(FrozenInstanceError):
            proposal.source = b""
        for value in ("abc", bytearray(b"abc"), None):
            with self.assertRaises(TypeError):
                sim.MockProposal(PROBLEM, value)

    def test_only_exact_hand_case_recognised(self):
        fixture = bytes(range(256))
        for task, data, reason in (
            (PROBLEM, fixture, None),
            ("other", fixture, "wrong_task"),
            (PROBLEM, b"", "empty"),
            (PROBLEM, fixture[:-1], "unknown_fixture"),
            (PROBLEM, bytes(32768), "unknown_fixture"),
            (PROBLEM, bytes(32769), "oversize"),
        ):
            with self.subTest(reason=reason):
                self.assertEqual(sim.rejection(sim.MockProposal(task, data), ()), reason)

    def test_transitions_require_reservation_and_block_retry(self):
        ready = sim.Experiment()
        with self.assertRaises(ValueError):
            ready.decide()
        with self.assertRaises(ValueError):
            ready.reserved().reserved()
        state = ready
        for reason in ("empty", "unknown_fixture", "duplicate", "execution_disabled"):
            self.assertEqual(state.stage, sim.Stage.READY)
            pending = state.reserved()
            self.assertEqual(pending.stage, sim.Stage.RESERVED)
            state = pending.decide()
            self.assertEqual(state.history[-1].feedback.reason, reason)
        self.assertEqual(ready.history, ())
        self.assertEqual(state.stage, sim.Stage.BLOCKED)
        for terminal in (sim.Stage.BLOCKED, sim.Stage.EXHAUSTED,
                         sim.Stage.INTERRUPTED, sim.Stage.OVERRUN):
            with self.assertRaises(ValueError):
                sim.Experiment(terminal).reserved()

    def test_no_payload_or_execution_permission(self):
        with self.assertRaises(sim.ExecutionDisabled):
            sim.require_execution()
        with self.assertRaises(TypeError):
            sim.require_execution(sim.MockProposal(PROBLEM, bytes(range(256))))


class SimulationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.run_dir = Path(temp.name) / "trial"
        self.events = self.run_dir / "events.jsonl"
        self.db = self.run_dir / "budget.db"

    def test_complete_rehearsal(self):
        with patch.object(sim, "require_execution", wraps=sim.require_execution) as gate:
            report = sim.simulate(self.run_dir)
            gate.assert_called_once_with()
        self.assertEqual(report["stage"], "execution_blocked")
        self.assertIsNone(report["selection"])
        self.assertIsNone(report["confirmation"])
        self.assertEqual([a["mock_admitted"] for a in report["attempts"]],
                         [False, False, False, True])
        accounting = report["accounting"]
        self.assertEqual(accounting["status"], "completed")
        self.assertEqual(accounting["spent"]["attempts"], 4)
        self.assertFalse(any(accounting["held"].values()))
        for counter in ("evaluations", "launches", "tokens", "usd_micros"):
            self.assertEqual(accounting["limit"][counter], 0)
            self.assertEqual(accounting["spent"][counter], 0)
        lines = self.events.read_bytes().splitlines(keepends=True)
        for i, record in enumerate(report["attempts"], 1):
            self.assertEqual(set(record["feedback"]), {"attempt", "reason"})
            self.assertEqual(record["feedback"]["attempt"], i)
            digest = hashlib.sha256(b"".join(lines[:i+1])).hexdigest()
            self.assertEqual(accounting["results"][f"attempt-{i}"]["observation"], digest)

    def test_replay_is_read_only_and_never_asks_for_execution(self):
        report = sim.simulate(self.run_dir)
        before = self.db.read_bytes(), self.events.read_bytes()
        with patch.object(sim, "require_execution", side_effect=AssertionError), \
                patch.object(sim, "simulate", side_effect=AssertionError):
            self.assertEqual(sim.replay(self.run_dir), report)
            self.assertEqual(sim.replay(self.run_dir), report)
        self.assertEqual(before, (self.db.read_bytes(), self.events.read_bytes()))
        with self.assertRaises(FileExistsError):
            sim.simulate(self.run_dir)

    def test_fixed_transcript_matches_committed_example(self):
        sim.simulate(self.run_dir)
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(self.events.read_bytes(),
                         (root / "docs/evidence/phase-4a.jsonl").read_bytes())

    def test_intact_ledger_with_wrong_observation_rejected(self):
        settle = Ledger.settle

        def wrong_digest(ledger, key, outcome, **usage):
            return settle(ledger, key, outcome, observation="0" * 64)

        with patch.object(Ledger, "settle", wrong_digest), self.assertRaises(ValueError):
            sim.simulate(self.run_dir)
        self.assertEqual(recover(self.db)["status"], "completed")
        with self.assertRaises(ValueError):
            sim.replay(self.run_dir)

    def test_invalid_budget_refused_before_creation(self):
        for cap in (True, 1.0, -1, 5):
            with self.assertRaises(ValueError):
                sim.simulate(self.run_dir, attempts=cap)
        self.assertFalse(self.run_dir.exists())

    def test_denial_precedes_proposal(self):
        with patch.object(sim.Experiment, "decide", side_effect=AssertionError):
            report = sim.simulate(self.run_dir, attempts=0)
        self.assertEqual(report["stage"], "exhausted")
        self.assertEqual(report["attempts"], [])
        self.assertEqual(report["accounting"]["denied"]["id"], "attempt-1")

    def test_rejections_consume_budget(self):
        with patch.object(sim, "require_execution", side_effect=AssertionError):
            report = sim.simulate(self.run_dir, attempts=3)
        self.assertEqual(report["stage"], "exhausted")
        self.assertEqual(report["accounting"]["blocked"], ["attempts"])
        self.assertEqual(report["accounting"]["spent"]["attempts"], 3)
        self.assertEqual(report["attempts"][-1]["feedback"]["reason"], "duplicate")
        self.assertEqual(sim.replay(self.run_dir), report)

    def test_unexpected_gate_return_cannot_enable_execution(self):
        with patch.object(sim, "require_execution", return_value=True), \
                self.assertRaises(RuntimeError):
            sim.simulate(self.run_dir)
        report = sim.replay(self.run_dir)
        self.assertEqual(report["stage"], "interrupted")
        self.assertEqual(report["accounting"]["incomplete"], "attempt-4")
        self.assertEqual(len(report["attempts"]), 3)

    def test_interruption_after_write_before_settlement(self):
        settle = Ledger.settle

        def stop(ledger, key, *args, **kwargs):
            if key == "attempt-2":
                raise KeyboardInterrupt
            return settle(ledger, key, *args, **kwargs)

        with patch.object(Ledger, "settle", stop), self.assertRaises(KeyboardInterrupt):
            sim.simulate(self.run_dir)
        self.assertEqual(len(self.events.read_bytes().splitlines()), 3)
        report = sim.replay(self.run_dir)
        self.assertEqual(report["stage"], "interrupted")
        self.assertEqual(len(report["attempts"]), 1)
        self.assertEqual(report["accounting"]["incomplete"], "attempt-2")
        self.assertEqual(report["accounting"]["held"]["attempts"], 1)
        self.assertEqual(sim.replay(self.run_dir), report)
        self.events.write_bytes(self.events.read_bytes()[:-10])
        self.assertEqual(sim.replay(self.run_dir), report)

    def test_missing_closure_cannot_claim_completion(self):
        with patch.object(Ledger, "finish", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            sim.simulate(self.run_dir)
        report = sim.replay(self.run_dir)
        self.assertEqual(report["stage"], "interrupted")
        self.assertEqual(len(report["attempts"]), 4)
        self.assertFalse(any(report["accounting"]["held"].values()))

    def test_overrun_never_credits_observation(self):
        with patch.object(Ledger, "_elapsed", side_effect=[0, 0, sim.REQUEST.wall_ns + 1]):
            report = sim.simulate(self.run_dir)
        self.assertEqual(report["stage"], "overrun")
        self.assertEqual(report["attempts"], [])
        self.assertEqual(report["accounting"]["spent"]["attempts"], 1)

    def test_corruption_truncation_reordering_and_trailing_data(self):
        sim.simulate(self.run_dir)
        raw = self.events.read_bytes()
        header, first, second, *rest = raw.splitlines(keepends=True)
        for damaged in (raw[:-1], raw + first, raw.replace(b"disabled", b"enabled"),
                        raw.replace(b"duplicate", b"success"), header + second + first + b"".join(rest)):
            self.events.write_bytes(damaged)
            with self.assertRaises(ValueError):
                sim.replay(self.run_dir)
        self.assertEqual(recover(self.db)["status"], "completed")

    def test_wrong_ledger_rejected(self):
        sim.simulate(self.run_dir)
        other = self.run_dir.parent / "other"
        sim.simulate(other, attempts=1)
        self.db.write_bytes((other / "budget.db").read_bytes())
        with self.assertRaises(ValueError):
            sim.replay(self.run_dir)
