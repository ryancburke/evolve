"""Offline checks for the fixed, reviewed host replication study."""

import gzip
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from evolve import power
from evolve import replication as rep
from evolve.accounting import Budget, recover


class DesignTests(unittest.TestCase):
    def test_seed_separation(self):
        names = ("dev", *rep.SESSIONS)
        self.assertEqual(len(set(map(rep.seed, names))), 6)
        seeds = []
        for name in names:
            plan = list(rep.schedule(name, True))
            self.assertEqual(plan, list(rep.schedule(name, True)))
            for row in plan:
                seeds.extend([row["seed"], *row["warm"].values()])
        self.assertEqual(len(seeds), len(set(seeds)))
        self.assertEqual(len(seeds), 4*387)

    def test_balanced_confirmation_cells(self):
        for name in rep.SESSIONS:
            for block in ("positive", "null"):
                rows = [r for r in rep.schedule(name, True) if r["block"] == block]
                self.assertEqual(Counter(r["order"] for r in rows), {"AB": 15, "BA": 15})
                self.assertGreater(len({tuple(r["segments"]) for r in rows}), 1)
                cells = Counter()
                for r in rows:
                    sets = r["cases"]
                    cells.update(sets["full"]*2 + sets["extra"] + sets["control"])
                self.assertEqual(len(cells), 12)
                self.assertEqual(set(cells.values()), {75})

    def test_unqualified_control_omitted(self):
        self.assertEqual(sum(rep.blocks("s3", False).values()), 45)
        self.assertNotIn("positive", rep.blocks("s1", False))

    def test_checked_control_uses_exact_reviewed_modes(self):
        spec = next(rep.schedule("dev", False))
        small = {k: b"banana" for k in spec["cases"]["full"]}
        warm = dict.fromkeys(rep.SEGMENTS, b"abc")
        with patch.object(rep, "batch", return_value=(small, warm, "digest")), rep.cal.deadline(5):
            row = rep.measure(spec)
        for side in "AB":
            for key, arm in row["arms"][side].items():
                expected = "double-counter" if (side, key) == ("A", "control") else "counter"
                self.assertEqual(arm["mode"], expected)
                self.assertEqual(len(arm["pipe"]), 25)

    def test_weighting_excludes_warmup_and_padding(self):
        spec = next(rep.schedule("s1", True))
        arms = {"A": {k: {"pipe": [999]+[1]*24} for k in rep.SEGMENTS}}
        for k in ("extra", "control"):
            arms["A"][k]["pipe"][4:] = [999]*21
        row = dict(plan=spec, arms=arms)
        self.assertEqual(rep.total(row, "A"), 30)
        for size in rep.cal.SIZES:
            self.assertEqual(rep.total(row, "A", size), 10)


