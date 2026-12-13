"""Opt-in local failure drills for the approved three-second sleep fixture only."""

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from evolve.accounting import recover
from evolve.isolation import (DOCKER, ENV, PENDING, SSH, _capture, _control,
                              preflight, require)


def entries(path):
    if not path.exists():
        return []
    require(path.stat().st_size <= 262144, "unbounded log")
    # Ignore a partial last line while the producer is still running.
    return [json.loads(row) for row in path.read_bytes().splitlines(keepends=True)
            if row.endswith(b"\n")]


def wait_until(read, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = read()
        if value:
            return value
        time.sleep(0.01)
    raise RuntimeError("missed drill window")


def arm(previous):
    new = set(Path("runs").glob("*/events.jsonl")) - previous
    require(len(new) <= 1, "concurrent runs")
    for path in new:
        for event in entries(path):
            if event.get("armed") == "deadline":
                return path.parent, event["container"]


def namespaces(pid):
    names = ("mnt", "pid", "net", "ipc", "uts", "cgroup", "user")
    paths = [f"/proc/{p}/ns/{name}" for p in (1, pid) for name in names]
    values = _control(*SSH, "sudo", "readlink", *paths).splitlines()
    require(len(values) == 2 * len(names), "missing namespace")
    private = {name: values[i] != values[i + len(names)] for i, name in enumerate(names)}
    require(all(private[k] for k in names[:-1]), "unexpected shared namespace")
    return private


def interrupt_daemon():
    # Only the dedicated guest's main dockerd process. Arm automatic recovery first.
    restore = ("systemctl", "kill", "--kill-whom=main", "--signal=CONT", "docker.service")
    _control(*SSH, "sudo", "systemd-run", "--on-active=5s", "--timer-property=AccuracySec=100ms",
             "--collect", "/usr/bin/systemctl", *restore[1:])
    try:
        _control(*SSH, "sudo", "systemctl", "kill", "--kill-whom=main",
                 "--signal=STOP", "docker.service")
        require(_capture((*DOCKER, "ps"), 0.4)[0] == "deadline", "daemon still responding")
        time.sleep(2.6)
    finally:
        _control(*SSH, "sudo", *restore)


def exercise(mode):
    previous = set(Path("runs").glob("*/events.jsonl"))
    with subprocess.Popen([sys.executable, "-E", "-S", "-B", "-m", "evolve.isolation",
                           "--deadline-only"], env=ENV, stderr=subprocess.DEVNULL,
                          start_new_session=True) as child:
        try:
            directory, cid = wait_until(lambda: arm(previous), 30)
            def running():
                pid = int(_control(*DOCKER, "inspect", "-f", "{{.State.Pid}}", cid))
                return pid if pid > 1 else None
            pid = wait_until(running, 0.25)
            if mode in ("stall", "daemon"):
                child.send_signal(signal.SIGSTOP)
            elif mode == "cancel":
                child.send_signal(signal.SIGINT)
            else:
                child.kill()
            if mode == "daemon":
                interrupt_daemon()
            private = namespaces(pid) if mode == "stall" else None
            log = directory / "deadline.jsonl"
            def finished():
                return next((e for e in entries(log) if e.get("verified_empty")), None)
            result = wait_until(finished, 18)
            require(not _control(*DOCKER, "ps", "-aq") and not PENDING.exists(), "cleanup")
        finally:
            if mode == "cancel":
                child.wait(timeout=45)
            elif child.poll() is None:
                child.kill()
    report = recover(directory / "budget.db")
    expected = "watchdog" if mode in ("stall", "daemon") else "supervisor_lost"
    require(result["trigger"] == expected, "wrong termination path")
    data = entries(log)
    require(any(e.get("removed") == cid for e in data), "wrong container removed")
    require(any(e.get("exit_state") == "exited 137" for e in data), "kill not proven")
    if mode == "daemon":
        require(any("daemon_unavailable" in e for e in data), "outage not observed")
    if mode == "cancel":
        require(report["results"]["deadline"]["kind"] == "cancelled", "lost cancellation")
    else:
        require(child.returncode == -9 and report["held"]["launches"] == 1
                and report["incomplete"] == "deadline", "missing hold")
    summary = dict(mode=mode, run=directory.name, trigger=expected,
                   namespace_private=private, held=report["held"]["launches"])
    (directory / "drill.json").write_text(json.dumps(summary, sort_keys=True))
    print(summary, flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        ENV["DOCKER_CONFIG"] = tmp
        preflight(lambda **fields: None)
        for scenario in ("kill", "cancel", "stall", "daemon"):
            exercise(scenario)
