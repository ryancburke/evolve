"""Verify the single frozen transcript as bounded data. No candidate loader."""

import hashlib
import json
import stat
import unittest
from importlib.machinery import all_suffixes
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "artifacts" / "phase-4e"
FILES = {
    "prompt.txt": (2048, "3520e7e272d0be00689404c196a98e279b55f3ea97d798d0f66fe64390152dac"),
    "response.txt": (2048, "5f852c4a312c0a2911df266f9f678b5596561217ed80b7c45d47564456b37288"),
    "source.txt": (1536, "3d0c1824ec8c023aaeff6674637d1033695b21ef6f09c1c8511244654e7e746f"),
}


class ProposalArchiveTests(unittest.TestCase):
    def read_data(self, path, limit):
        self.assertEqual(path.resolve(), path)
        mode = path.lstat().st_mode
        self.assertTrue(stat.S_ISREG(mode))
        self.assertFalse(mode & 0o111)
        with path.open("rb") as stream:
            data = stream.read(limit + 1)
        self.assertTrue(0 < len(data) <= limit)
        return data

    def test_inert_location_and_suffixes(self):
        self.assertEqual(ARCHIVE.resolve(), ARCHIVE)
        self.assertEqual({p.name for p in ARCHIVE.iterdir()}, {*FILES, "manifest.json"})
        for path in ARCHIVE.iterdir():
            self.assertFalse(path.name.endswith(tuple(all_suffixes())))
            self.assertFalse(path.is_relative_to(ROOT / "evolve"))
            self.assertFalse(path.is_relative_to(ROOT / "tests"))

    def test_commitments_and_single_unmeasured_attempt(self):
        record = json.loads(self.read_data(ARCHIVE / "manifest.json", 4096))
        self.assertEqual(record["schema"], "inert-proposal/v1")
        self.assertEqual(record["task"], "byte-histogram/v1")
        self.assertEqual(record["freeze"], "e0642c3768ba0c15978f471f6db3785d1d72453a")
        protocol = self.read_data(ROOT / "docs" / "PROPOSAL_PROTOCOL.md", 8192)
        self.assertEqual(hashlib.sha256(protocol).hexdigest(), record["protocol_sha256"])
        self.assertEqual(record["status"], "captured_inert")
        self.assertIs(record["executed"], False)
        self.assertEqual(record["observed"]["attempts"], 1)
        for field in ("followups", "evaluations", "launches", "external_api_calls"):
            self.assertEqual(record["observed"][field], 0)
        for field in ("input_tokens", "output_tokens", "reasoning_tokens", "model_cost_usd"):
            self.assertIsNone(record["observed"][field])
        for name, (limit, digest) in FILES.items():
            data = self.read_data(ARCHIVE / name, limit)
            self.assertTrue(all(b == 10 or 32 <= b <= 126 for b in data))
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
            self.assertEqual(record["files"][name], {"bytes": len(data), "sha256": digest})

    def test_exact_extraction_and_text_structure(self):
        reply = self.read_data(ARCHIVE / "response.txt", 2048)
        source = self.read_data(ARCHIVE / "source.txt", 1536)
        self.assertTrue(source.endswith(b"\n"))
        signature, *body = source.splitlines()
        self.assertEqual(signature, b"def histogram(data: bytes) -> list[int]:")
        self.assertTrue(any(line.strip() for line in body))
        self.assertTrue(all(not line.strip() or line.startswith(b" ") for line in body))
        prefix = b"SOURCE\n" + source + b"END SOURCE\n"
        self.assertTrue(reply.startswith(prefix))
        rationale, assumptions = reply[len(prefix):].split(b"\n")
        for label, line in ((b"RATIONALE ", rationale), (b"ASSUMPTIONS ", assumptions)):
            self.assertTrue(line.startswith(label) and line[len(label):].strip())
