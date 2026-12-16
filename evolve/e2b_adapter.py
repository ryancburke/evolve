"""Offline histogram adapter and shared E2B policy and marker checks."""

import re
from hashlib import sha256

from .e2b_fixture import SandboxNotFoundException, SimulatedE2B, Timeline
from .managed_harness import HEADER, MAX_BYTES, MAX_CASES, MAX_LINE, MAX_TOTAL

CANDIDATE = "3d0c1824ec8c023aaeff6674637d1033695b21ef6f09c1c8511244654e7e746f"
SMOKE = "evolve-smoke-v1"
TEMPLATE = "fixture-only"
SECOND = 10**9
MAX_LAUNCHES = 12
ARM_NS = 30 * SECOND
CONTROL = dict(request_timeout=2, retries=0)
POLICY = dict(template=TEMPLATE, timeout=10, cpu_count=1, memory_mb=512,
              allow_internet_access=False, envs={}, volume_mounts={}, debug=False,
              network=dict(allow_public_traffic=False, expose_localhost_ports=False),
              lifecycle=dict(on_timeout="kill", auto_resume=False), **CONTROL)


class Fault(ValueError):
    """Fixed local reason codes. Never echo provider exceptions or guest output."""


def frames(cases):
    if not 0 < len(cases) <= MAX_CASES:
        raise Fault("case_budget")
    total = 0
    result = []
    for index, (kind, data) in enumerate(cases):
        if type(data) is not bytes or len(data) > MAX_BYTES:
            raise Fault("input_size")
        if kind != b"B" and (kind not in (b"A", b"S", b"D", b"L") or data):
            raise Fault("invalid_case")
        total += len(data)
        if total > MAX_TOTAL:
            raise Fault("input_budget")
        result.append(HEADER.pack(index, kind, len(data)) + data)
    return result


def _line(events, limit=MAX_LINE):
    # CommandHandle decodes UTF-8. One outstanding request, one ASCII line.
    parts = []
    left = limit
    for out, err, pty in events:
        if err is not None or pty is not None:
            raise Fault("unexpected_stream")
        if type(out) is not str or not out or len(out) > left:
            raise Fault("output_limit")
        if not out.isascii() or "\n" in out[:-1]:
            raise Fault("malformed_frame")
        parts.append(out)
        left -= len(out)
        if out.endswith("\n"):
            return "".join(parts)[:-1]
    raise Fault("short_response")


def settings(info, template_id, *, observed=None):
    """Keep bounded readback even on drift. Never record unknown strings or mount data."""
    ttl = (info.end_at - info.started_at).total_seconds()
    network, lifecycle = info.network or {}, info.lifecycle or {}

    def flag(value):
        return value if type(value) is bool else None

    def size(value):
        return value if type(value) is int and 0 <= value <= 2**31 else None

    result = dict(template_id=template_id if info.template_id == template_id else None,
                  cpu_count=size(info.cpu_count), memory_mb=size(info.memory_mb),
                  ttl_s=ttl, internet=flag(info.allow_internet_access),
                  mounts=len(info.volume_mounts) if type(info.volume_mounts) is list else None,
                  **{k: flag(network.get(k)) for k in POLICY["network"]},
                  on_timeout="kill" if lifecycle.get("on_timeout") == "kill" else None,
                  auto_resume=flag(lifecycle.get("auto_resume")))
    extras = any(network.get(k) for k in ("allow_out", "rules", "egress_proxy", "dns_servers"))
    if observed is not None:
        observed.update(result, running=info.state == "running", egress_overrides=extras)
    if (None in result.values() or info.state != "running" or ttl != POLICY["timeout"]
            or result["cpu_count"] != POLICY["cpu_count"] or result["memory_mb"] != POLICY["memory_mb"]
            or result["internet"] or result["mounts"] or extras or result["auto_resume"]
            or any(result[k] for k in POLICY["network"])):
        raise Fault("configuration_mismatch")
    return result


def _finish(handle, events):
    end = object()
    if next(events, end) is not end:
        raise Fault("trailing_output")
    result = handle.wait()
    if (type(result.exit_code) is not int or result.exit_code != 0
            or result.error not in (None, "") or result.stdout is not None
            or result.stderr is not None):
        raise Fault("command_failed")


def smoke_command(box):
    """Only command shared with the separately gated real binding. No payload."""
    handle = box.commands.run(
        SMOKE, shell=["/usr/bin/printf", "%s\\n"], user="user",
        background=True, stdin=False, timeout=2, retain_output=False,
    )
    events = iter(handle)
    if _line(events, len(SMOKE) + 1) != SMOKE:
        raise Fault("wrong_identity")
    _finish(handle, events)


