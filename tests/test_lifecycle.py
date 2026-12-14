"""Synthetic events only. No management calls, signals, workers or elapsed waits."""

import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from evolve.accounting import Budget, Ledger, recover
from evolve.lifecycle import Event, Finding, Lease, replay


LEASE = Lease("a" * 64, "b" * 64, "c" * 64, "d" * 64, "e" * 64, 0, 10, 20)
START = ("armed", "started")
STOP = ("stop_requested", "stopped", "retired")
NORMAL = (*START, "cleaned", *STOP, "settled")


def trace(*kinds, lease=LEASE):
    return tuple(Event(lease, i, kind) for i, kind in enumerate(kinds, 1))


class LifecycleTests(unittest.TestCase):
    def test_normal_history_and_every_interruption_point(self):
        events = trace(*NORMAL)
        expected = (Finding.QUARANTINE, Finding.STOP_REQUIRED, Finding.STOP_REQUIRED,
                    Finding.STOP_REQUIRED, Finding.STOP_REQUESTED, Finding.STOPPED,
                    Finding.RETIRED_HELD, Finding.SETTLED)
        for i, finding in enumerate(expected):
            with self.subTest(length=i):
                self.assertEqual(replay(LEASE, events[:i]), finding)

    def test_loss_requires_external_stop_even_without_guest_or_supervision(self):
        for loss in ("supervisor_lost", "guard_lost", "both_lost", "ssh_lost",
                     "daemon_lost", "guard_and_ssh_lost"):
            with self.subTest(loss=loss):
                self.assertEqual(replay(LEASE, trace(*START, loss)), Finding.STOP_REQUIRED)
                self.assertEqual(replay(LEASE, trace(*START, loss, *STOP)), Finding.RETIRED_HELD)
                self.assertEqual(replay(LEASE, trace(*START, loss, *STOP, "settled")),
                                 Finding.QUARANTINE)

    def test_loss_before_start_and_after_cleanup(self):
        for prefix in (("armed",), (*START, "cleaned")):
            with self.subTest(prefix=prefix):
                self.assertEqual(replay(LEASE, trace(*prefix, "guard_lost", *STOP)),
                                 Finding.RETIRED_HELD)
                self.assertEqual(replay(LEASE, trace(*prefix, "guard_lost", "started")),
                                 Finding.QUARANTINE)

    def test_suspend_sleep_and_unauthorised_resume(self):
        for pause in ("suspended", "host_sleep"):
            self.assertEqual(replay(LEASE, trace(*START, pause, *STOP)), Finding.RETIRED_HELD)
            for event in ("wake", "resume", "started", "cleaned", "restore", "reboot"):
                with self.subTest(pause=pause, event=event):
                    self.assertEqual(replay(LEASE, trace(*START, pause, event, *STOP)),
                                     Finding.QUARANTINE)

    def test_no_inference_from_manager_return_or_missing_process(self):
        for event in ("management_lost", "fence_lost", "stop_failed", "unknown",
                      "command_succeeded", "pid_absent", "timeout", "identity_lost"):
            with self.subTest(event=event):
                events = trace(*START, "guard_lost", "stop_requested", event, "stopped", "retired")
                self.assertEqual(replay(LEASE, events), Finding.QUARANTINE)

    def test_retries_and_rollback_cannot_reopen(self):
        for event in ("stop_requested", "armed", "started", "settled", "rollback"):
            with self.subTest(event=event):
                events = trace(*START, "daemon_lost", "stop_requested", event, "stopped", "retired")
                self.assertEqual(replay(LEASE, events), Finding.QUARANTINE)
        self.assertEqual(replay(LEASE, trace(*NORMAL, "armed")), Finding.QUARANTINE)

    def test_binding_required_at_every_transition(self):
        original = trace(*NORMAL)
        for field in ("owner", "boot", "incarnation", "manifest", "reservation"):
            other = replace(LEASE, **{field: "f" * 64})
            for i, event in enumerate(original):
                with self.subTest(field=field, index=i):
                    changed = (*original[:i], replace(event, lease=other), *original[i + 1:])
                    self.assertEqual(replay(LEASE, changed), Finding.QUARANTINE)
            self.assertEqual(replay(other, original), Finding.QUARANTINE)

    def test_lease_and_clock_validation(self):
        for change in (dict(owner=123), dict(incarnation="evolve-2a"), dict(boot=LEASE.owner),
                       dict(manifest=""), dict(reservation=None), dict(recorded_ns=-1),
                       dict(recorded_ns=False), dict(expires_ns=0), dict(close_ns=10),
                       dict(close_ns=2**63)):
            bad = replace(LEASE, **change)
            with self.subTest(change=change):
                self.assertEqual(replay(bad, trace(*NORMAL, lease=bad)), Finding.QUARANTINE)
        for change in (dict(at_ns=True), dict(at_ns=1.0), dict(at_ns=0), dict(at_ns=2),
                       dict(kind=[]), dict(lease=replace(LEASE, recorded_ns=False)),
                       dict(lease=replace(LEASE, expires_ns=11))):
            events = trace(*NORMAL)
            self.assertEqual(replay(LEASE, (replace(events[0], **change), *events[1:])),
                             Finding.QUARANTINE)

    def test_expiry_and_closure_are_distinct_hard_cutoffs(self):
        for expiry in range(1, 5):
            lease = replace(LEASE, expires_ns=expiry)
            self.assertEqual(replay(lease, trace(*NORMAL, lease=lease)), Finding.QUARANTINE)
        lease = replace(LEASE, expires_ns=3)
        self.assertEqual(replay(lease, trace(*START, "expired", *STOP, lease=lease)),
                         Finding.RETIRED_HELD)
        self.assertEqual(replay(LEASE, trace(*START, "expired")), Finding.QUARANTINE)
        events = trace(*NORMAL)
        for end in (20, 21):
            self.assertEqual(replay(LEASE, (*events[:-1], replace(events[-1], at_ns=end))),
                             Finding.QUARANTINE)

    def test_missing_reordered_or_malformed_proof(self):
        for i in range(len(NORMAL) - 1):
            skipped = NORMAL[:i] + NORMAL[i + 1:]
            swapped = NORMAL[:i] + (NORMAL[i + 1], NORMAL[i]) + NORMAL[i + 2:]
            for history in (skipped, swapped):
                with self.subTest(history=history):
                    self.assertEqual(replay(LEASE, trace(*history)), Finding.QUARANTINE)
        for history in (None, [], (None,), trace("armed") * 8):
            self.assertEqual(replay(LEASE, history), Finding.QUARANTINE)

    @patch("evolve.accounting.time.monotonic_ns", return_value=0)
    def test_normal_retirement_then_settlement(self, clock):
        events = trace(*NORMAL)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "normal.db"
            budget = Budget(LEASE.close_ns, launches=1)
            with closing(Ledger(path, budget)) as ledger:
                self.assertTrue(ledger.reserve(LEASE.reservation, budget))
                self.assertEqual(replay(LEASE, events[:-1]), Finding.RETIRED_HELD)
                clock.return_value = events[-1].at_ns
                ledger.settle(LEASE.reservation, "completed", observation=LEASE.incarnation)
                ledger.finish()
            report = recover(path)
            self.assertEqual(report["status"], "completed")
            self.assertEqual(report["held"]["launches"], 0)
            self.assertEqual(report["spent"]["launches"], 1)
            result = report["results"][LEASE.reservation]
            self.assertEqual(result["observation"], LEASE.incarnation)
            self.assertEqual(result["elapsed"], events[-1].at_ns)
            self.assertEqual(replay(LEASE, events), Finding.SETTLED)

    @patch("evolve.accounting.time.monotonic_ns", return_value=0)
    def test_containment_cannot_settle_an_interrupted_ledger(self, _clock):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "held.db"
            budget = Budget(20, launches=1)
            with closing(Ledger(path, budget)) as ledger:
                self.assertTrue(ledger.reserve(LEASE.reservation, budget))
            before = recover(path)
            self.assertEqual(before["incomplete"], LEASE.reservation)
            self.assertEqual(before["held"]["launches"], 1)
            for _ in range(2):
                self.assertEqual(replay(LEASE, trace(*START, "both_lost", *STOP)),
                                 Finding.RETIRED_HELD)
                self.assertEqual(recover(path), before)
