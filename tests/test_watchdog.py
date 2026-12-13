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
                    patch.object(guard.os, "write"), patch.object(guard, "wait_for_end"), \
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