def _command(box, target, payloads, clock, deadline, record):
    active = record["command_timeout_s"]
    start_command = clock()
    deadline = min(deadline, start_command + active * SECOND)
    if start_command >= deadline:
        raise TimeoutError
    if target == SMOKE:
        smoke_command(box)
        record["ready_ns"] = clock() - start_command
        if clock() > deadline:
            raise TimeoutError
        return []
    handle = box.commands.run(
        target, shell=["/opt/evolve/histogram-v1"],
        user="user", background=True, stdin=True, timeout=active,
        retain_output=False,
    )
    events = iter(handle)
    if _line(events) != f"ready:{target}":
        raise Fault("wrong_identity")
    record["ready_ns"] = clock() - start_command
    answers = []
    for index, frame in enumerate(payloads):
        start = clock()
        if start >= deadline:
            raise TimeoutError
        handle.send_stdin(frame, request_timeout=CONTROL["request_timeout"])
        reply = _line(events)
        stop = clock()
        if stop > deadline:
            raise TimeoutError
        if not reply.startswith(f"{index:03}:"):
            raise Fault("invalid_observation")
        if record["timed"]:
            if stop <= start:
                raise Fault("invalid_observation")
            record["service_ns"].append(stop - start)
        answers.append(reply[4:])
    handle.close_stdin(request_timeout=CONTROL["request_timeout"])
    if _line(events) != f"end:{len(payloads)}":
        raise Fault("api_or_end_failure")
    _finish(handle, events)
    if clock() > deadline:
        raise TimeoutError
    return answers


def _cleanup(box, record):
    try:
        if "sandbox_id" not in record or box.sandbox_id != record["sandbox_id"]:
            return
        record["kill_ack"] = box.kill(**CONTROL) is True
        try:
            box.get_info(**CONTROL)
        except SandboxNotFoundException:
            record["absent_after_kill"] = True
    except Exception:
        return  # Uncertain even after an acknowledgement.


class E2BAdapter:
    """One sequential simulated study. No caller-supplied client, template or command."""

    def __init__(self):
        self._clock = Timeline()
        self._sdk = SimulatedE2B(self._clock)
        self._keys = set()
        self._ids = set()
        self._blocked = False

    def launch(self, key: str, target: str, cases: list, *, timed=False) -> tuple[dict, list[str]]:
        if (self._blocked or key in self._keys or len(self._keys) >= MAX_LAUNCHES
                or not re.fullmatch("[a-z0-9-]{1,48}", key)):
            raise Fault("dispatch_blocked")
        if target not in (CANDIDATE, "counter", SMOKE) or (target == SMOKE and (cases or timed)):
            raise Fault("unapproved_request")
        payloads = [] if target == SMOKE else frames(cases)
        self._keys.add(key)
        self._blocked = True
        inputs = sha256()
        for frame in payloads:
            inputs.update(frame)
        clock = self._clock
        started = clock()
        record = dict(key=key, target=target, input_sha256=inputs.hexdigest(),
                      command_timeout_s=2 if target == SMOKE else 6,
                      requests=len(payloads), start_ns=started, timed=timed, service_ns=[], error=None,
                      kill_ack=False, absent_after_kill=False)
        box = None
        answers = []
        try:
            box = self._sdk.create(idempotency_key=key, **POLICY)
            record["provision_ns"] = clock() - started
            if (not re.fullmatch("[a-zA-Z0-9-]{1,64}", box.sandbox_id)
                    or box.sandbox_id in self._ids):
                raise Fault("invalid_identity")
            self._ids.add(box.sandbox_id)
            record["sandbox_id"] = box.sandbox_id
            info = box.get_info(**CONTROL)
            if info.sandbox_id != record["sandbox_id"] or box.sandbox_id != record["sandbox_id"]:
                box = None  # Identity disputed. Never retarget a kill from a readback.
                raise Fault("invalid_identity")
            record["observed"] = settings(info, TEMPLATE)
            record["preflight_ns"] = clock() - started - record["provision_ns"]
            deadline = started + POLICY["timeout"] * SECOND
            answers = _command(box, target, payloads, clock, deadline, record)
            # Local fixture provenance, never a field parsed from guest stdout.
            if target != SMOKE and type(self._sdk) is SimulatedE2B:
                record["observer"] = "trusted_fixture"
        except Fault as exc:
            record["error"] = str(exc)
        except TimeoutError:
            record["error"] = "timeout"
        except (ConnectionError, EOFError):
            record["error"] = "interrupted_transport"
        except Exception:
            record["error"] = "provider_error"
        finally:
            teardown = clock()
            if box is not None:
                _cleanup(box, record)
            record["teardown_ns"] = clock() - teardown
            record["elapsed_ns"] = clock() - started
            if record["elapsed_ns"] > ARM_NS:
                record["error"] = "timeout"
        record["cleanup"] = ("ack_and_absent" if record["kill_ack"]
                             and record["absent_after_kill"] else "uncertain")
        if record["cleanup"] == "uncertain" and record["error"] is None:
            record["error"] = "cleanup_uncertain"
        self._blocked = record["error"] is not None
        return record, [] if self._blocked else answers
