"""Offline checks. No process, daemon or guest is required by these tests."""

import json
import unittest
from unittest.mock import patch

from evolve import isolation as iso


def inspected():
    return {
        "HostConfig": {
            **iso.HOST, "SecurityOpt": ["no-new-privileges", "seccomp=" + json.dumps(iso.FILTER)],
            "LogConfig": {"Type": "none"}, "RestartPolicy": {"Name": "no"},
            "Binds": [], "CapAdd": [], "Devices": [], "PortBindings": {},
            "VolumesFrom": [], "DeviceRequests": [],
        },
        "Config": {"User": "65534:65534", "OpenStdin": False, "Env": []},
        "Mounts": [], "Image": "pinned", "State": {"Status": "created"},
        "Path": "/usr/bin/cat", "Args": ["/proc/self/status"],
    }


class IsolationTests(unittest.TestCase):
    def test_guest_mounts(self):
        rows = ["ext4 /dev/vda1", "cgroup2 cgroup2"]
        iso.check_mounts(rows)
        for extra in ("virtiofs mount0", "9p home", "fuse.sshfs home", "nfs remote",
                      "ext4 /host", "unknown unknown"):
            with self.assertRaises(RuntimeError):
                iso.check_mounts(rows + [extra])
        with self.assertRaises(RuntimeError):
            iso.check_mounts([])

    def test_image_pin(self):
        image = {"Config": {}, "RootFS": {"Layers": [iso.LAYER]}, "Architecture": "arm64",
                 "Os": "linux", "Id": "sha256:" + "0" * 64}
        iso.check_image(image)
        for change in ({"RootFS": {"Layers": ["other"]}}, {"Config": {"Env": ["A=B"]}},
                       {"Id": "latest"}):
            with self.assertRaises(RuntimeError):
                iso.check_image(image | change)

    def test_policy_drift(self):
        iso.check_container(inspected(), "pinned", "status")
        for field, value in (("NetworkMode", "bridge"), ("ReadonlyRootfs", False),
                             ("Privileged", True), ("CapDrop", []), ("CapAdd", ["SYS_ADMIN"]),
                             ("PidsLimit", -1), ("Memory", 0), ("NanoCpus", 0),
                             ("MemorySwap", -1), ("SecurityOpt", ["seccomp=unconfined"]),
                             ("Binds", ["/tmp:/tmp"]), ("PidMode", "host")):
            obj = inspected()
            obj["HostConfig"][field] = value
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                iso.check_container(obj, "pinned", "status")

    def test_worker_drift(self):
        for field, value in (("Env", ["CANARY=1"]), ("User", "0"), ("OpenStdin", True)):
            obj = inspected()
            obj["Config"][field] = value
            with self.assertRaises(RuntimeError):
                iso.check_container(obj, "pinned", "status")
        for change in ({"Mounts": ["socket"]}, {"Image": "changed"}, {"Args": ["other"]}):
            with self.assertRaises(RuntimeError):
                iso.check_container(inspected() | change, "pinned", "status")

    def test_worker_mount_and_environment(self):
        root = "1 0 0:1 / / ro - overlay overlay rw"
        iso.check_worker_mounts(root)
        for extra in ("2 1 0:2 / /host ro - virtiofs mount0 ro",
                      "2 1 0:2 / /dev/other rw - ext4 /dev/vda rw"):
            with self.assertRaises(RuntimeError):
                iso.check_worker_mounts(root + "\n" + extra)
        with self.assertRaises(RuntimeError):
            iso.check_result("environment", 0, "PATH=/bin\0HOSTNAME=box\0HOME=/\0CANARY=x", "")

    def test_bad_evidence(self):
        for probe, code, out in (("limits", 0, "max"), ("network", 0, "lo: 0\neth0: 1"),
                                 ("socket", 0, ""), ("readonly", 0, ""), ("stdout", 0, ""),
                                 ("stderr", "stdout", ""), ("deadline", 0, "")):
            with self.assertRaises(RuntimeError):
                iso.check_result(probe, code, out, "")

    def test_reject_unknown_probe(self):
        with patch.object(iso, "_control") as control, self.assertRaises(KeyError):
            iso._trial("unknown", "image", "profile", lambda **kw: None)
        control.assert_not_called()

    def test_cancellation_cleanup(self):
        with patch.object(iso, "_control", side_effect=KeyboardInterrupt), \
                patch.object(iso, "cleanup") as cleanup, self.assertRaises(KeyboardInterrupt):
            iso._trial("status", "image", "profile", lambda **kw: None)
        cleanup.assert_called_once()

    def test_reject_unowned_container(self):
        with patch.object(iso, "_control", side_effect=["a" * 64, "/other"]) as control, \
                self.assertRaises(RuntimeError):
            iso.cleanup(lambda **kw: None)
        self.assertEqual(control.call_count, 2)

    def test_cleanup_must_prove_empty(self):
        with patch.object(iso, "_control", side_effect=["", "leftover"]), \
                self.assertRaises(RuntimeError):
            iso.cleanup(lambda **kw: None)
