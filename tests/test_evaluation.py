"""Phase 5B offline only. Only trusted functions run in the in-memory double."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import timedelta
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from unittest.mock import patch

from evolve import e2b_adapter as adapter, e2b_fixture as fixture, evaluation, workflow
from evolve.accounting import Ledger, recover
from evolve.histogram import MAX_BYTES, counter
from evolve.managed_harness import HEADER, MAX_CASES, MAX_LINE, MAX_TOTAL, HistogramHarness

ONE = [(b"B", b"\x00")]


class CorrectnessTests(unittest.TestCase):
    def observe(self, method, cases=ONE):
        with patch.object(fixture, "counter", method):
            return evaluation._arm(adapter.E2BAdapter(), "test", adapter.CANDIDATE, cases)

    def test_public_contract_and_api_probes(self):
        cases = evaluation.validation_cases()
        payloads = [data for kind, data in cases if kind == b"B"]
        self.assertLessEqual(len(cases), MAX_CASES)
        self.assertLessEqual(sum(map(len, payloads)), MAX_TOTAL)
        self.assertTrue(all(bytes([i]) in payloads for i in range(256)))
        self.assertIn(bytes(range(256)), payloads)
        self.assertTrue({0, 15, 16, 17, 255, 256, 257, MAX_BYTES - 1, MAX_BYTES}
                        <= set(map(len, payloads)))
        self.assertIn(b"ab" * 8 + b"z" * 4080, payloads)
        self.assertEqual(set(payloads[:4]), set(payloads[-4:]))
        self.assertEqual({tag for tag, _ in cases}, {b"B", b"A", b"D", b"S", b"L"})
        args = []

        def observe(data):
            args.append(data)
            return counter(data)

        probes = [(kind, b"") for kind in evaluation.EXCEPTIONS]
        self.assertEqual(self.observe(observe, probes)["checked"], 4)
        self.assertEqual(type(args[0]), bytearray)
        self.assertIsInstance(args[1], bytes)
        self.assertIsNot(type(args[1]), bytes)
        self.assertEqual(type(args[2]), str)
        self.assertEqual(len(args[3]), MAX_BYTES + 1)

    def test_pre_encoding_types_range_total_and_wrong_bins(self):
        for value, code in ((tuple(counter(b"\0")), "type"), ([1], "length"),
                            ([True] + [0] * 255, "element"), ([1.0] + [0] * 255, "element"),
                            ([-1] + [0] * 255, "range"), ([2] + [0] * 255, "range"),
                            ([0] * 256, "total"), (counter(b"\1"), "bins")):
            with self.subTest(code=code):
                self.assertEqual(self.observe(lambda _: value)["error"], code)

    def test_unexpected_and_wrong_exceptions_never_leak_details(self):
        def bad(_):
            raise RuntimeError("private sentinel")

        for cases, outcome in ((ONE, "unexpected_exception"), ([(b"A", b"")], "wrong_exception")):
            result = self.observe(bad, cases)
            self.assertEqual(result["error"], outcome)
            self.assertNotIn("sentinel", str(result))
        self.assertEqual(self.observe(lambda _: [0] * 256, [(b"L", b"")])["error"], "wrong_exception")
        self.assertEqual(evaluation.check((b"D", b""), "ValueError"), "wrong_exception")

    def test_reuse_mutation_and_inconsistent_repeat(self):
        old = counter(b"\0")
        self.assertEqual(self.observe(lambda _: old, ONE * 2)["error"], "reused")

        previous = []

        def changes_prior(data):
            if previous:
                previous[0][0] = 0
            previous.append(counter(data))
            return previous[-1]

        self.assertEqual(self.observe(changes_prior, ONE * 2)["error"], "api_or_end_failure")
        outputs = iter([counter(b"\0"), counter(b"\1")])
        self.assertEqual(self.observe(lambda _: next(outputs), ONE * 2)["failed_case"], 1)

    def test_controller_rejects_malformed_counts_or_claimed_verdict(self):
        for value in ("pass", "", "counts:00", "counts:" + "x" * 2048):
            self.assertEqual(evaluation.check(ONE[0], value), "bad_counts")

    def test_missing_api_evidence_or_failed_check_prevents_pair_dispatch(self):
        launch = adapter.E2BAdapter.launch
        for failure in ("unknown", "wrong_bin", "missing", "bad_time"):
            def altered(client, key, target, cases, **kwargs):
                record, replies = launch(client, key, target, cases, **kwargs)
                if target == adapter.CANDIDATE:
                    if failure == "unknown":
                        record.pop("observer")
                    elif failure == "missing":
                        replies.clear()
                    elif failure == "bad_time":
                        record["service_ns"].append(0)
                    else:
                        replies[0] = "counts:" + ("0000000001000000" + "00" * 1016)
                return record, replies

            with patch.object(evaluation, "validation_cases", return_value=ONE), \
                    patch.object(adapter.E2BAdapter, "launch", altered):
                report = evaluation.simulate(adapter.CANDIDATE)
            self.assertEqual(report["validation"]["B"]["error"],
                             {"unknown": "api_unverified", "wrong_bin": "bins",
                              "missing": "missing_evidence", "bad_time": "missing_evidence"}[failure])
            self.assertEqual(report["pairs"], [])
            self.assertIsNone(report["simulated_summary"])

    def test_bad_warmup_or_scored_reply_suppresses_summary(self):
        for bad_index in (0, 5):
            replies = iter([counter(b"\0") for _ in range(2 + bad_index)] + [counter(b"\1")])
            with patch.object(evaluation, "validation_cases", return_value=ONE), \
                    patch.object(evaluation.calibration, "inputs", return_value=[b"\0"] * 13), \
                    patch.object(fixture, "counter", side_effect=replies):
                report = evaluation.simulate(adapter.CANDIDATE)
            row, = report["pairs"]
            arm, = row["arms"].values()
            self.assertEqual((arm["failed_case"], arm["error"]), (bad_index, "bins"))
            self.assertIsNone(report["simulated_summary"])


class AdapterTests(unittest.TestCase):
    def test_digest_case_count_and_byte_caps_precede_creation(self):
        client = adapter.E2BAdapter()
        with patch.object(fixture.SimulatedE2B, "create") as create:
            for target, cases in (("0" * 64, ONE), (adapter.SMOKE, ONE), ("counter", []),
                                  ("counter", [(b"L", b"unexpected")]),
                                  ("counter", [(b"B", bytes(MAX_BYTES + 1))]),
                                  ("counter", ONE * (MAX_CASES + 1)),
                                  ("counter", [(b"B", bytes(MAX_BYTES))] * 17)):
                with self.assertRaises(adapter.Fault):
                    client.launch("test", target, cases)
            with self.assertRaises(ValueError):
                evaluation.simulate("0" * 64)
            create.assert_not_called()

    def test_harness_rejects_invalid_framing(self):
        for index, kind, n in ((0, b"B", 10), (1, b"B", 0), (0, b"Z", 0)):
            with self.assertRaises(ValueError):
                HistogramHarness(counter).reply(HEADER.pack(index, kind, n))

    def test_preflight_drift_blocks_command_and_cleans_up(self):
        original = fixture.Sandbox.get_info
        for field, value in (("state", "paused"), ("template_id", "other"),
                             ("cpu_count", True), ("memory_mb", 1024), ("volume_mounts", ["x"]),
                             ("allow_internet_access", None), ("network", None),
                             ("network", {**adapter.POLICY["network"], "allow_out": ["*"]}),
                             ("network", {**adapter.POLICY["network"], "allow_public_traffic": True}),
                             ("lifecycle", {"on_timeout": "pause", "auto_resume": True}),
                             ("end_at", None)):
            def changed(box, **kwargs):
                info = original(box, **kwargs)
                setattr(info, field, value if value is not None or field != "end_at"
                        else info.end_at + timedelta(seconds=1))
                return info

            with self.subTest(field=field), patch.object(fixture.Sandbox, "get_info", changed), \
                    patch.object(fixture.Sandbox, "run") as run:
                record, replies = adapter.E2BAdapter().launch("a", "counter", ONE)
                self.assertEqual(record["error"], "configuration_mismatch")
                self.assertEqual((record["cleanup"], replies), ("ack_and_absent", []))
                run.assert_not_called()

    def test_missing_reused_or_inconsistent_identity_never_retargets(self):
        create = fixture.SimulatedE2B.create
        for identity in ("", "mock-1", "unexpected-readback"):
            client = adapter.E2BAdapter()
            client.launch("a", "counter", ONE)

            def disputed(sdk, **kwargs):
                box = create(sdk, **kwargs)
                if identity == "unexpected-readback":
                    box.info.sandbox_id = identity
                else:
                    box.sandbox_id = identity
                return box

            with patch.object(fixture.SimulatedE2B, "create", disputed), \
                    patch.object(fixture.Sandbox, "kill") as kill, \
                    patch.object(fixture.Sandbox, "run") as run:
                record, replies = client.launch("b", "counter", ONE)
                self.assertEqual((record["error"], record["cleanup"], replies),
                                 ("invalid_identity", "uncertain", []))
                with self.assertRaises(adapter.Fault):
                    client.launch("c", "counter", ONE)
                run.assert_not_called()
                kill.assert_not_called()

    def test_stream_corruption_and_output_limits(self):
        ready = ("ready:counter\n", None, None)
        for out, reason in (([("ready:wrong\n", None, None)], "wrong_identity"),
                            ([ready], "short_response"),
                            ([ready, ("001:pass\n", None, None)], "invalid_observation"),
                            ([(None, "secret", None)], "unexpected_stream"),
                            ([(None, None, b"secret")], "unexpected_stream"),
                            ([("x" * MAX_LINE, None, None), ("\n", None, None)], "output_limit"),
                            ([("x\nextra\n", None, None)], "malformed_frame"),
                            ([("é\n", None, None)], "malformed_frame")):
            with patch.object(fixture.Handle, "__iter__", return_value=iter(out)), \
                    patch.object(fixture.Handle, "send_stdin"):
                record, replies = adapter.E2BAdapter().launch("a", "counter", ONE)
            self.assertEqual(record["error"], reason)
            self.assertEqual((record["cleanup"], replies), ("ack_and_absent", []))
            self.assertNotIn("secret", str(record))

    def test_end_of_stream_and_exit_required(self):
        original = fixture.Handle.__iter__

        def extra(handle):
            yield from original(handle)
            yield "extra\n", None, None

        with patch.object(fixture.Handle, "__iter__", extra):
            record, replies = adapter.E2BAdapter().launch("a", "counter", ONE)
        self.assertEqual((record["error"], replies), ("trailing_output", []))
        with patch.object(fixture.Handle, "wait") as wait:
            wait.return_value.exit_code = 9
            record, replies = adapter.E2BAdapter().launch("b", "counter", ONE)
        self.assertEqual((record["error"], replies), ("command_failed", []))

    def test_transport_timeout_and_provider_errors_always_stop(self):
        for exc, reason in ((TimeoutError, "timeout"), (ConnectionError, "interrupted_transport"),
                            (RuntimeError("secret"), "provider_error")):
            client = adapter.E2BAdapter()
            with patch.object(fixture.Handle, "send_stdin", side_effect=exc):
                record, replies = client.launch("a", "counter", ONE)
            self.assertEqual(record["error"], reason)
            self.assertEqual((record["cleanup"], replies), ("ack_and_absent", []))
            self.assertNotIn("secret", str(record))
            with self.assertRaises(adapter.Fault):
                client.launch("b", "counter", ONE)

    def test_elapsed_deadline_independent_of_guest_output(self):
        send = fixture.Handle.send_stdin

        def late(handle, *args, **kwargs):
            send(handle, *args, **kwargs)
            handle.client.clock.elapsed += 7 * adapter.SECOND

        with patch.object(fixture.Handle, "send_stdin", late):
            record, replies = adapter.E2BAdapter().launch("a", "counter", ONE)
        self.assertEqual((record["error"], record["cleanup"], replies),
                         ("timeout", "ack_and_absent", []))

    def test_duplicate_key_and_launch_exhaustion(self):
        client = adapter.E2BAdapter()
        client.launch("a", "counter", ONE)
        with self.assertRaises(adapter.Fault):
            client.launch("a", "counter", ONE)
        for i in range(11):
            client.launch(str(i), "counter", ONE)
        with self.assertRaises(adapter.Fault):
            client.launch("extra", "counter", ONE)

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(workflow, "RUN", self.base / "phase-5a"))
        self.study = self.base / "phase-5b"
        self.smoke = self.base / "phase-5b-smoke"

    def cli(self, mode="evaluate", flag="--simulate"):
        stream = io.StringIO()
        with redirect_stdout(stream), redirect_stderr(stream):
            status = workflow.main([mode, flag])
        return status, stream.getvalue()

    def test_from_replay_through_five_matched_pairs_then_read_only(self):
        first = self.cli()
        self.assertEqual(first[0], 0)
        self.assertIn("SIMULATED", first[1])
        self.assertIn("correctness unverified", first[1])
        self.assertIn("performance unmeasured", first[1])
        self.assertEqual(recover(workflow.RUN / "budget.db")["spent"]["attempts"], 1)
        accounting = recover(self.study / "budget.db")
        self.assertEqual(accounting["status"], "completed")
        self.assertEqual(accounting["spent"]["launches"], 12)
        raw = (self.study / "report.json").read_bytes()
        self.assertLessEqual(len(raw), 128 * 1024)
        report = json.loads(raw)
        self.assertEqual(report["source_sha256"], adapter.CANDIDATE)
        self.assertEqual(report["evidence"], "simulated")
        self.assertEqual(report["execution"], "blocked")
        self.assertEqual(report["correctness"], "unverified")
        self.assertEqual(report["performance"], "unmeasured")
        self.assertEqual(report["confirmation"], "not_attempted")
        self.assertEqual((report["remote_launches"], report["usd_micros"], report["model_calls"]),
                         (0, 0, 0))
        validations = list(report["validation"].values())
        self.assertEqual([r["checked"] for r in validations], [336, 336])
        self.assertTrue(all(not r["timed"] and not r["service_ns"] for r in validations))
        self.assertEqual(validations[0]["input_sha256"], validations[1]["input_sha256"])
        rows = report["pairs"]
        self.assertEqual(len(rows), 5)
        self.assertIn(sum(row["order"] == "AB" for row in rows), (2, 3))
        expected = []
        ids = {v["sandbox_id"] for v in validations}
        for row in rows:
            a, b = row["arms"]["A"], row["arms"]["B"]
            ids.update([a["sandbox_id"], b["sandbox_id"]])
            self.assertEqual(a["input_sha256"], b["input_sha256"])
            self.assertEqual(a["observed"], b["observed"])
            self.assertEqual(a["start_ns"] < b["start_ns"], row["order"] == "AB")
            self.assertNotEqual(row["seed"], row["warm_seed"])
            for arm in (a, b):
                self.assertEqual(arm["checked"], 13)
                self.assertEqual(arm["cleanup"], "ack_and_absent")
                self.assertTrue(all(ns > 0 for ns in arm["service_ns"]))
            expected.append(sum(a["service_ns"][1:]) / sum(b["service_ns"][1:]))
        self.assertEqual(len(ids), 12)
        summary = report["simulated_summary"]
        self.assertEqual(summary["paired_ratios"], expected)
        self.assertEqual(set(summary["by_size"]), {"4096", "65536", "1048576"})
        self.assertEqual(summary["median"], median(expected))
        self.assertGreater(summary["relative_mad"], 0)
        for order, ratio in summary["median_by_order"].items():
            self.assertEqual(ratio, median(x for r, x in zip(rows, expected) if r["order"] == order))
        with patch.object(fixture.SimulatedE2B, "create", side_effect=AssertionError), \
                patch.object(workflow, "run", side_effect=AssertionError):
            self.assertEqual(self.cli(), first)
            (self.study / "report.json").write_bytes(raw.replace(b"blocked", b"allowed"))
            self.assertEqual(self.cli()[0], 1)

    def test_smoke_exactly_one_fixed_command_without_source(self):
        create, run = fixture.SimulatedE2B.create, fixture.Sandbox.run
        with patch.object(fixture.SimulatedE2B, "create", autospec=True, side_effect=create) as created, \
                patch.object(fixture.Sandbox, "run", autospec=True, side_effect=run) as ran, \
                patch.object(workflow, "run", side_effect=AssertionError):
            first = self.cli("smoke-e2b")
            self.assertEqual(first[0], 0)
            self.assertEqual(self.cli("smoke-e2b"), first)
            created.assert_called_once()
            settings = created.call_args.kwargs
            self.assertEqual((settings["envs"], settings["volume_mounts"]), ({}, {}))
            self.assertEqual((settings["timeout"], settings["retries"]), (10, 0))
            self.assertFalse(settings["allow_internet_access"])
            self.assertEqual(settings["lifecycle"], {"on_timeout": "kill", "auto_resume": False})
            ran.assert_called_once()
            self.assertEqual(ran.call_args.args[1], "evolve-smoke-v1")
            self.assertEqual(ran.call_args.kwargs,
                             dict(shell=["/usr/bin/printf", "%s\\n"], user="user", background=True,
                                  stdin=False, timeout=2, retain_output=False))
        self.assertFalse(workflow.RUN.exists())
        self.assertNotIn(adapter.CANDIDATE, (self.smoke / "report.json").read_text())

    def test_real_paths_refused_before_any_activity(self):
        with patch.object(fixture.SimulatedE2B, "create") as create:
            for mode in ("evaluate", "smoke-e2b"):
                for option in ("--live", "--execute", "--approve", adapter.CANDIDATE):
                    self.assertEqual(self.cli(mode, option)[0], 2)
            create.assert_not_called()
        self.assertFalse(list(self.base.iterdir()))

    def test_inert_source_substitution_fails_before_launch(self):
        workflow.run(workflow.PROBLEM, workflow.OBJECTIVE)
        (workflow.RUN / "source.txt").write_bytes(b"substitution")
        with patch.object(fixture.SimulatedE2B, "create") as create:
            self.assertEqual(self.cli()[0], 1)
            create.assert_not_called()
        self.assertFalse(self.study.exists())

    def test_insufficient_resource_budget_refused_without_retry(self):
        with patch.object(Ledger, "_elapsed", return_value=31 * adapter.SECOND), \
                patch.object(fixture.SimulatedE2B, "create") as create:
            self.assertEqual(self.cli("smoke-e2b")[0], 1)
            self.assertEqual(self.cli("smoke-e2b")[0], 1)
            create.assert_not_called()
        self.assertEqual(recover(self.smoke / "budget.db")["blocked"], ["wall_ns"])

    def test_aborted_validation_releases_only_unused_mock_slots(self):
        with patch.object(evaluation, "validation_cases", return_value=ONE), \
                patch.object(fixture, "counter", return_value=[]):
            self.assertEqual(self.cli()[0], 1)
        result = recover(self.study / "budget.db")
        self.assertEqual(result["spent"]["launches"], 1)
        self.assertEqual(result["remaining"]["launches"], 11)
        report = json.loads((self.study / "report.json").read_bytes())
        self.assertEqual(report["status"], "stopped")
        self.assertEqual(report["validation"]["A"]["error"], "length")
        self.assertEqual(report["pairs"], [])

    def assert_hold(self):
        self.assertFalse((self.smoke / "report.json").exists())
        before = recover(self.smoke / "budget.db")
        self.assertEqual(before["held"]["launches"], 1)
        self.assertEqual(before["status"], "interrupted")
        with patch.object(fixture.SimulatedE2B, "create") as create:
            self.assertEqual(self.cli("smoke-e2b")[0], 1)
            create.assert_not_called()
        self.assertEqual(recover(self.smoke / "budget.db"), before)

    def test_create_response_lost_retains_hold(self):
        with patch.object(fixture.SimulatedE2B, "create", side_effect=ConnectionError) as create:
            self.assertEqual(self.cli("smoke-e2b")[0], 1)
            create.assert_called_once()
        self.assert_hold()
        record = json.loads((self.smoke / "pending.json").read_bytes())["smoke"]
        self.assertEqual((record["error"], record["cleanup"]), ("interrupted_transport", "uncertain"))

    def test_ack_without_absence_keeps_quarantine(self):
        with patch.object(fixture.Sandbox, "kill", return_value=True) as kill:
            self.assertEqual(self.cli("smoke-e2b")[0], 1)
            kill.assert_called_once()
        self.assert_hold()
        record = json.loads((self.smoke / "pending.json").read_bytes())["smoke"]
        self.assertTrue(record["kill_ack"])
        self.assertFalse(record["absent_after_kill"])

    def test_kill_failure_retains_hold(self):
        with patch.object(fixture.Sandbox, "kill", side_effect=TimeoutError):
            self.assertEqual(self.cli("smoke-e2b")[0], 1)
        self.assert_hold()

    def test_interrupt_still_attempts_teardown_without_releasing_hold(self):
        with patch.object(fixture.Sandbox, "run", side_effect=KeyboardInterrupt), \
                patch.object(fixture.Sandbox, "kill", return_value=True) as kill:
            self.assertEqual(self.cli("smoke-e2b")[0], 130)
            kill.assert_called_once()
        self.assert_hold()
