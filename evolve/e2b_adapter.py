"""E2B 2.68.0 call sequence. The only binding is the in-process SDK double."""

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


def _line(events):
    # CommandHandle decodes UTF-8. One outstanding request, one ASCII line.
    parts = []
    left = MAX_LINE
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


def _settings(info):
    ttl = (info.end_at - info.started_at).total_seconds()
    if (info.template_id != TEMPLATE
            or info.state != "running" or ttl != POLICY["timeout"]
            or type(info.cpu_count) is not int or info.cpu_count != POLICY["cpu_count"]
            or type(info.memory_mb) is not int or info.memory_mb != POLICY["memory_mb"]
            or info.allow_internet_access is not False or info.volume_mounts != []
            or not info.network or info.network.get("allow_public_traffic") is not False
            or info.network.get("expose_localhost_ports") is not False
            or any(info.network.get(k) for k in ("allow_out", "rules", "egress_proxy", "dns_servers"))
            or not info.lifecycle or info.lifecycle.get("on_timeout") != "kill"
            or info.lifecycle.get("auto_resume") is not False):
        raise Fault("configuration_mismatch")
    return dict(template_id=info.template_id, cpu_count=info.cpu_count, memory_mb=info.memory_mb,
                ttl_s=ttl, internet=info.allow_internet_access, mounts=len(info.volume_mounts),
                **{k: info.network[k] for k in POLICY["network"]},
                **{k: info.lifecycle[k] for k in POLICY["lifecycle"]})


def _command(box, target, payloads, clock, deadline, record):
    smoke = target == SMOKE
    active = record["command_timeout_s"]
    start_command = clock()
    deadline = min(deadline, start_command + active * SECOND)
    if start_command >= deadline:
        raise TimeoutError
    handle = box.commands.run(
        target, shell=["/usr/bin/printf", "%s\\n"] if smoke else ["/opt/evolve/histogram-v1"],
        user="user", background=True, stdin=not smoke, timeout=active,
        retain_output=False,
    )
    events = iter(handle)
    if _line(events) != (SMOKE if smoke else f"ready:{target}"):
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
    if not smoke:
        handle.close_stdin(request_timeout=CONTROL["request_timeout"])
        if _line(events) != f"end:{len(payloads)}":
            raise Fault("api_or_end_failure")
    if next(events, None) is not None:
        raise Fault("trailing_output")
    result = handle.wait()
    if type(result.exit_code) is not int or result.exit_code != 0 or result.error:
        raise Fault("command_failed")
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
            record["observed"] = _settings(info)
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
