"""Summarise trusted, stopped Phase 2B runs. No launch or network access."""

import hashlib
import json
import sys
from pathlib import Path

from .accounting import recover
from .isolation import LAYER, TASKS, require


def read(path):
    require(path.stat().st_size <= 262144, "log too large")
    raw = path.read_bytes()
    require(raw.endswith(b"\n"), "truncated evidence")
    rows = [json.loads(row) for row in raw.splitlines()]
    require(all(isinstance(row, dict) and "failed" not in row for row in rows), "failed guard")
    return rows, hashlib.sha256(raw).hexdigest()


def summarize(suite, drills):
    rows, checksum = read(suite / "events.jsonl")
    ledger = recover(suite / "budget.db")
    require(rows[-1] == {"verified": list(TASKS)} and ledger["status"] == "completed"
            and ledger["spent"]["launches"] == len(TASKS), "incomplete suite")
    header = {k: v for row in rows for k, v in row.items()}
    require(set(ledger["results"]) == set(TASKS) and header["schema"] == "isolation/v2",
            "different suite")
    require(header["layer"] == LAYER, "different image layer")
    report = {"schema": "phase-2b-summary/v1", "scope": "reviewed diagnostic fixtures only",
              "run": suite.name, "events_sha256": checksum,
              "runtime": {k: header[k] for k in ("image", "layer", "kernel", "reviewed_argv",
                          "tcp_owners", "guest_socket", "profile_sha256", "lima_sha256")},
              "probes": {}, "drills": {}}
    report["runtime"]["daemon"] = header["daemon"].split(" ", 1)[1]

    def guard_result(directory, task):
        events, sha = read(directory / (task + ".jsonl"))
        data = {k: v for row in events for k, v in row.items()}
        require(data["verified_empty"] and data["empty"] and data["removed"] == data["container"]
                and data["image"] == header["image"] and data["daemon"] == header["daemon"]
                and data["counters"]["cgroup.events"]["populated"] == 0, "teardown mismatch")
        return data, {"guard_sha256": sha, "removed": True, "exit": data["exit_state"]}

    for task in TASKS:
        data, result = guard_result(suite, task)
        observation, = [e for e in rows if e.get("task") == task]
        armed, = [e for e in rows if e.get("armed") == task]
        require(ledger["results"][task]["observation"] == task
                and armed["container"] == data["container"] and data["trigger"] == "returned",
                "missing settlement or guard mismatch")
        result["client"] = observation["outcome"]
        if task == "deadline":
            result["trigger_ns"] = data["elapsed_ns"]
        if task == "cpu":
            result["cpu.stat"] = data["counters"]["cpu.stat"]
        if task == "memory":
            result["memory.events"] = data["counters"]["memory.events"]
        if task == "pids":
            result["pids.events"] = data["counters"]["pids.events"]
            result["kernel_denial_matches_id"] = data["pid_denial"].endswith("/" + data["container"])
        if task in ("cpu", "memory", "pids", "limits"):
            result["parent"] = dict(zip(("memory.swap.max", "memory.max", "pids.max", "cpu.max"),
                                        data["observed"], strict=True))
        if task in ("stdout", "stderr"):
            result["bytes_retained"] = observation[task]
        report["probes"][task] = result

    for directory in drills:
        path = directory / "drill.json"
        require(path.stat().st_size <= 4096, "oversized drill summary")
        meta = json.loads(path.read_text())
        data, result = guard_result(directory, "deadline")
        state = recover(directory / "budget.db")
        mode = meta["mode"]
        expected = "supervisor_lost" if mode in ("cancel", "kill") else "watchdog"
        require(meta["trigger"] == expected and meta["held"] == int(mode != "cancel"),
                "unexpected drill outcome")
        require(meta["run"] == directory.name and meta["held"] == state["held"]["launches"]
                and meta["trigger"] == data["trigger"] and result["exit"] == "exited 137",
                "inconsistent drill")
        result.update(meta, trigger_ns=data["elapsed_ns"], kill_command_ns=data["kill_ns"],
                      verified_ns=data["verified_ns"] - data["armed_ns"],
                      daemon_retries=data.get("daemon_unavailable", 0))
        report["drills"][mode] = result
    require(set(report["drills"]) == {"kill", "cancel", "stall", "daemon"}, "missing drill")
    output = json.dumps(report, sort_keys=True, indent=2)
    require(len(output) <= 16384, "summary too large")
    return output


if __name__ == "__main__":
    ids = sys.argv[1:]
    require(len(ids) == 5 and all(s.isascii() and s.isdigit() for s in ids), "expected five run IDs")
    print(summarize(Path("runs") / ids[0], [Path("runs") / name for name in ids[1:]]))
