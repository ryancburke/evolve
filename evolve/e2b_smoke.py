"""One approved E2B marker. No evaluation, source, argument or client selection."""

import json
import os
import re
import signal
import sys
import time
from concurrent.futures import Future
from contextlib import closing
from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest
from importlib.metadata import distribution
from importlib.util import find_spec
from pathlib import Path
from threading import Thread
from uuid import uuid4

from .accounting import Budget, Ledger
from .e2b_adapter import CONTROL, POLICY, SECOND, SMOKE, Fault, settings, smoke_command

RUNS = Path(__file__).resolve().parents[1] / "runs"
SDK = "2.68.0"
DOMAINS = {
    "US-West-1": "e2b-foxtrot.dev", "US-West-2": "foxtrot-2.e2b.dev",
    "US-East-1": "foxtrot-3.e2b.dev", "EU-West-1": "e2b-juliett.dev",
    "AP-Southeast-1": "e2b-tango.dev",
}
FIXED = dict(provider="E2B", sdk=SDK, operation=SMOKE, project_scope="dedicated-smoke",
             transfer="marker-and-service-metadata-only", max_usd_micros=10_000)
IDENTIFIERS = ("account", "workspace", "project", "template_id")
DIGESTS = ("review_sha256", "spend_control_sha256", "key_sha256")
MAX_REPORT = 8192


def _unique(items):
    if len(dict(items)) != len(items):
        raise ValueError("duplicate field")
    return dict(items)


def _approval(digest):
    path = RUNS / "phase-5c-approval.json"
    if (path.resolve() != path or not path.is_file() or path.stat().st_uid != os.getuid()
            or path.stat().st_mode & 0o177):
        raise ValueError("expected private approval")
    with path.open("rb") as stream:
        raw = stream.read(4097)
    if len(raw) > 4096 or not compare_digest(sha256(raw).hexdigest(), digest):
        raise ValueError("approval mismatch")
    plan = json.loads(raw, object_pairs_hook=_unique)
    fields = {*FIXED, *IDENTIFIERS, *DIGESTS, "region", "template", "build_id", "expires_utc"}
    if (type(plan) is not dict or set(plan) != fields
            or type(plan["max_usd_micros"]) is not int
            or any(plan[k] != v for k, v in FIXED.items())
            or any(type(plan[k]) is not str for k in fields - {"max_usd_micros"})
            or any(not re.fullmatch("[a-zA-Z0-9_-]{1,80}", plan[k]) for k in IDENTIFIERS)
            or any(not re.fullmatch("[0-9a-f]{64}", plan[k]) for k in DIGESTS)
            or plan["region"] not in DOMAINS
            or not re.fullmatch("[a-z0-9_-]{1,64}/[a-z0-9_-]{1,64}", plan["template"])
            or not re.fullmatch("[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", plan["build_id"])):
        raise ValueError("invalid scope")
    _check_window(plan)
    return plan


