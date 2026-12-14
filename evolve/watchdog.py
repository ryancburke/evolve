"""One independent session per fixed diagnostic. No candidate command channel."""

import json
import os
import select
import sys
import tempfile
import time
from pathlib import Path

from . import isolation as iso
from .isolation import SSH, DOCKER, PENDING, require, _control

GROUP = "/sys/fs/cgroup" + iso.PARENT
# No process outside the new, empty diagnostic subtree is subject to these limits.
BASE = {"memory.swap.max": "0", "memory.max": str(iso.MEM), "pids.max": "16",
        "cpu.max": "100000 100000"}
STRICT = {"cpu": {"cpu.max": "1000 500000"}, "memory": {"memory.max": "65536"},
          "pids": {"pids.max": "0"}}


def write_control(name, value):
    require(name in (*BASE, "cgroup.kill", "cgroup.subtree_control"), "unexpected control")
    code, out, _ = iso._capture((*SSH, "sudo", "tee", GROUP + "/" + name),
                                2, 1024, (value + "\n").encode())
    require(code == 0 and out.decode().strip() == value, "cgroup write failed")


def configure(task, save):
    _control(*SSH, "sudo", "mkdir", GROUP)
    write_control("cgroup.subtree_control", "+cpu +memory +pids")
    expected = BASE | STRICT.get(task, {})
    for key, value in expected.items():
        write_control(key, value)
    actual = _control(*SSH, "cat", *(GROUP + "/" + k for k in expected)).splitlines()
    save(requested=expected, observed=actual)
    require(actual == list(expected.values()), "parent limit mismatch")


def counters(name):
    lines = _control(*SSH, "cat", GROUP + "/" + name).splitlines()
    return {k: int(v) for k, v in (line.split() for line in lines)}


def wait_for_end(fd, seconds):
    readable, _, _ = select.select([fd], [], [], seconds)
    if not readable:
        return "watchdog"
    message = os.read(fd, 2)
    require(message in (b"D", b""), "unexpected supervisor message")
    return "returned" if message else "supervisor_lost"


def check_pressure(task, stats, cid, save):
    if task == "cpu":
        require(stats["cpu.stat"]["nr_throttled"] > 0, "no CPU throttling observed")
    if task == "memory":
        require(stats["memory.events"]["max"] > 0 and stats["memory.events"]["oom_kill"] > 0,
                "no memory denial observed")
    if task == "pids":
        # On this guest the parent pids.events can remain zero after a child denial.
        journal = _control(*SSH, "sudo", "journalctl", "-k", "-g",
                           "fork rejected by pids controller", "--no-pager", "-n", "3")
        expected = "fork rejected by pids controller in " + iso.PARENT + "/" + cid
        require(any(line.endswith(expected) for line in journal.splitlines()),
                "missing container-specific kernel denial")
        save(pid_denial=expected)


def teardown(cid, baseline, save):
    # First cut off the entire subtree over SSH, even if dockerd cannot respond.
    started = time.monotonic_ns()
    write_control("cgroup.kill", "1")
    stopped = time.monotonic_ns()
    # SIGKILL is asynchronous. Do not equate accepting the write with exit.
    for i in range(12):
        if counters("cgroup.events")["populated"] == 0:
            break
        time.sleep(0.1)
        write_control("cgroup.kill", "1")
    empty_at = time.monotonic_ns()
    stats = {k: counters(k) for k in ("cgroup.events", "cpu.stat", "memory.events", "pids.events")}
    save(kill_ns=stopped - started, empty_at=empty_at, rechecks=i, counters=stats)
    # Retry only on the same daemon. Never infer absence from a failed lookup.
    for attempt in range(5):
        require(iso.socket_identity() == baseline[2], "socket replacement")
        code, out, _ = iso._capture((*DOCKER, "info", "--format", "{{.ID}}"), 1)
        if code == 0:
            require(out.decode().strip() == baseline[1], "daemon replacement")
            break
        save(daemon_unavailable=attempt + 1)
        time.sleep(0.25)
    else:
        raise RuntimeError("unverified daemon")
    require(_control(*DOCKER, "ps", "-aq", "--no-trunc") == cid, "unexpected inventory")
    state = _control(*DOCKER, "inspect", "-f", "{{.State.Status}} {{.State.ExitCode}}", cid)
    iso.cleanup(save, cid)
    save(exit_state=state)
    require(counters("cgroup.events")["populated"] == 0, "guest tasks remain")
    _control(*SSH, "sudo", "rmdir", GROUP)
    require(_control(*SSH, "test", "!", "-e", GROUP) == "", "cgroup remains")
    return stats, state


def _announce(cid):
    # stdout is exclusively the readiness frame. stdin stays open for completion.
    require(os.write(1, cid.encode("ascii")) == 64, "short guard notification")
    os.close(1)


def guard(task, identity, save):
    require(task in iso.TASKS, "unknown diagnostic")
    probe = iso.TASKS[task]
    with tempfile.TemporaryDirectory() as tmp:
        iso.ENV["DOCKER_CONFIG"] = tmp
        baseline = iso.preflight(save)
        require(iso.digest(json.dumps(baseline).encode()) == identity, "runtime drift")
        profile = Path(tmp) / "policy.json"
        profile.write_text(json.dumps(iso.FILTER))
        # A persistent fence blocks reuse on any uncertain creation or teardown.
        with PENDING.open("x") as marker:
            iso.evidence(marker, task=task, guard=os.getpid())
            configure(task, save)
            cid = iso._create(probe, baseline[0], profile, save)
            iso.evidence(marker, container=cid)
        seconds = 0.7 if task == "deadline" else 5
        armed = time.monotonic_ns()
        try:
            _announce(cid)
            reason = wait_for_end(0, seconds)
        finally:
            trigger = time.monotonic_ns()
            stats, state = teardown(cid, baseline, save)
        verified = time.monotonic_ns()
        if task == "deadline":
            require(state == "exited 137", "deadline worker kill not established")
        if reason == "returned":
            check_pressure(task, stats, cid, save)
        save(trigger=reason, elapsed_ns=trigger - armed, limit_s=seconds, verified_empty=True,
             armed_ns=armed, verified_ns=verified, verified_id=cid)
        PENDING.unlink()
        if reason != "returned":
            sys.exit(2)


if __name__ == "__main__":
    def save(**fields):
        iso.evidence(sys.stderr, **fields)

    try:
        guard(sys.argv[1], sys.argv[2], save)
    except Exception as exc:
        save(failed=type(exc).__name__, detail=str(exc)[:300])
        sys.exit(1)