class DecisionTests(unittest.TestCase):
    def test_frozen_boundaries(self):
        self.assertTrue(power.confirm(1.10, 1.00001, True))
        self.assertFalse(power.confirm(1.09999, 1.05, True))
        self.assertFalse(power.confirm(1.10, 1.0, True))
        self.assertIsNone(power.confirm(2, 1.5, False))

    def test_wilson_endpoints(self):
        self.assertAlmostEqual(power.wilson(0, 5)[1], 0.4344824648)
        self.assertAlmostEqual(power.wilson(5, 5)[0], 0.5655175352)
        self.assertEqual(power.wilson(0, 5)[0], 0)
        self.assertEqual(power.wilson(5, 5)[1], 1)
        self.assertAlmostEqual(power.wilson(2, 5)[0], 0.1176207742)
        self.assertIsNone(power.wilson(0, 0))
        with self.assertRaises(ValueError):
            power.wilson(6, 5)

    def test_rate_counts_sessions(self):
        r = power.rate([True, False, None, False, True])
        self.assertEqual((r["conclusive"], r["inconclusive"]), (4, 1))
        self.assertEqual(r["rate"], 0.5)
        self.assertEqual(r["yield_planned"], 0.4)
        self.assertEqual(r["ci95"], power.wilson(2, 4))
        self.assertIsNone(power.rate([None]*5)["rate"])

    def test_serial_dependence(self):
        self.assertAlmostEqual(power.lag([1, 2]*15), -1)
        self.assertEqual(power.lag([1]*30), 0)

    def test_ineligible_block_withholds_every_size(self):
        rows = [object()] * 30
        with patch.object(rep, "drift", return_value=0.11), \
                patch.object(rep, "ratios", return_value=[1.11]*30), \
                patch.object(rep, "total", return_value=1), \
                patch.object(power, "summarize", side_effect=lambda r, s, ok: ok):
            trial = power.trial(rows)
        self.assertFalse(trial["eligible"])
        self.assertEqual(list(trial["sizes"].values()), [False]*4)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.freeze = json.loads((rep.PUBLIC / "freeze.json").read_text())

    def test_exact_replay(self):
        rendered = json.dumps(power.report(), sort_keys=True, indent=2, allow_nan=False)
        self.assertEqual(rendered + "\n", (rep.PUBLIC / "report.json").read_text())

    def test_overlapping_sessions(self):
        original = power.read

        def moved_start(path, name, decision, deep):
            header, rows, footer = original(path, name, decision, deep)
            if name == "s1":
                header["start_ns"] = 1
            return header, rows, footer

        with patch.object(power, "read", side_effect=moved_start), self.assertRaises(ValueError):
            power.report()

    def test_duplicate_invalid_or_incomplete_sessions(self):
        path = rep.PUBLIC / "s1.jsonl.gz"
        with self.assertRaises(ValueError):
            power.read(path, "s2", self.freeze)
        rows = list(map(json.loads, gzip.decompress(path.read_bytes()).splitlines()))
        invalid = self.folder / "bad.gz"
        for change in ("duplicate", "missing", "duration", "status", "seed"):
            body = json.loads(json.dumps(rows[:-1]))
            if change == "duplicate":
                body[3] = body[2]
            elif change == "missing":
                body.pop(3)
            elif change == "duration":
                body[2]["arms"]["A"]["full"]["pipe"][2] = 0
            elif change == "status":
                body[0]["session"] = "invalid"
            else:
                body[0]["seed"] = 123
            data = b"".join(map(rep.cal.canonical, body))
            footer = rows[-1] | {"sha256": rep.cal.sha(data)}
            invalid.write_bytes(gzip.compress(data + rep.cal.canonical(footer)))
            with self.subTest(change=change), self.assertRaises(ValueError):
                power.read(invalid, "s1", self.freeze)

    def test_dev_digest_and_replay(self):
        _, rows, _ = power.read(rep.PUBLIC / "dev.jsonl.gz", "dev", self.freeze)
        self.assertTrue(rep.qualify(rows))
        self.assertEqual(rep.by_order(rows, rep.ratios(rows)), self.freeze["order"])

    def test_failed_calibration_retained_without_votes(self):
        path = rep.PUBLIC / "s1.jsonl.gz"
        header, validation, *rows, footer = map(
            json.loads, gzip.decompress(path.read_bytes()).splitlines())
        body = [header, validation, *rows[:10]]
        for row in body[2:]:
            for segment in row["arms"]["A"].values():
                segment["pipe"] = [t * 2 for t in segment["pipe"]]
        data = b"".join(map(rep.cal.canonical, body))
        footer["spent"]["evaluations"] = 61
        footer.update(status="calibration_failed", sha256=rep.cal.sha(data))
        stopped = self.folder / "stopped.gz"
        stopped.write_bytes(gzip.compress(data + rep.cal.canonical(footer)))
        _, observed, end = power.read(stopped, "s1", self.freeze)
        self.assertEqual(end["status"], "calibration_failed")
        self.assertFalse(rep.calibrated(observed))
        result = power.pooled([None], "all")
        self.assertEqual(result["inconclusive"], 1)
        self.assertIsNone(result["ci95"])

    def test_exhaustion_precedes_work(self):
        with patch.object(rep, "budget", return_value=Budget(1)), \
                patch.object(rep.cal, "validation") as validation:
            status = rep.collect("dev", False, self.folder, self.fail)
            self.assertEqual(status, "exhausted")
            validation.assert_not_called()
        self.assertEqual(recover(self.folder/"budget.db")["status"], "exhausted")

    def test_interruption_preserves_records(self):
        with patch.object(rep.cal, "validation", return_value=10), \
                patch.object(rep.cal, "environment", return_value={"ac": True, "load": 0.1}), \
                patch.object(rep, "measure", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            rep.collect("s1", True, self.folder, lambda row: rep.cal.sha(rep.cal.canonical(row)))
        state = recover(self.folder/"budget.db")
        self.assertEqual(state["status"], "interrupted")
        self.assertEqual(state["results"]["same-0"]["kind"], "cancelled")
        self.assertIsNone(state["results"]["same-0"]["observation"])