def _check_window(plan):
    expiry = datetime.strptime(plan["expires_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    if expiry.timestamp() <= time.time() + 30:
        raise ValueError("expired approval")


def _credential(plan, env):
    # The SDK reads connection retries at import. Reject ambient routing overrides.
    allowed = {"E2B_API_KEY", "E2B_CONNECTION_RETRIES"}
    if (env.get("E2B_CONNECTION_RETRIES") != "0"
            or any(k.startswith("E2B_") and k not in allowed for k in env)
            or any(k.upper() in {"ALL_PROXY", "HTTP_PROXY", "HTTPS_PROXY", "SSL_CERT_FILE",
                                 "SSL_CERT_DIR", "SSLKEYLOGFILE"} for k in env)):
        raise ValueError("unsafe SDK environment")
    key = env.get("E2B_API_KEY", "")
    if (not key or not key.isascii() or not key.isprintable() or key in json.dumps(plan)
            or not compare_digest(sha256(key.encode()).hexdigest(), plan["key_sha256"])):
        raise ValueError("credential unavailable")
    return key


def _sdk():
    package = distribution("e2b")
    if "e2b" in sys.modules or package.version != SDK:
        raise ValueError("require fresh pinned SDK")
    spec = find_spec("e2b")
    if not spec or spec.origin != str(package.locate_file("e2b/__init__.py")):
        raise ValueError("unexpected SDK location")
    import e2b
    return e2b


def _bounded(deadline, operation, *args, keep_late_identity=False, **kwargs):
    """Bound the caller's wait even if a native SDK call fails to return."""
    result = Future()

    def call():
        try:
            if time.monotonic() >= deadline:
                raise TimeoutError
            result.set_result(operation(*args, **kwargs))
        except BaseException as exc:
            result.set_exception(exc)

    if time.monotonic() >= deadline:
        raise TimeoutError
    Thread(target=call, daemon=True).start()
    value = result.result(timeout=max(0, deadline - time.monotonic()))
    if not keep_late_identity and time.monotonic() > deadline:
        raise TimeoutError
    return value


def _check_template(info, plan):
    build = info.default_build
    if (info.template_id != plan["template_id"] or type(info.names) is not list
            or plan["template"] not in info.names
            or info.public is not False or info.is_default is not False
            or info.build_status != "ready" or build is None or build.status != "ready"
            or build.build_id != plan["build_id"]
            or type(build.cpu_count) is not int or build.cpu_count != POLICY["cpu_count"]
            or type(build.memory_mb) is not int or build.memory_mb != POLICY["memory_mb"]
            or not re.fullmatch(r"\d{1,4}\.\d{1,4}\.\d{1,4}", build.envd_version or "")
            or tuple(map(int, build.envd_version.split("."))) < (0, 12, 0)):
        raise Fault("template_mismatch")
    return build.envd_version


def _save(directory, filename, data):
    raw = (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("ascii")
    if len(raw) > MAX_REPORT:
        raise ValueError("evidence too large")
    with (directory / filename).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _cleanup(sdk, client, box, record, deadline):
    sid = record["sandbox_id"]
    if not sid or box.sandbox_id != sid:
        return
    try:
        record["kill_ack"] = _bounded(min(deadline, time.monotonic() + 3),
                                      box.kill, **CONTROL) is True
    except (Exception, KeyboardInterrupt):
        record["kill_ack"] = None
    # Fresh control-plane lookup by the original ID, even if the DELETE reply was lost.
    try:
        _bounded(min(deadline, time.monotonic() + 3), client.Sandbox.get_info, sid, **CONTROL)
        record["absent_after_kill"] = False
    except sdk.SandboxNotFoundException:
        record["absent_after_kill"] = True
    except (Exception, KeyboardInterrupt):
        record["absent_after_kill"] = None
    if record["kill_ack"] and record["absent_after_kill"]:
        record["cleanup"] = "ack_and_absent"


def _attempt(sdk, client, plan, directory, record, deadline, key):
    """No guest dispatch until both template and sandbox checks pass."""
    box = None
    step = "template"
    try:
        work = deadline - 6  # Protect both teardown requests.
        _check_window(plan)
        template = _bounded(min(work, time.monotonic() + 3), client.Template.get_info,
                            plan["template"], **CONTROL)
        envd = _check_template(template, plan)
        record["template_verified"] = True
        record["envd_version"] = envd
        step = "create"
        _check_window(plan)
        record["cleanup"] = "uncertain"
        started = time.monotonic()
        create_deadline = min(work, started + 3)
        # If the caller wakes late with an ID, keep it solely for teardown.
        box = _bounded(create_deadline, client.Sandbox.create, keep_late_identity=True,
                       idempotency_key=record["request_id"], **record["requested"])
        sid = box.sandbox_id
        if type(sid) is not str or not re.fullmatch("[a-zA-Z0-9-]{1,64}", sid) or key in sid:
            raise Fault("invalid_identity")
        record["sandbox_id"] = sid
        _save(directory, "identity.json", dict(request_id=record["request_id"], sandbox_id=sid))
        if time.monotonic() > create_deadline:
            raise TimeoutError

        step = "readback"
        info = _bounded(min(work, time.monotonic() + 3), box.get_info, **CONTROL)
        if getattr(info, "sandbox_id", None) != sid or box.sandbox_id != sid:
            box = None  # Disputed identity. Never retarget from returned data.
            raise Fault("identity_mismatch")
        if info.started_at.utcoffset() is None or info.end_at.utcoffset() is None:
            raise Fault("invalid_timestamps")
        record["server_started_utc"] = info.started_at.astimezone(UTC).isoformat()
        record["server_expires_utc"] = info.end_at.astimezone(UTC).isoformat()
        record["envd_matches"] = info.envd_version == envd
        record["domain_matches"] = (box.sandbox_domain == record["domain"]
                                    and info.sandbox_domain in (None, record["domain"]))
        record["observed"] = {}
        settings(info, plan["template_id"], observed=record["observed"])
        if (not info.started_at <= datetime.now(UTC) < info.end_at
                or not record["envd_matches"] or not record["domain_matches"]):
            raise Fault("configuration_mismatch")

        step = "command"
        stop = min(work, started + POLICY["timeout"], time.monotonic() + 2)
        _bounded(stop, smoke_command, box)
        record.update(marker_verified=True, exit_code=0)
    except KeyboardInterrupt:
        record["error"] = "interrupted"
    except (TimeoutError, sdk.TimeoutException):
        record["error"] = "timeout"
    except sdk.AuthenticationException:
        record["error"] = "authentication"
    except (ConnectionError, EOFError):
        record["error"] = "connection_lost"
    except sdk.CommandExitException as exc:
        code = getattr(exc, "exit_code", None)
        if type(code) is int and 1 <= code <= 255:
            record["exit_code"] = code
        record["error"] = "command_failed"
    except Fault:
        record["error"] = "rejected"
    except Exception:
        record["error"] = "provider_or_evidence_failure"
    finally:
        if record["error"]:
            record["failed_step"] = step
        if box is not None:
            _cleanup(sdk, client, box, record, deadline)


def run_once(approval_sha256):
    """An exclusive local directory consumes the single authorisation."""
    plan = _approval(approval_sha256)
    key = _credential(plan, os.environ)
    directory = RUNS / "phase-5c-smoke"
    if directory.exists():
        raise ValueError("attempt already recorded")
    sdk = _sdk()
    domain = DOMAINS[plan["region"]]
    try:
        client = sdk.E2B(api_key=key, domain=domain, debug=False, **CONTROL)
    except Exception:
        raise ValueError("SDK initialisation failed") from None
    directory.mkdir(mode=0o700)
    started = time.monotonic()
    request_id = str(uuid4())
    record = dict(
        schema="e2b-marker/v1", provider="E2B", sdk=SDK, approval_sha256=approval_sha256,
        request_id=request_id, region=plan["region"], domain=domain,
        template_id=plan["template_id"], build_id=plan["build_id"], template_verified=False,
        requested={**POLICY, "template": plan["template"] + ":" + plan["build_id"]},
        operation=SMOKE, command_timeout_s=2, marker_verified=False, exit_code=None, error=None,
        client_started_utc=datetime.now(UTC).isoformat(), sandbox_id=None, observed=None,
        server_started_utc=None, server_expires_utc=None, expiry_observed=False,
        cleanup="not_requested", kill_ack=None, absent_after_kill=None,
        physical_termination_verified=False,
        billing=dict(max_usd_micros=FIXED["max_usd_micros"], actual_usd_micros=None,
                     status="requires_reconciliation"),
    )
    amounts = dict(launches=1, usd_micros=FIXED["max_usd_micros"])
    with closing(Ledger(directory / "budget.db", Budget(30 * SECOND, **amounts))) as ledger:
        if not ledger.reserve(request_id, Budget(29 * SECOND, **amounts)):
            raise ValueError("reservation denied")
        _save(directory, "intent.json", record)
        _attempt(sdk, client, plan, directory, record, started + 29, key)
        record["client_stopped_utc"] = datetime.now(UTC).isoformat()
        record["elapsed_ns"] = round((time.monotonic() - started) * SECOND)
        if record["elapsed_ns"] > 29 * SECOND:
            record["error"] = "timeout"
        _save(directory, "report.json", record)
        # No per-instance receipt in these SDK responses. Never invent a settlement.
    return record


def main(args):
    if (len(args) != 3 or args[:2] != ["--live", "--approve-sha256"]
            or not re.fullmatch("[a-f0-9]{64}", args[2])):
        print("Requires --live --approve-sha256 and the reviewed private plan.", file=sys.stderr)
        return 2
    try:
        report = run_once(args[2])
    except (Exception, KeyboardInterrupt):
        print("Smoke blocked or interrupted. Inspect local records. No retry.", file=sys.stderr)
        return 1
    print("Inspect runs/phase-5c-smoke/report.json. Billing unresolved. No retry.")
    if report["error"] or not report["marker_verified"] or report["cleanup"] != "ack_and_absent":
        return 1
    print("Marker verified. Kill acknowledged and ID absent. Physical termination unverified.")
    return 0


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    sys.exit(main(sys.argv[1:]))
