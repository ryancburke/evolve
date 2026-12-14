"""Offline audit of the fixed Phase 2B archives. No live probe entry point."""

import json
from pathlib import Path
from statistics import median

from . import isolation as iso
from . import report, watchdog
from .accounting import recover
from .isolation import require
from .planning import SECOND, project, total

REFERENCE = Path(__file__).resolve().parents[1] / "docs/evidence/phase-2b.json"
NORMAL = ("status", "limits", "network", "environment", "mounts")


def timings(log, task, trigger, charge):
    """Use only the guard's clock for subintervals. Charge spans the whole trial."""
    limit = 0.7 if task == "deadline" else 5
    require(log["limit_s"] == limit and log["trigger"] == trigger, "wrong guard condition")
    start, elapsed, end, kill = (log[k] for k in ("armed_ns", "elapsed_ns", "verified_ns", "kill_ns"))
    require(all(type(n) is int and n > 0 for n in (start, elapsed, end, kill)), "invalid timing")
    require(start + elapsed + kill <= log["empty_at"] <= end, "guard chronology")
    require(trigger != "watchdog" or elapsed >= limit * SECOND, "early watchdog")
    if charge is not None:
        require(type(charge) is int and end - start <= charge <= 100 * SECOND,
                "inconsistent ledger duration")
    return dict(guard_s=limit, trigger=trigger, trigger_ns=elapsed, kill_command_ns=kill,
                verified_ns=end-start, teardown_ns=end-start-elapsed, ledger_ns=charge)


def _guard(directory, task, arm, trigger, charge):
    rows, _ = report.read(directory / (task + ".jsonl"))
    log = {k: v for row in rows for k, v in row.items()}
    require(arm["armed"] == task and arm["container"] == log["container"] == log["removed"],
            "unmatched removal")
    iso.check_mounts(log["guest_mounts"])
    require(log["user"] == "65534:65534" and log["pipe_bytes"] == iso.LIMIT, "worker drift")
    inspected = log["inspected"]
    opts = inspected["SecurityOpt"]
    require(inspected == iso.HOST | {"SecurityOpt": opts} and len(opts) == 2
            and opts[0] == "no-new-privileges" and opts[1].startswith("seccomp=")
            and json.loads(opts[1][8:]) == iso.FILTER, "inspect drift")
    controls, = [row for row in rows if "observed" in row]
    expected = watchdog.BASE | watchdog.STRICT.get(task, {})
    require(controls["requested"] == expected
            and controls["observed"] == list(expected.values()), "parent limit drift")
    deadline = {"deadline": 0.3, "cpu": 2}.get(task, 5)
    require(arm["deadline"] == deadline, "client deadline drift")
    return dict(client_s=deadline, **timings(log, task, trigger, charge))


def sensitivity(probes):
    """Counterfactual only. Substitute an observed outside-window cost per launch."""
    plan = project()
    one = total(plan.preparation, plan.attempt, plan.protected)
    fixed = one.wall_ns - one.launches * 17 * SECOND
    outside = [probes[t]["ledger_ns"] - probes[t]["trigger_ns"] for t in NORMAL]
    return dict(launches=one.launches, fixed_ns=fixed, original_ns=one.wall_ns,
                ceiling_ns=plan.limit.wall_ns, max_cycle_ns=(plan.limit.wall_ns-fixed)//one.launches,
                outside_median_ns=median(outside),
                ten_second_window_scenario_ns=fixed+one.launches*(10*SECOND+median(outside)))


def audit():
    # Only the operator's original stopped local ledgers are trusted.
    ref = json.loads(REFERENCE.read_text())
    suite = Path("runs") / ref["run"]
    drills = {mode: Path("runs") / data["run"] for mode, data in ref["drills"].items()}
    require(json.loads(report.summarize(suite, drills.values())) == ref, "Phase 2B mismatch")
    rows, _ = report.read(suite / "events.jsonl")
    require(rows[0]["seccomp"] == iso.FILTER and rows[1]["reviewed_argv"] == iso.review_gate(),
            "suite policy drift")
    ledger = recover(suite / "budget.db")
    require(list(ledger["results"]) == list(iso.TASKS), "ledger order")
    probes = {}
    for i, task in enumerate(iso.TASKS):
        arm, result = rows[6+2*i:8+2*i]
        charge = ledger["results"][task]["actual"]["wall_ns"]
        probes[task] = _guard(suite, task, arm, "returned", charge)
        require(result["task"] == task, "trial order")
        if task in ("status", "limits", "network", "mounts", "readonly", "socket", "deadline",
                    "stdout", "stderr"):
            iso.check_result(task, result["outcome"], result["observed"],
                             result["diagnostic"], arm["container"])
        # Phase 2B did not retain the environment payload. Never reconstruct it.
    faults = {}
    for mode, path in drills.items():
        events, _ = report.read(path / "events.jsonl")
        arm, = [row for row in events if "armed" in row]
        state = recover(path / "budget.db")
        require(state["status"] == "interrupted", "drill closure")
        if mode == "cancel":
            require(state["results"]["deadline"]["kind"] == "cancelled", "lost cancellation")
        else:
            require(state["incomplete"] == "deadline" and not state["results"], "lost hold")
        faults[mode] = _guard(path, "deadline", arm, ref["drills"][mode]["trigger"], None)
    return dict(schema="diagnostic-costs/v1", suite=ref["run"], suite_ns=ledger["spent"]["wall_ns"],
                reference_sha256=iso.digest(REFERENCE.read_bytes()), probes=probes, drills=faults,
                sensitivity=sensitivity(probes))


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, indent=2))
