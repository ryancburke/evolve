"""Trusted accounting tests, including a fixed crash fixture."""

import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from evolve.accounting import Budget, COUNTERS, Ledger, recover
from evolve.records import record, replay


class AccountingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "run.db"
        clock = patch("evolve.accounting.time.monotonic_ns", return_value=0)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.limit = Budget(100, 4, 5, 6, 70, 80)
        self.run = Ledger(self.path, self.limit)
        self.addCleanup(self.run.close)

    def report(self):
        self.run.close()
        return recover(self.path)

    def test_integer_contract(self):
        for bad in (-1, True, 0.1, "1"):
            with self.assertRaises(ValueError):
                Budget(1, usd_micros=bad)
        with self.assertRaises(ValueError):
            self.run.reserve("empty", Budget(0))

    def test_exclusive_owner(self):
        with self.assertRaises(FileExistsError):
            Ledger(self.path, self.limit)

    def test_duplicate_and_out_of_order(self):
        self.assertTrue(self.run.reserve("one", Budget(10, attempts=1)))
        with self.assertRaises(ValueError):
            self.run.reserve("one", Budget(10))
        with self.assertRaises(ValueError):
            self.run.reserve("two", Budget(10))
        with self.assertRaises(ValueError):
            self.run.settle("two", "completed")
        with self.assertRaises(ValueError):
            self.run.finish()
        self.run.settle("one", "failed")
        with self.assertRaises(ValueError):
            self.run.reserve("one", Budget(10))
        with self.assertRaises(ValueError):
            self.run.settle("one", "failed")
        self.assertEqual(self.report()["spent"]["attempts"], 1)

    def test_all_dimensions_exhaust_independently(self):
        for name in COUNTERS:
            path = self.path.with_name(name)
            with closing(Ledger(path, self.limit)) as run:
                request = Budget(10, **{name: getattr(self.limit, name) + 1})
                self.assertFalse(run.reserve("denied", request))
                with self.assertRaises(ValueError):
                    run.reserve("retry", Budget(1))
            report = recover(path)
            self.assertEqual(report["blocked"], [name])
            self.assertEqual(report["status"], "exhausted")
            self.assertFalse(any(report["held"].values()))
            self.assertFalse(any(report["spent"].values()))

    def test_reservation_expired_before_dispatch(self):
        self.clock.side_effect = [0, 11, 12]
        self.assertFalse(self.run.reserve("slow", Budget(10, tokens=70)))
        report = self.report()
        self.assertEqual(report["results"]["slow"]["kind"], "timeout")
        self.assertEqual(report["results"]["slow"]["released"]["tokens"], 70)
        self.assertEqual(report["spent"]["tokens"], 0)

    def test_idle_time_counts(self):
        self.clock.return_value = 90
        self.assertFalse(self.run.reserve("late", Budget(11, attempts=1)))
        report = self.report()
        self.assertEqual(report["blocked"], ["wall_ns"])
        self.assertEqual(report["denied"]["id"], "late")
        self.assertEqual(report["remaining"]["wall_ns"], 10)
        self.assertEqual(report["remaining"]["attempts"], 4)

    def test_refund_and_exact_fit(self):
        self.assertTrue(self.run.reserve("one", self.limit))
        self.clock.return_value = 20
        self.run.settle("one", "completed", observation="fixture-1",
                        tokens=20, usd_micros=15, attempts=1)
        self.assertTrue(self.run.reserve("two", Budget(80, 3, 0, 0, 50, 65)))
        self.clock.return_value = 100
        self.run.settle("two", "failed")
        self.run.finish()
        report = self.report()
        self.assertEqual(report["status"], "completed")
        self.assertFalse(any(report["remaining"].values()))
        self.assertEqual(report["results"]["one"]["observation"], "fixture-1")
        self.assertEqual(report["results"]["one"]["released"]["usd_micros"], 65)

    def test_terminal_attempts(self):
        for outcome in ("cancelled", "timeout", "failed"):
            self.run.reserve(outcome, Budget(5, attempts=1, evaluations=5))
            self.run.settle(outcome, outcome, evaluations=0)
        self.run.finish()
        report = self.report()
        self.assertEqual(report["spent"]["attempts"], 3)
        self.assertEqual(report["remaining"]["evaluations"], 5)
        for key, result in report["results"].items():
            self.assertEqual(result["kind"], key)
            self.assertIsNone(result["observation"])

    def test_timeout_overrun(self):
        self.run.reserve("slow", Budget(5))
        self.clock.return_value = 6
        self.assertEqual(self.run.settle("slow", "completed", observation="late"), "overrun")
        report = self.report()
        self.assertEqual(report["results"]["slow"]["kind"], "timeout")
        self.assertIsNone(report["results"]["slow"]["observation"])

    def test_counter_overrun_is_charged(self):
        self.run.reserve("cost", Budget(5, tokens=1))
        self.assertEqual(self.run.settle("cost", "completed", tokens=75), "overrun")
        with self.assertRaises(ValueError):
            self.run.reserve("retry", Budget(1))
        report = self.report()
        self.assertEqual(report["spent"]["tokens"], 75)
        self.assertEqual(report["remaining"]["tokens"], 0)

    def test_interruption_after_observation(self):
        path = self.path.with_suffix(".jsonl")
        self.run.reserve("fixture", Budget(40, evaluations=1))
        record(path, 7)
        self.assertEqual(replay(path)["failures"], [])
        self.run.settle("fixture", "completed", observation=path.name)
        report = self.report()
        self.assertEqual(report["status"], "interrupted")
        self.assertIsNone(report["incomplete"])
        self.assertEqual(report["results"]["fixture"]["observation"], path.name)

    def test_process_exit_and_idempotent_recovery(self):
        path = self.path.with_name("crash.db")
        child = subprocess.run(
            [sys.executable, "-E", "-S", "-B", "-m", "tests.test_accounting", str(path)],
            cwd=Path(__file__).resolve().parents[1], timeout=15, check=False,
        )
        self.assertEqual(child.returncode, 23)
        before = path.read_bytes()
        report = recover(path)
        self.assertEqual(report, recover(path))
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(report["status"], "interrupted")
        self.assertEqual(report["incomplete"], "pending")
        self.assertEqual(report["held"]["tokens"], 8)
        self.assertEqual(report["remaining"]["tokens"], 0)
        self.assertEqual(list(report["results"]), ["done"])

    def test_atomic_rollback(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TRIGGER reject_head BEFORE INSERT ON head
                          BEGIN SELECT RAISE(ABORT, 'fixture'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.run.reserve("lost", self.limit)
        report = self.report()
        self.assertEqual(report["status"], "interrupted")
        self.assertIsNone(report["incomplete"])

    def test_settlement_rollback_keeps_hold(self):
        self.run.reserve("pending", self.limit)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TRIGGER reject_head BEFORE INSERT ON head
                          BEGIN SELECT RAISE(ABORT, 'fixture'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.run.settle("pending", "completed", observation="lost", tokens=0)
        report = self.report()
        self.assertEqual(report["held"], report["limit"])
        self.assertFalse(report["results"])

    def test_corruption(self):
        self.run.reserve("pending", self.limit)
        self.run.close()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE events SET payload='{}' WHERE seq=2")
            db.commit()
        with self.assertRaises(ValueError):
            recover(self.path)

    def test_missing_tail(self):
        self.run.reserve("pending", self.limit)
        self.run.close()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("DELETE FROM events WHERE seq=2")
            db.commit()
        with self.assertRaises(ValueError):
            recover(self.path)


if __name__ == "__main__":
    # Only the named trusted crash test invokes this fixed fixture.
    ledger = Ledger(Path(sys.argv[1]), Budget(60_000_000_000, tokens=10))
    if ledger.reserve("done", Budget(10_000_000_000, tokens=2)):
        ledger.settle("done", "completed", observation="fixture")
    if ledger.reserve("pending", Budget(10_000_000_000, tokens=8)):
        os._exit(23)
