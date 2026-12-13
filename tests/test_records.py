import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from evolve.records import record, replay


class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.path = cls.root / "fixture.jsonl"
        record(cls.path, 7)
        cls.raw = cls.path.read_bytes()

    def test_replay_without_baselines(self):
        with patch("evolve.records.counter", side_effect=AssertionError), \
                patch("evolve.records.repeated_count", side_effect=AssertionError):
            for _ in range(2):
                self.assertEqual(replay(self.path), {"observations": 70, "failures": []})

    def test_repeat_and_golden_digest(self):
        copy = self.root / "repeat"
        record(copy, 7)
        self.assertEqual(copy.read_bytes(), self.raw)
        self.assertEqual(sha256(self.raw).hexdigest(), "1f55e42b042aa7e7022bbf3d767f98216d34b189c9e841692621e8b5d81632ec")

    def test_existing_file_preserved(self):
        with self.assertRaises(FileExistsError):
            record(self.path, 8)
        self.assertEqual(self.path.read_bytes(), self.raw)

    def test_invalid_seeds(self):
        path = self.root / "invalid"
        for bad in (-1, 2**64, False, "7"):
            with self.assertRaises(ValueError):
                record(path, bad)
        self.assertFalse(path.exists())

    def test_invalid_archive(self):
        path = self.root / "bad"
        lines = self.raw.splitlines(keepends=True)
        for bad in (b"", self.raw[:-1], b"".join(lines[:-1]), self.raw + b"\n",
                    self.raw.replace(b"fixture-run/v1", b"fixture-run/v2"),
                    self.raw.replace(b'"pass"', b'"bins"', 1),
                    self.raw.replace(b'"output":[0', b'"output":[1', 1),
                    self.raw.replace(lines[1], lines[2]), self.raw.replace(lines[2], b"")):
            self.assertNotEqual(bad, self.raw)
            path.write_bytes(bad)
            with self.assertRaises(ValueError):
                replay(path)

    def test_failed_comparator_preserved(self):
        path = self.root / "wrong"
        with patch("evolve.records.counter", return_value=[]):
            record(path, 7)
        report = replay(path)
        self.assertEqual(len(report["failures"]), 32)
        self.assertEqual(report["failures"][0], ["empty", "counter", "length"])
