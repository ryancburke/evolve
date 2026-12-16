"""Offline tests of the smoke controller. No live CLI, SDK import or environment key."""

import io
import json
import os
import unittest
from contextlib import redirect_stderr
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

from evolve import e2b_smoke as smoke
from evolve.accounting import recover
from evolve.e2b_fixture import SandboxNotFoundException

SENTINEL = "private-test-sentinel"
TEMPLATE = "fixture/marker"
BUILD = "d1f6b9b9-056e-475d-9e3b-90710e04f712"
DOMAIN = "e2b-juliett.dev"
MARKER = "evolve-smoke-v1"


class Box:
    """Only the sync instance methods used from E2B 2.68.0."""

    def __init__(self, trace):
        self.trace = trace
        self.sandbox_id = "fixture-sandbox"
        self.sandbox_domain = DOMAIN
        self.commands = self
        start = datetime.now(UTC)
        self.info = SimpleNamespace(
            sandbox_id=self.sandbox_id, sandbox_domain=DOMAIN, template_id="reviewed",
            started_at=start, end_at=start + timedelta(seconds=10), state="running",
            cpu_count=1, memory_mb=512, envd_version="0.12.1", volume_mounts=[],
            allow_internet_access=False,
            network={"allow_public_traffic": False, "expose_localhost_ports": False},
            lifecycle={"on_timeout": "kill", "auto_resume": False, "paused_retention": None},
        )
        self.chunks = [("evolve-", None, None), ("smoke-v1\n", None, None)]
        self.result = SimpleNamespace(exit_code=0, error=None, stdout=None, stderr=None)

    def get_info(self, *, request_timeout, retries):
        self.trace.append(("readback", request_timeout, retries))
        return self.info

    def run(self, cmd, *, background, stdin, user, timeout, retain_output, shell):
        self.trace.append(("command", cmd, shell, user, background, stdin, timeout, retain_output))
        return self

    def __iter__(self):
        yield from self.chunks

    def wait(self):
        self.trace.append(("wait",))
        return self.result

    def kill(self, *, request_timeout, retries):
        self.trace.append(("kill", request_timeout, retries))
        return True


class SDK:
    """Strict subset of client-bound Template and Sandbox class methods."""
    SandboxNotFoundException = SandboxNotFoundException

    class AuthenticationException(Exception):
        pass

    class TimeoutException(Exception):
        pass

    class CommandExitException(Exception):
        pass

    def __init__(self):
        self.trace = []
        self.box = Box(self.trace)
        self.info = SimpleNamespace(
            template_id="reviewed", names=[TEMPLATE], public=False, is_default=False,
            build_status="ready", default_build=SimpleNamespace(
                status="ready", build_id=BUILD, cpu_count=1, memory_mb=512, envd_version="0.12.1"),
        )

    def E2B(self, *, api_key, domain, debug, retries, request_timeout):
        self.trace.append(("client", api_key == SENTINEL, domain, debug, retries, request_timeout))
        return SimpleNamespace(Template=SimpleNamespace(get_info=self.template_info), Sandbox=self)

    def template_info(self, name_or_id, *, retries, request_timeout):
        self.trace.append(("template", name_or_id, request_timeout, retries))
        return self.info

    def create(self, *, template, timeout, network, lifecycle, cpu_count, memory_mb, envs,
               allow_internet_access, volume_mounts, idempotency_key, debug, retries, request_timeout):
        self.trace.append(("create", template, timeout, network, lifecycle, cpu_count, memory_mb, envs,
                           allow_internet_access, volume_mounts, idempotency_key, debug, retries,
                           request_timeout))
        return self.box

    def get_info(self, sandbox_id, *, retries, request_timeout):
        self.trace.append(("lookup", sandbox_id, request_timeout, retries))
        raise SandboxNotFoundException


class PinTests(unittest.TestCase):
    def test_refuse_version_or_origin_drift_before_import(self):
        package = SimpleNamespace(version="other", locate_file=lambda name: "/approved/" + name)
        shadow = SimpleNamespace(origin="/other/e2b/__init__.py")
        with patch.object(smoke, "distribution", return_value=package), \
                patch.object(smoke, "find_spec", return_value=shadow) as lookup:
            with self.assertRaises(ValueError):
                smoke._sdk()
            lookup.assert_not_called()
            package.version = "2.68.0"
            with self.assertRaises(ValueError):
                smoke._sdk()
            lookup.assert_called_once_with("e2b")


class SmokeTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(smoke, "RUNS", root))
        self.directory = root / "phase-5c-smoke"
        self.plan = dict(provider="E2B", sdk="2.68.0", operation=MARKER, max_usd_micros=10000,
                         project_scope="dedicated-smoke",
                         transfer="marker-and-service-metadata-only", account="account",
                         workspace="workspace", project="project", region="EU-West-1",
                         template=TEMPLATE, template_id="reviewed", build_id=BUILD,
                         review_sha256="b" * 64, spend_control_sha256="c" * 64,
                         key_sha256=sha256(SENTINEL.encode()).hexdigest(),
                         expires_utc="2099-01-01T00:00:00Z")
        self.path = root / "phase-5c-approval.json"
        self.save_plan()
        self.sdk = SDK()
        self.box = self.sdk.box
        self.load = self.enterContext(patch.object(smoke, "_sdk", return_value=self.sdk))
        # Substitute a private mapping for this module only. Never set process credentials.
        self.env = {"E2B_CONNECTION_RETRIES": "0", "E2B_API_KEY": SENTINEL}
        self.enterContext(patch.object(smoke, "os", SimpleNamespace(
            environ=self.env, getuid=os.getuid, fsync=os.fsync)))

    def save_plan(self, raw=None):
        data = json.dumps(self.plan).encode() if raw is None else raw
        self.path.write_bytes(data)
        self.path.chmod(0o600)
        self.digest = sha256(data).hexdigest()

    def exercise(self):
        record = smoke.run_once(self.digest)
        self.assertEqual(json.loads((self.directory / "report.json").read_bytes()), record)
        for path in self.directory.iterdir():
            data = path.read_bytes()
            self.assertNotIn(SENTINEL.encode(), data)
            self.assertNotIn(self.plan["key_sha256"].encode(), data)
            if path.suffix == ".json":
                self.assertLessEqual(len(data), 8192)
        return record

    def test_exact_lifecycle_and_durable_admission(self):
        create = self.sdk.create

        def reserved(**kwargs):
            intent = json.loads((self.directory / "intent.json").read_bytes())
            self.assertEqual(intent["request_id"], kwargs["idempotency_key"])
            self.assertEqual(recover(self.directory / "budget.db")["held"]["launches"], 1)
            return create(**kwargs)

        with patch.object(self.sdk, "create", reserved):
            record = self.exercise()
        self.assertEqual(self.sdk.trace, [
            ("client", True, DOMAIN, False, 0, 2),
            ("template", TEMPLATE, 2, 0),
            ("create", TEMPLATE + ":" + BUILD, 10,
             {"allow_public_traffic": False, "expose_localhost_ports": False},
             {"on_timeout": "kill", "auto_resume": False}, 1, 512, {}, False, {},
             record["request_id"], False, 0, 2),
            ("readback", 2, 0),
            ("command", MARKER, ["/usr/bin/printf", "%s\\n"], "user", True, False, 2, False),
            ("wait",), ("kill", 2, 0), ("lookup", "fixture-sandbox", 2, 0),
        ])
        self.assertTrue(record["marker_verified"])
        self.assertEqual(record["exit_code"], 0)
        self.assertEqual(record["cleanup"], "ack_and_absent")
        self.assertIsNone(record["error"])
        self.assertFalse(record["physical_termination_verified"])
        self.assertFalse(record["expiry_observed"])
        self.assertEqual(record["observed"]["ttl_s"], 10)
        self.assertEqual(record["server_started_utc"], self.box.info.started_at.isoformat())
        self.assertEqual(record["server_expires_utc"], self.box.info.end_at.isoformat())
        self.assertLessEqual(record["client_started_utc"], record["client_stopped_utc"])
        self.assertGreater(record["elapsed_ns"], 0)
        self.assertEqual(record["sdk"], "2.68.0")
        self.assertEqual(record["approval_sha256"], self.digest)
        self.assertEqual(record["build_id"], BUILD)
        identity = json.loads((self.directory / "identity.json").read_bytes())
        self.assertEqual(identity["sandbox_id"], self.box.sandbox_id)
        self.assertIsNone(record["billing"]["actual_usd_micros"])
        self.assert_no_retry()

    def assert_no_retry(self):
        calls = self.sdk.trace.copy()
        with self.assertRaises(ValueError):
            smoke.run_once(self.digest)
        self.assertEqual(self.sdk.trace, calls)
        self.assertEqual(self.load.call_count, 1)
        accounting = recover(self.directory / "budget.db")
        self.assertEqual(accounting["held"]["launches"], 1)
        self.assertEqual(accounting["held"]["usd_micros"], 10000)
        self.assertEqual(accounting["held"]["tokens"], 0)

    def test_absent_digest_or_approval_never_loads_sdk(self):
        with redirect_stderr(io.StringIO()):
            for args in ([], ["--live"], ["--approve-sha256", self.digest], ["--simulate"]):
                self.assertEqual(smoke.main(args), 2)
        with self.assertRaises(ValueError):
            smoke.run_once("0" * 64)
        self.path.unlink()
        with self.assertRaises(ValueError):
            smoke.run_once(self.digest)
        self.load.assert_not_called()

    def test_refuse_unknown_duplicate_expired_or_unsafe_plan(self):
        good = self.plan.copy()
        for field, value in (("provider", "other"), ("sdk", "latest"), ("extra", True),
                             ("build_id", "latest"), ("template", "base"), ("template_id", ""),
                             ("max_usd_micros", 10001), ("max_usd_micros", 10000.0),
                             ("region", "unknown"), ("transfer", "source"), ("operation", "other"),
                             ("project_scope", "shared"),
                             ("expires_utc", "2000-01-01T00:00:00Z"), ("review_sha256", None),
                             ("spend_control_sha256", "")):
            self.plan = {**good, field: value}
            self.save_plan()
            with self.subTest(field=field), self.assertRaises(ValueError):
                smoke.run_once(self.digest)
        for raw in (b" " * 4097, b'{"a":1,"a":2}', b'[]', b'not-json'):
            self.save_plan(raw)
            with self.assertRaises(ValueError):
                smoke.run_once(self.digest)
        self.plan = good
        self.save_plan()
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            smoke.run_once(self.digest)
        self.load.assert_not_called()

    def test_no_missing_or_different_key_debug_proxy_or_retry(self):
        for name, value in (("E2B_API_KEY", None), ("E2B_API_KEY", "wrong"),
                            ("E2B_DOMAIN", "elsewhere"), ("E2B_DEBUG", "true"),
                            ("E2B_CONNECTION_RETRIES", "1"), ("E2B_CONNECTION_RETRIES", None),
                            ("E2B_API_URL", "elsewhere"), ("E2B_SANDBOX_URL", "elsewhere"),
                            ("HTTPS_PROXY", "elsewhere"), ("SSLKEYLOGFILE", "log")):
            with patch.dict(self.env):
                if value is None:
                    self.env.pop(name)
                else:
                    self.env[name] = value
                with self.subTest(name=name), self.assertRaises(ValueError):
                    smoke.run_once(self.digest)
        self.load.assert_not_called()
        self.assertFalse(self.directory.exists())

    def test_refuse_unverified_template_build_and_size_before_create(self):
        template = self.sdk.info
        build = template.default_build
        for obj, field, value in ((template, "names", ["other"]), (template, "public", True),
                                  (template, "template_id", "unreviewed"),
                                  (template, "default_build", None),
                                  (template, "build_status", "building"),
                                  (build, "build_id", "wrong"), (build, "status", "error"),
                                  (build, "cpu_count", 2), (build, "memory_mb", 4096),
                                  (build, "envd_version", "0.11.0")):
            with patch.object(obj, field, value), self.assertRaises(smoke.Fault):
                smoke._check_template(template, self.plan)
        build.build_id = "wrong"
        result = self.exercise()
        self.assertEqual(result["failed_step"], "template")
        self.assertEqual([call[0] for call in self.sdk.trace], ["client", "template"])

    def test_authentication_exception_redacted_before_create(self):
        with patch.object(self.sdk, "template_info", side_effect=SDK.AuthenticationException(SENTINEL)):
            self.assertEqual(self.exercise()["error"], "authentication")
        self.assertEqual(len(self.sdk.trace), 1)

    def test_reflected_credential_is_never_an_identity(self):
        self.box.sandbox_id = SENTINEL
        result = self.exercise()
        self.assertIsNone(result["sandbox_id"])
        self.assertEqual(result["cleanup"], "uncertain")
        self.assertFalse((self.directory / "identity.json").exists())

    def test_client_initialisation_error_is_redacted(self):
        with patch.object(self.sdk, "E2B", side_effect=ValueError(SENTINEL)):
            with self.assertRaises(ValueError) as caught:
                smoke.run_once(self.digest)
        self.assertNotIn(SENTINEL, str(caught.exception))
        self.assertFalse(self.directory.exists())

    def test_unsupported_network_configuration_stops_without_fallback(self):
        with patch.object(self.sdk, "create", side_effect=ValueError(SENTINEL)) as create:
            result = self.exercise()
        create.assert_called_once()
        self.assertEqual(result["failed_step"], "create")
        self.assertEqual(result["cleanup"], "uncertain")
        self.assert_no_retry()

    def test_creation_timeout_consumes_permission(self):
        with patch.object(self.sdk, "create", side_effect=SDK.TimeoutException(SENTINEL)):
            result = self.exercise()
        self.assertEqual((result["error"], result["cleanup"]), ("timeout", "uncertain"))
        self.assertIsNone(result["sandbox_id"])
        self.assert_no_retry()

    def test_authorisation_expiring_in_preflight_blocks_creation(self):
        clock = SimpleNamespace(monotonic=smoke.time.monotonic, time=smoke.time.time)

        def preflight(*args, **kwargs):
            clock.time = lambda: datetime(2099, 1, 1, tzinfo=UTC).timestamp()
            return self.sdk.info

        with patch.object(smoke, "time", clock), patch.object(self.sdk, "template_info", preflight):
            result = self.exercise()
        self.assertEqual(result["failed_step"], "create")
        self.assertEqual(result["cleanup"], "not_requested")
        self.assertEqual([call[0] for call in self.sdk.trace], ["client"])
        self.assert_no_retry()

    def test_late_creation_identity_is_used_for_cleanup_only(self):
        clock = SimpleNamespace(monotonic=lambda: 0, time=smoke.time.time)
        create = self.sdk.create

        def delayed(**kwargs):
            clock.monotonic = lambda: 4
            return create(**kwargs)

        with patch.object(smoke, "time", clock), patch.object(self.sdk, "create", delayed):
            result = self.exercise()
        self.assertEqual((result["error"], result["failed_step"]), ("timeout", "create"))
        self.assertEqual(result["sandbox_id"], self.box.sandbox_id)
        self.assertEqual(result["cleanup"], "ack_and_absent")
        self.assertEqual([call[0] for call in self.sdk.trace],
                         ["client", "template", "create", "kill", "lookup"])
        self.assert_no_retry()

    def test_lost_create_no_lookup_by_guess(self):
        with patch.object(self.sdk, "create", side_effect=ConnectionError(SENTINEL)):
            result = self.exercise()
        self.assertEqual(result["error"], "connection_lost")
        self.assertEqual(self.sdk.trace[-1][0], "template")
        self.assertIsNone(result["absent_after_kill"])
        self.assert_no_retry()

    def test_absent_identity_retains_hold(self):
        self.box.sandbox_id = None
        self.assertEqual(self.exercise()["cleanup"], "uncertain")
        self.assertEqual(self.sdk.trace[-1][0], "create")
        self.assert_no_retry()

    def test_readback_identity_conflict_never_retargets(self):
        self.box.info.sandbox_id = "other"
        result = self.exercise()
        self.assertEqual(result["cleanup"], "uncertain")
        self.assertEqual(self.sdk.trace[-1][0], "readback")
        self.assert_no_retry()

    def test_configuration_drift_kills_known_sandbox_before_command(self):
        self.box.info.network["allow_public_traffic"] = True
        result = self.exercise()
        self.assertEqual(result["failed_step"], "readback")
        self.assertIs(result["observed"]["allow_public_traffic"], True)
        self.assertEqual(result["cleanup"], "ack_and_absent")
        self.assertNotIn("command", [row[0] for row in self.sdk.trace])

    def test_wrong_region_refuses_command(self):
        self.box.sandbox_domain = "unexpected"
        self.assertEqual(self.exercise()["failed_step"], "readback")
        self.assertNotIn("command", [row[0] for row in self.sdk.trace])

    def test_strict_marker_chunks_and_forbidden_streams(self):
        for chunks in ([], [("different\n", None, None)], [("x" * 10000, None, None)],
                       [(MARKER, None, None)], [(MARKER + "\n", None, None), ("x", None, None)],
                       [(MARKER + "\n", None, None), None],
                       [("abc\nx", None, None)], [("é\n", None, None)],
                       [(None, SENTINEL, None)], [(None, None, b"pty")]):
            self.box.chunks = chunks
            with self.assertRaises(smoke.Fault):
                smoke.smoke_command(self.box)
        result = self.exercise()
        self.assertEqual((result["failed_step"], result["cleanup"]), ("command", "ack_and_absent"))
        self.assertFalse(result["marker_verified"])

    def test_unexpected_command_result_never_verifies_marker(self):
        for field, value in (("exit_code", False), ("exit_code", 1), ("error", SENTINEL),
                             ("stderr", SENTINEL), ("stdout", MARKER)):
            with patch.object(self.box.result, field, value), self.assertRaises(smoke.Fault):
                smoke.smoke_command(self.box)

    def test_nonzero_command_exit_is_redacted_and_cleaned(self):
        failure = SDK.CommandExitException(SENTINEL)
        failure.exit_code = 7
        with patch.object(self.box, "wait", side_effect=failure):
            result = self.exercise()
        self.assertEqual(result["error"], "command_failed")
        self.assertEqual(result["exit_code"], 7)
        self.assertFalse(result["marker_verified"])
        self.assertEqual(result["cleanup"], "ack_and_absent")

    def test_lost_command_stream_requires_fresh_lookup(self):
        with patch.object(self.box, "wait", side_effect=EOFError(SENTINEL)):
            result = self.exercise()
        self.assertEqual(result["error"], "connection_lost")
        self.assertEqual(result["cleanup"], "ack_and_absent")

    def test_interruption_after_creation_attempts_cleanup(self):
        with patch.object(self.box, "run", side_effect=KeyboardInterrupt):
            result = self.exercise()
        self.assertEqual(result["error"], "interrupted")
        self.assertEqual(result["cleanup"], "ack_and_absent")
        self.assert_no_retry()

    def test_local_deadline_works_with_an_unresponsive_command(self):
        release = Event()
        started = Event()

        def hang():
            started.set()
            release.wait(5)
            return self.box.result

        try:
            with patch.object(self.box, "wait", hang):
                result = self.exercise()
            self.assertTrue(started.is_set())
            self.assertEqual(result["error"], "timeout")
            self.assertEqual(result["cleanup"], "ack_and_absent")
        finally:
            release.set()

    def test_absence_without_acknowledgement_is_uncertain(self):
        with patch.object(self.box, "kill", side_effect=TimeoutError):
            result = self.exercise()
        self.assertIsNone(result["kill_ack"])
        self.assertTrue(result["absent_after_kill"])
        self.assertEqual(result["cleanup"], "uncertain")
        self.assert_no_retry()

    def test_kill_acknowledged_but_still_visible(self):
        with patch.object(self.sdk, "get_info", return_value=self.box.info):
            result = self.exercise()
        self.assertTrue(result["kill_ack"])
        self.assertFalse(result["absent_after_kill"])
        self.assertEqual(result["cleanup"], "uncertain")
        self.assert_no_retry()

    def test_lookup_error_is_never_absence(self):
        with patch.object(self.sdk, "get_info", side_effect=ConnectionError(SENTINEL)):
            result = self.exercise()
        self.assertTrue(result["kill_ack"])
        self.assertIsNone(result["absent_after_kill"])
        self.assertEqual(result["cleanup"], "uncertain")
        self.assert_no_retry()

    def test_unrelated_or_malformed_usage_cannot_create_a_receipt(self):
        self.box.info.usage = {"cost": -1, "currency": SENTINEL}
        self.box.result.usage = {"actual_usd_micros": 0}
        self.assertEqual(self.exercise()["billing"], dict(
            actual_usd_micros=None, max_usd_micros=10000, status="requires_reconciliation"))
        self.assert_no_retry()
