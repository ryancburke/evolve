"""Offline replay only. All writes target disposable test directories."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from evolve import phase4e, simulation, workflow
from evolve.accounting import Ledger, recover
from evolve.histogram import PROBLEM
from evolve.screening import MalformedProposal, extract_source


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.run_dir = self.root / "trial"
        self.enterContext(patch.object(workflow, "RUN", self.run_dir))
        self.report = self.run_dir / "report.json"
        self.db = self.run_dir / "budget.db"

    def start(self, **kwargs):
        return workflow.run(PROBLEM, workflow.OBJECTIVE, **kwargs)

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = workflow.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def copy_archive(self):
        archive = self.root / "archive"
        archive.mkdir()
        for name in ("manifest.json", "prompt.txt", "response.txt", "source.txt"):
            data = phase4e.read_data(phase4e.ARCHIVE / name, 4096)
            (archive / name).write_bytes(data)
        self.enterContext(patch.object(phase4e, "ARCHIVE", archive))
        return archive

    def test_reserved_once_then_checked_and_committed(self):
        manifest, prompt = phase4e.request()

        def reply(message):
            self.assertEqual(recover(self.db)["held"]["attempts"], 1)
            return phase4e.replay_proposal(message)

        proposer = Mock(side_effect=reply)
        with patch.object(simulation, "require_execution", wraps=simulation.require_execution) as gate:
            report = self.start(propose=proposer)
        gate.assert_called_once_with()
        self.assertEqual(workflow.inspect_run(), report)
        with self.assertRaises(FileExistsError):
            self.start(propose=proposer)
        proposer.assert_called_once_with(prompt)

        self.assertEqual(report, json.loads(self.report.read_bytes()))
        self.assertEqual(report["original_capture"], manifest)
        self.assertEqual(report["status"], "captured_inert")
        self.assertEqual(report["structural_checks"], "passed")
        self.assertEqual(report["execution"], "blocked")
        self.assertEqual(report["correctness"], "unverified")
        self.assertEqual(report["performance"], "unmeasured")
        self.assertEqual(report["confirmation"], "not_attempted")
        self.assertIsNone(manifest["observed"]["model_cost_usd"])
        self.assertIsNone(manifest["observed"]["input_tokens"])
        accounting = recover(self.db)
        self.assertEqual(accounting["status"], "completed")
        self.assertEqual(accounting["results"][workflow.ATTEMPT]["observation"],
                         sha256(self.report.read_bytes()).hexdigest())
        self.assertEqual(report["replay_usage"]["model_calls"], 0)
        for key in ("attempts", "evaluations", "launches", "tokens", "usd_micros"):
            self.assertEqual(accounting["spent"][key], int(key == "attempts"))
            self.assertEqual(report["replay_usage"][key], accounting["spent"][key])
        for name, commitment in manifest["files"].items():
            data = phase4e.read_data(self.run_dir / name, commitment["bytes"])
            self.assertEqual(data, phase4e.read_data(phase4e.ARCHIVE / name, 2048))
            self.assertEqual(sha256(data).hexdigest(), commitment["sha256"])

    def test_cli_is_deterministic_and_does_not_repeat_work(self):
        first = self.cli("replay")
        self.assertEqual(first[0], 0)
        self.assertEqual(first[2], "")
        for text in ("correctness unverified", "performance unmeasured", "no confirmation",
                     "Execution blocked", "0 model calls", "runs/phase-5a/report.json"):
            self.assertIn(text, first[1])
        before = {p: p.read_bytes() for p in self.run_dir.iterdir()}
        with patch.object(workflow, "run", side_effect=AssertionError):
            self.assertEqual(self.cli("replay"), first)
        self.assertEqual(before, {p: p.read_bytes() for p in self.run_dir.iterdir()})
        with patch.object(workflow, "RUN", self.root / "independent"):
            self.assertEqual(self.cli("replay"), first)
            self.assertEqual((workflow.RUN / "report.json").read_bytes(), self.report.read_bytes())

    def test_cli_refuses_execution_live_mode_and_other_sources(self):
        self.assertEqual(self.cli("--help")[0], 0)
        for args in (("execute",), ("live",), ("replay", "--execute"), ("replay", "other.txt")):
            code, out, err = self.cli(*args)
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertIn("Live proposals and execution are disabled", err)
        self.assertFalse(self.run_dir.exists())

    def test_task_objective_and_attempt_limit_are_frozen(self):
        for args in (("other", workflow.OBJECTIVE), (PROBLEM, "other")):
            with self.assertRaises(ValueError):
                workflow.run(*args)
        for cap in (True, 1.0, -1, 2):
            with self.assertRaises(ValueError):
                self.start(attempts=cap)
        self.assertFalse(self.run_dir.exists())

    def test_exhausted_before_proposer(self):
        proposer = Mock(side_effect=AssertionError)
        result = self.start(attempts=0, propose=proposer)
        self.assertEqual(result["status"], "exhausted")
        self.assertEqual(result["spent"], 0)
        self.assertEqual(result["blocked"], ["attempts"])
        self.assertEqual(workflow.inspect_run(), result)
        proposer.assert_not_called()
        self.assertFalse(self.report.exists())

    def assert_rejection(self, reason):
        result = workflow.inspect_run()
        self.assertEqual((result["status"], result["reason"]), ("rejected", reason))
        self.assertIsNone(result["original_capture"])
        self.assertEqual(recover(self.db)["spent"]["attempts"], 1)
        self.assertFalse((self.run_dir / "source.txt").exists())
        self.assertEqual(self.cli("replay")[0], 1)

    def test_wrong_source_digest(self):
        manifest, prompt = phase4e.request()
        response = phase4e.replay_proposal(prompt)
        manifest["files"]["source.txt"]["sha256"] = "0" * 64
        with self.assertRaises(phase4e.InvalidEvidence):
            phase4e.verify(manifest, response, extract_source(response))

    def test_source_disagrees_with_response(self):
        source = self.copy_archive() / "source.txt"
        source.write_bytes(source.read_bytes()[:-1])
        self.start()
        self.assert_rejection("invalid_evidence")

    def test_missing_proposal(self):
        (self.copy_archive() / "response.txt").unlink()
        self.start()
        self.assert_rejection("missing_artifact")

    def test_changed_manifest_rejected_before_proposal(self):
        manifest = self.copy_archive() / "manifest.json"
        manifest.write_bytes(manifest.read_bytes().replace(b"unassessed", b"verified"))
        self.start(propose=Mock(side_effect=AssertionError))
        self.assert_rejection("invalid_evidence")

    def test_redirected_prompt_rejected_before_proposal(self):
        original = phase4e.ARCHIVE / "prompt.txt"
        prompt = self.copy_archive() / "prompt.txt"
        prompt.unlink()
        prompt.symlink_to(original)
        self.start(propose=Mock(side_effect=AssertionError))
        self.assert_rejection("invalid_evidence")

    def test_structurally_valid_substitution_cannot_replace_the_capture(self):
        raw = phase4e.read_data(phase4e.ARCHIVE / "response.txt", 2048)
        self.start(propose=Mock(return_value=raw + b"."))
        self.assert_rejection("invalid_evidence")

    def test_malformed_reply_consumes_attempt_without_echo_or_retry(self):
        proposer = Mock(return_value=b"untrusted sentinel")
        self.start(propose=proposer)
        self.assert_rejection("malformed_response")
        proposer.assert_called_once()
        self.assertNotIn(b"sentinel", self.report.read_bytes())

    def test_framing_body_and_size_checks_are_independent_of_hashes(self):
        raw = phase4e.read_data(phase4e.ARCHIVE / "response.txt", 2048)
        for bad in (None, b"", bytearray(raw), raw + b"\n", raw + b"\x00", raw[1:],
                    raw.replace(b"def histogram", b"other"), raw.replace(b"\n    ", b"\n", 1),
                    raw.replace(b"END SOURCE", b" " * 1536), raw + b"x" * 2048,
                    raw.replace(b"ASSUMPTIONS ", b"OTHER "), raw.split(b"ASSUMPTIONS ")[0]
                    + b"ASSUMPTIONS ", raw.replace(b"END SOURCE", b" " * 800 + b"\nEND SOURCE")):
            with self.assertRaises(MalformedProposal):
                extract_source(bad)

    def test_changed_copy_or_report_stops_cli(self):
        self.start()
        for name in ("prompt.txt", "response.txt", "source.txt", "report.json"):
            path = self.run_dir / name
            original = path.read_bytes()
            path.write_bytes(original[:-1])
            self.assertEqual(self.cli("replay")[0], 1)
            self.assertEqual(path.read_bytes(), original[:-1])
            path.write_bytes(original)

    def test_unexpected_gate_return_retains_hold(self):
        with patch.object(simulation, "require_execution", return_value=True), \
                self.assertRaises(RuntimeError):
            self.start()
        self.assertEqual(workflow.inspect_run()["held"], 1)
        self.assertFalse(self.report.exists())

    def test_unexpected_adapter_failure_never_retries_or_releases(self):
        proposer = Mock(side_effect=ValueError("adapter failed"))
        with self.assertRaises(ValueError):
            self.start(propose=proposer)
        with self.assertRaises(FileExistsError):
            self.start(propose=proposer)
        proposer.assert_called_once()
        self.assertEqual(workflow.inspect_run()["held"], 1)
        self.assertFalse(self.report.exists())

    def test_report_commitment_verified_before_publication(self):
        settle = Ledger.settle

        def incorrect(ledger, key, outcome, **kwargs):
            kwargs["observation"] = "0" * 64
            return settle(ledger, key, outcome, **kwargs)

        with patch.object(Ledger, "settle", incorrect), self.assertRaises(ValueError):
            self.start()
        self.assertFalse(self.report.exists())
        self.assertEqual(self.cli("replay")[0], 1)

    def test_interruption_after_capture_before_settlement(self):
        with patch.object(Ledger, "settle", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            self.start()
        self.assertTrue((self.run_dir / "pending.json").is_file())
        self.assertFalse(self.report.exists())
        with patch.object(workflow, "run", side_effect=AssertionError):
            self.assertEqual(self.cli("replay")[0], 1)
        result = workflow.inspect_run()
        self.assertEqual((result["status"], result["held"]), ("interrupted", 1))
        self.assertIsNone(recover(self.db)["results"].get(workflow.ATTEMPT))

    def test_interrupted_close_never_publishes(self):
        with patch.object(Ledger, "finish", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            self.start()
        result = workflow.inspect_run()
        self.assertEqual((result["status"], result["spent"]), ("interrupted", 1))
        self.assertFalse(self.report.exists())

    def test_late_settlement_abstains(self):
        with patch.object(Ledger, "_elapsed", side_effect=[0, 0, simulation.REQUEST.wall_ns + 1]):
            result = self.start()
        self.assertEqual((result["status"], result["spent"]), ("overrun", 1))
        self.assertFalse(self.report.exists())
