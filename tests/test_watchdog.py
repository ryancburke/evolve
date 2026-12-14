"""Offline negative cases. No VM, subprocess or daemon is started."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evolve import isolation as iso
from evolve import watchdog as guard


class BoundaryTests(unittest.TestCase):
    def test_guest_target_source_flags_and_propagation(self):
        rows = (iso.POLICY / "guest.mounts").read_text().splitlines()
        for change in ("/host /dev/vda1 ext4 rw shared", rows[0].replace("vda1", "vdb1"),
                       rows[0].replace("rw,", "ro,"), rows[0].replace("shared", "private")):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                iso.check_mounts([change] + rows[1:])
        for drift in (rows[:-1], rows + [rows[0]]):
            with self.assertRaises(RuntimeError):
                iso.check_mounts(drift)

    def test_worker_mask_and_propagation(self):
        cid = "b" * 64
        rows = (iso.POLICY / "worker.mounts").read_text().replace("CID", cid)
        out = "\n".join("1 2 0:3 " + row for row in rows.splitlines())
        for drift in (out.replace(" - ", " shared:9 - ", 1),
                      out.replace("/null /proc", "/ /proc"),
                      out.replace("/sys ro,", "/sys rw,"),
                      out.replace("65536k", "999999k"), out.replace(cid, "f" * 64)):
            with self.assertRaises(RuntimeError):
                iso.check_worker_mounts(drift, cid)

    def test_explicit_fixture_review(self):
        iso.review_gate()
        with patch.dict(iso.PROBES, {"other": ("cat", "/unreviewed")}):
            with self.assertRaises(RuntimeError):
                iso.review_gate()

    def test_seccomp_drift(self):
        with patch.object(iso, "SYSCALLS", iso.SYSCALLS + ["clone3"]):
            with self.assertRaises(RuntimeError):
                iso.review_gate()

    def test_socket_must_be_unix_and_owned(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "socket"
            path.touch(mode=0o600)
            with patch.object(iso, "SOCKET", path), self.assertRaises(RuntimeError):
                iso.socket_identity()

    def test_interlock_precedes_all_host_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "pending"
            marker.touch()
            with patch.object(iso, "PENDING", marker), patch.object(iso, "_control") as call:
                with self.assertRaisesRegex(RuntimeError, "quarantined"):
                    iso.preflight(lambda **fields: None)
                call.assert_not_called()
                self.assertTrue(marker.exists())

    def test_evidence_limit(self):
        with tempfile.TemporaryFile(mode="w+") as log:
            with self.assertRaises(RuntimeError):
                iso.evidence(log, over="X" * 32768)
            self.assertEqual(log.tell(), 0)
            log.seek(262144)
            with self.assertRaises(RuntimeError):
                iso.evidence(log, other=True)


class WatchdogTests(unittest.TestCase):
    def test_pipe_return_loss_and_stall(self):
        read, write = os.pipe()
        with os.fdopen(read) as reader:
            with os.fdopen(write, "wb", buffering=0) as writer:
                self.assertEqual(guard.wait_for_end(reader.fileno(), 0), "watchdog")
                writer.write(b"D")
                self.assertEqual(guard.wait_for_end(reader.fileno(), 0), "returned")
            self.assertEqual(guard.wait_for_end(reader.fileno(), 0), "supervisor_lost")

    def test_pressure_requires_kernel_evidence(self):
        stats = {"cpu.stat": {"nr_throttled": 0}, "memory.events": {"max": 8, "oom_kill": 0}}
        for task in ("cpu", "memory"):
            with self.assertRaises(RuntimeError):
                guard.check_pressure(task, stats, "id", None)
        with patch.object(guard, "_control", return_value="fork rejected by pids controller in "
                          + iso.PARENT + "/other"), self.assertRaises(RuntimeError):
            guard.check_pressure("pids", {}, "id", None)

    def test_parent_caps_only_tighten(self):
        for task in iso.PRESSURE:
            caps = guard.BASE | guard.STRICT[task]
            for k in ("memory.max", "memory.swap.max", "pids.max"):
                self.assertLessEqual(int(caps[k]), int(guard.BASE[k]))
            quota, period = map(int, caps["cpu.max"].split())
            self.assertLessEqual(quota, period)

    def test_command_denied_on_creation_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "pending"
            baseline = ("image", "daemon", [1, 2])
            with patch.object(guard, "PENDING", marker), \
                    patch.object(iso, "preflight", return_value=baseline), \
                    patch.object(guard, "configure", side_effect=RuntimeError), \
                    patch.object(iso, "_create") as create, self.assertRaises(RuntimeError):
                guard.guard("status", iso.digest(json.dumps(baseline).encode()), lambda **kw: None)
            self.assertTrue(marker.exists())
            create.assert_not_called()

    def test_daemon_loss_does_not_authorise_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "pending"
            baseline = ("image", "daemon", [1, 2])
            with patch.object(guard, "PENDING", marker), \
                    patch.object(iso, "preflight", return_value=baseline), \
                    patch.object(guard, "configure"), patch.object(iso, "_create", return_value="f"*64), \
                    patch.object(guard, "_announce"), patch.object(guard, "wait_for_end"), \
                    patch.object(guard, "write_control") as kill, \
                    patch.object(guard, "counters", return_value={"populated": 0}), \
                    patch.object(iso, "socket_identity", return_value=[1, 2]), \
                    patch.object(iso, "_capture", return_value=("deadline", b"", b"")), \
                    patch.object(guard.time, "sleep"), self.assertRaisesRegex(RuntimeError, "daemon"):
                guard.guard("status", iso.digest(json.dumps(baseline).encode()), lambda **kw: None)
            kill.assert_called_once_with("cgroup.kill", "1")
            self.assertTrue(marker.exists())

    def test_wrong_daemon_never_removed(self):
        with patch.object(guard, "write_control"), \
                patch.object(guard, "counters", return_value={"populated": 0}), \
                patch.object(iso, "socket_identity", return_value=(1, 2)), \
                patch.object(iso, "_capture", return_value=(0, b"wrong", b"")), \
                patch.object(iso, "cleanup") as cleanup, self.assertRaises(RuntimeError):
            guard.teardown("id", ("image", "expected", (1, 2)), lambda **kw: None)
        cleanup.assert_not_called()


class EvidenceTests(unittest.TestCase):
    def test_bad_logs(self):
        from evolve.report import read
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "guard.jsonl"
            for data in (b'{"failed":"test"}\n', b'{}', b'[]\n', b' ' * 262145):
                log.write_bytes(data)
                with self.assertRaises(RuntimeError):
                    read(log)

    def test_kernel_denial_requires_exact_cgroup(self):
        message = "cgroup: fork rejected by pids controller in " + iso.PARENT + "/abc"
        saved = {}
        with patch.object(guard, "_control", return_value=message):
            guard.check_pressure("pids", {}, "abc", saved.update)
        self.assertIn("pid_denial", saved)


class DiagnosticProtocolTests(unittest.TestCase):
    """Use real pipes and a temporary ledger. No Docker or guard process."""

    cid = "a" * 64

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.directory = self.root / "run"
        self.enterContext(patch.multiple(iso, ROOT=self.root, PENDING=self.root / "pending",
                                         UNCERTAIN=self.root / "uncertain", ENV={}))
        self.enterContext(patch.object(iso, "_control", side_effect=AssertionError))

    def exercise(self, frame=None, *, status=0, receipt=None, wait_error=None, cancel=False):
        from unittest.mock import MagicMock
        from evolve.accounting import recover

        child = MagicMock(pid=42)
        child.poll.return_value = None
        read, write = os.pipe()
        child.stdout = self.enterContext(os.fdopen(read, "rb"))
        with os.fdopen(write, "wb") as writer:
            writer.write(self.cid.encode() if frame is None else frame)
        with iso.PENDING.open("x") as marker:
            iso.evidence(marker, task="deadline", guard=42)
            iso.evidence(marker, container=self.cid)

        def finish(timeout):
            if wait_error:
                raise wait_error
            with (self.directory / "deadline.jsonl").open("a") as log:
                iso.evidence(log, removed=self.cid, empty=True)
                iso.evidence(log, verified_id=receipt or self.cid, verified_empty=True,
                             trigger="supervisor_lost" if cancel else "returned")
            iso.PENDING.unlink()
            return status

        child.wait.side_effect = finish
        with patch.object(iso, "preflight", return_value=("image", "daemon", (1, 2))), \
                patch.object(iso.subprocess, "Popen", return_value=child) as start, \
                patch.object(iso, "_capture", return_value=("deadline", b"", b""),
                             side_effect=KeyboardInterrupt if cancel else None) as capture:
            if cancel and status == 2:
                with self.assertRaises(iso.VerifiedCancellation):
                    iso.verify(self.directory, deadline_only=True)
            elif frame is not None or status or receipt or wait_error:
                with self.assertRaises((RuntimeError, TimeoutError)):
                    iso.verify(self.directory, deadline_only=True)
            else:
                iso.verify(self.directory, deadline_only=True)
            start.assert_called_once()
            if frame is not None:
                capture.assert_not_called()
            else:
                capture.assert_called_once()
            child.wait.assert_called_once_with(timeout=45)
        return recover(self.directory / "budget.db")

    def check_fenced(self, state):
        self.assertEqual(state["status"], "interrupted")
        self.assertEqual(state["held"]["launches"], 1)
        self.assertEqual(state["incomplete"], "deadline")
        self.assertEqual(state["results"], {})
        self.assertTrue(iso.UNCERTAIN.exists())
        with self.assertRaisesRegex(RuntimeError, "quarantined"):
            iso.preflight(lambda **fields: None)

    def test_premature_guard_eof(self):
        self.check_fenced(self.exercise(b""))

    def test_unknown_completion_is_not_cancellation(self):
        read, write = os.pipe()
        with os.fdopen(read, "rb") as reader, os.fdopen(write, "wb", buffering=0) as writer:
            writer.write(b"DX")
            with self.assertRaisesRegex(RuntimeError, "unexpected supervisor"):
                guard.wait_for_end(reader.fileno(), 0)

    def test_missing_removal_despite_final_claim(self):
        path = self.root / "receipt"
        with path.open("x") as log:
            iso.evidence(log, verified_id=self.cid, verified_empty=True, trigger="returned")
        with self.assertRaisesRegex(RuntimeError, "removal"):
            iso._check_receipt(path, self.cid, False, 0)

    def test_extra_guard_output(self):
        self.check_fenced(self.exercise((self.cid + "X").encode()))

    def test_valid_id_wrong_marker(self):
        self.check_fenced(self.exercise(b"b" * 64))

    def test_guard_wait_failure_survives_late_cleanup(self):
        state = self.exercise(wait_error=TimeoutError())
        iso.PENDING.unlink()  # Simulate the late guard in the temporary profile.
        self.check_fenced(state)

    def test_guard_nonzero_without_pending_marker(self):
        self.check_fenced(self.exercise(status=1))

    def test_wrong_cleanup_receipt(self):
        self.check_fenced(self.exercise(receipt="b" * 64))

    def test_cancel_needs_verified_exit(self):
        self.check_fenced(self.exercise(cancel=True, status=1))

    def test_verified_cancel_settles_without_credit(self):
        state = self.exercise(cancel=True, status=2)
        self.assertEqual(state["results"]["deadline"]["kind"], "cancelled")
        self.assertFalse(iso.quarantined())

    def test_matched_receipt_can_settle(self):
        state = self.exercise()
        self.assertEqual(state["status"], "completed")
        self.assertFalse(iso.quarantined())

    def test_dangling_fence_blocks_preflight(self):
        iso.UNCERTAIN.symlink_to(self.root / "missing")
        with self.assertRaisesRegex(RuntimeError, "quarantined"):
            iso.preflight(lambda **fields: None)

    def test_cleanup_rejects_replaced_or_missing_target_before_removal(self):
        for changed in ("", "b"*64):
            with patch.object(iso, "_control", return_value=changed) as control:
                with self.assertRaisesRegex(RuntimeError, "identity changed"):
                    iso.cleanup(lambda **fields: None, self.cid)
                control.assert_called_once()

    def test_unknown_task_fails_before_preflight(self):
        with patch.object(iso, "preflight", side_effect=AssertionError):
            with self.assertRaisesRegex(RuntimeError, "unknown diagnostic"):
                guard.guard("other", "", None)

    def test_policy_pin_covers_actual_filter_host_and_task_mapping(self):
        for target, change in ((iso.FILTER["syscalls"][0], {"names": iso.SYSCALLS + ["statfs"]}),
                               (iso.HOST, {"ReadonlyRootfs": False}),
                               (iso.TASKS, {"memory": "network"})):
            with patch.dict(target, change), self.assertRaisesRegex(RuntimeError, "policy drift"):
                iso.review_gate()


class CostAuditTests(unittest.TestCase):
    def test_guard_chronology_and_guard_deadline(self):
        from evolve.feasibility import timings
        row = dict(limit_s=0.7, trigger="watchdog", armed_ns=100, elapsed_ns=700000000,
                   kill_ns=10000, empty_at=700010100, verified_ns=710000000)
        self.assertEqual(timings(row, "deadline", "watchdog", None)["teardown_ns"], 9999900)
        for override in (dict(elapsed_ns=699999999), dict(kill_ns=True),
                         dict(empty_at=700000000), dict(verified_ns=700010099),
                         dict(trigger="returned"), dict(limit_s=1)):
            with self.subTest(override=override), self.assertRaises(RuntimeError):
                timings(row | override, "deadline", "watchdog", None)
        with self.assertRaises(RuntimeError):
            timings(row, "deadline", "watchdog", 100000)

    def test_archived_intervals_and_sensitivity(self):
        from evolve import feasibility as costs
        reference = json.loads(costs.REFERENCE.read_bytes())
        audit = json.loads(costs.REFERENCE.with_name("phase-4c.json").read_bytes())
        self.assertEqual(audit["reference_sha256"], iso.digest(costs.REFERENCE.read_bytes()))
        self.assertEqual(audit["suite"], reference["run"])
        self.assertEqual(set(audit["probes"]), set(iso.TASKS))
        self.assertEqual(set(audit["drills"]), set(reference["drills"]))
        for group in ("probes", "drills"):
            for name, row in audit[group].items():
                self.assertEqual(row["trigger_ns"] + row["teardown_ns"], row["verified_ns"])
                self.assertTrue(0 < row["kill_command_ns"] <= row["teardown_ns"])
                if group == "drills":
                    for field in ("trigger_ns", "kill_command_ns", "verified_ns", "trigger"):
                        self.assertEqual(row[field], reference[group][name][field])
                else:
                    self.assertLessEqual(row["verified_ns"], row["ledger_ns"])
        self.assertLessEqual(sum(r["ledger_ns"] for r in audit["probes"].values()), audit["suite_ns"])
        model = costs.sensitivity(audit["probes"])
        self.assertEqual(model, audit["sensitivity"])
        self.assertEqual(model["launches"], 129)
        self.assertEqual(model["max_cycle_ns"], 1585 * 10**9 // 129)
        self.assertGreater(model["ten_second_window_scenario_ns"], model["ceiling_ns"])
