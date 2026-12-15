"""One offline single-agent proposal attempt and optional simulated evaluation."""

import json
import os
import sqlite3
import sys
from collections.abc import Callable
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256

from . import phase4e, simulation
from .accounting import COUNTERS, Budget, Ledger, recover
from .histogram import PROBLEM
from .phase4e import OBJECTIVE
from .screening import MESSAGE_LIMIT, MalformedProposal, extract_source

RUN = phase4e.ROOT / "runs" / "phase-5a"
ATTEMPT = "replay-1"
LIMIT = Budget(30_000_000_000, attempts=1)
CHARGES = {key: getattr(simulation.REQUEST, key) for key in COUNTERS}
Proposer = Callable[[bytes], bytes]  # Verified public prompt in, one untrusted reply out.


def _report(status, *, original=None, reason=None):
    checks = "failed" if reason == "malformed_response" else "unassessed"
    return {
        "schema": "single-agent-replay/v1",
        "task": PROBLEM,
        "objective": OBJECTIVE,
        "status": status,
        "reason": reason,
        "attempt": ATTEMPT,
        "replay_usage": {"model_calls": 0, **CHARGES},
        "archive_manifest_sha256": phase4e.MANIFEST_SHA256,
        "original_capture": original,
        "structural_checks": "passed" if status == "captured_inert" else checks,
        "execution": "blocked",
        "correctness": "unverified",
        "performance": "unmeasured",
        "confirmation": "not_attempted",
    }


def _write(name: str, data: bytes, *, directory=None) -> None:
    with ((directory or RUN) / name).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _attempt(propose: Proposer) -> dict:
    try:
        manifest, prompt = phase4e.request()
        response = propose(prompt)
        source = extract_source(response)
        phase4e.verify(manifest, response, source)
    except phase4e.MissingArtifact:
        return _report("rejected", reason="missing_artifact")
    except MalformedProposal:
        return _report("rejected", reason="malformed_response")
    except phase4e.InvalidEvidence:
        return _report("rejected", reason="invalid_evidence")

    # A normal return from this permanent, payload-free denial is a policy fault.
    try:
        simulation.require_execution()
    except simulation.ExecutionDisabled:
        pass
    else:
        raise RuntimeError("execution gate unexpectedly returned")

    _write("prompt.txt", prompt)
    _write("response.txt", response)
    _write("source.txt", source)
    return _report("captured_inert", original=manifest)


def _encode(report: dict) -> bytes:
    return (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("ascii")


def run(task: str, objective: str, *, propose: Proposer = phase4e.replay_proposal,
        attempts: int = 1) -> dict:
    """Create once. A rejection spends the slot. Never resume uncertain work."""
    if task != PROBLEM or objective != OBJECTIVE:
        raise ValueError("only the frozen histogram objective is supported")
    if type(attempts) is not int or attempts not in (0, 1):
        raise ValueError("at most one replay attempt")
    if RUN.resolve() != RUN:
        raise ValueError("unexpected run path")
    RUN.mkdir(mode=0o700, parents=True)
    limit = Budget(LIMIT.wall_ns, attempts=attempts)
    with closing(Ledger(RUN / "budget.db", limit)) as ledger:
        if ledger.reserve(ATTEMPT, simulation.REQUEST):
            data = _encode(_attempt(propose))
            _write("pending.json", data)
            # Completion refers to handling the reply, including a rejection.
            digest = sha256(data).hexdigest()
            if ledger.settle(ATTEMPT, "completed", observation=digest, **CHARGES) == "open":
                ledger.finish()

    accounting = recover(RUN / "budget.db")
    report = _inspect(accounting, "pending.json")
    if accounting["status"] == "completed":
        (RUN / "pending.json").rename(RUN / "report.json")
    return report


def inspect_run() -> dict:
    """Read only our stopped, trusted local ledger. Never call the proposer."""
    path = RUN / "budget.db"
    if path.resolve() != path or not path.is_file():
        raise ValueError("missing or redirected ledger")
    return _inspect(recover(path), "report.json")


def _inspect(accounting: dict, name: str) -> dict:
    if accounting["status"] != "completed":
        return {"status": accounting["status"], "held": accounting["held"]["attempts"],
                "spent": accounting["spent"]["attempts"], "blocked": accounting["blocked"]}
    results = accounting["results"]
    if accounting["limit"] != asdict(LIMIT) or list(results) != [ATTEMPT]:
        raise ValueError("unexpected replay ledger")
    event = results[ATTEMPT]
    raw = phase4e.read_data(RUN / name, 8192)
    if (event["kind"] != "completed"
            or any(event["actual"][k] != n for k, n in CHARGES.items())
            or event["observation"] != sha256(raw).hexdigest()):
        raise ValueError("uncommitted report")

    for reason in ("missing_artifact", "malformed_response", "invalid_evidence"):
        rejection = _report("rejected", reason=reason)
        if raw == _encode(rejection):
            return rejection
    manifest, prompt = phase4e.request()
    response = phase4e.read_data(phase4e.ARCHIVE / "response.txt", MESSAGE_LIMIT)
    source = extract_source(response)
    phase4e.verify(manifest, response, source)
    for name, data in (("prompt.txt", prompt), ("response.txt", response), ("source.txt", source)):
        if phase4e.read_data(RUN / name, len(data)) != data:
            raise ValueError("changed replay artifact")
    expected = _report("captured_inert", original=manifest)
    if raw != _encode(expected):
        raise ValueError("inconsistent report")
    return expected


def _managed(smoke):
    """Reserve the entire simulation once. Reopening only verifies committed data."""
    from . import evaluation

    directory = RUN.with_name("phase-5b-smoke" if smoke else "phase-5b")
    db = directory / "budget.db"
    if db.resolve() != db:
        raise ValueError("unexpected study path")
    fresh = not directory.exists()
    digest = None
    if not smoke:
        proposal = run(PROBLEM, OBJECTIVE) if fresh and not RUN.exists() else inspect_run()
        if proposal["status"] != "captured_inert":
            raise ValueError("no verified replay")
        digest = proposal["original_capture"]["files"]["source.txt"]["sha256"]
        if digest != evaluation.CANDIDATE:
            raise ValueError("unapproved candidate")

    count = 1 if smoke else evaluation.MAX_LAUNCHES
    request = Budget(evaluation.ARM_NS * count, evaluations=count, launches=count)
    limit = Budget(request.wall_ns + evaluation.ARM_NS, evaluations=count, launches=count)
    key = "simulated-smoke" if smoke else "simulated-development"
    bound = 128 * 1024
    if fresh:
        directory.mkdir(mode=0o700, parents=True)
        with closing(Ledger(db, limit)) as ledger:
            if not ledger.reserve(key, request):
                raise ValueError("simulation budget exhausted")
            report = evaluation.simulate(digest)
            raw = _encode(report)
            if len(raw) > bound:
                raise ValueError("oversized report")
            _write("pending.json", raw, directory=directory)
            records = list(evaluation.launches(report))
            if any(r["cleanup"] != "ack_and_absent" for r in records):
                raise ValueError("uncertain termination")
            # A committed simulation can itself describe a failed check.
            if ledger.settle(key, "completed", observation=sha256(raw).hexdigest(),
                             evaluations=len(records), launches=len(records)) == "open":
                ledger.finish()

    accounting = recover(db)
    if (accounting["status"] != "completed" or accounting["limit"] != asdict(limit)
            or list(accounting["results"]) != [key]):
        raise ValueError("incomplete simulation")
    path = directory / ("pending.json" if fresh else "report.json")
    raw = phase4e.read_data(path, bound)
    event = accounting["results"][key]
    if event["kind"] != "completed" or event["observation"] != sha256(raw).hexdigest():
        raise ValueError("uncommitted simulation")
    report = json.loads(raw)
    if (report.get("schema") != "managed-simulation/v1" or report.get("evidence") != "simulated"
            or report.get("source_sha256") != digest or report.get("execution") != "blocked"
            or ("smoke" in report) != smoke):
        raise ValueError("invalid simulation")
    records = list(evaluation.launches(report))
    if (len(records) != event["actual"]["launches"] or len(records) != event["actual"]["evaluations"]
            or any(r["cleanup"] != "ack_and_absent" for r in records)
            or (report["status"] == "simulation_complete" and
                (len(records) != count or any(r["error"] is not None for r in records)))):
        raise ValueError("inconsistent launch evidence")
    if fresh:
        path.rename(directory / "report.json")
    return report


def _demo(smoke):
    try:
        report = _managed(smoke)
    except KeyboardInterrupt:
        print("Simulation interrupted. Preserve the records. No retry.", file=sys.stderr)
        return 130
    except (OSError, sqlite3.Error, ValueError, RuntimeError):
        print("Simulation blocked. Preserve the ledger and any pending evidence. No retry.",
              file=sys.stderr)
        return 1
    folder = "phase-5b-smoke" if smoke else "phase-5b"
    print("Evolve | SIMULATED E2B | 0 remote launches | $0 spent")
    if report["status"] != "simulation_complete":
        print(f"Stopped without a result. Inspect runs/{folder}/report.json", file=sys.stderr)
        return 1
    if smoke:
        print("Fixed printf fixture | no proposal | simulated kill and absence checked")
    else:
        print(f"Phase 4E | {PROBLEM} | verified SHA-256 {report['source_sha256']}")
        print("Request | 2 validation arms + 5 matched pairs | Counter fixture on both sides")
        print(f"Oracle and API checks | {report['validation']['B']['checked']} simulated cases per arm")
        print("Synthetic service timings | warm-up excluded | variation and order in report")
        print("Candidate unexecuted | correctness unverified | performance unmeasured | no confirmation")
    print(f"Report saved in runs/{folder}/report.json")
    return 0


def main(args: list[str]) -> int:
    if args in (["evaluate", "--simulate"], ["smoke-e2b", "--simulate"]):
        return _demo(args[0] == "smoke-e2b")
    if args == ["smoke-e2b", "--live"]:
        print("Live smoke disabled. Separate review and explicit provider, account, transfer "
              "and spending approval required.", file=sys.stderr)
        return 2
    if args != ["replay"]:
        help_requested = args in (["-h"], ["--help"])
        print("Usage: python3.12 -E -S -B -m evolve.workflow "
              "{replay | evaluate --simulate | smoke-e2b --simulate}\n"
              "Offline only. Live proposals and execution are disabled.",
              file=sys.stdout if help_requested else sys.stderr)
        return 0 if help_requested else 2
    try:
        report = inspect_run() if RUN.exists() else run(PROBLEM, OBJECTIVE)
    except KeyboardInterrupt:
        print("Replay interrupted. Preserve the records for review.", file=sys.stderr)
        return 130
    except (OSError, sqlite3.Error, ValueError, RuntimeError):
        print("Replay could not be verified. Preserve the records for review.", file=sys.stderr)
        return 1
    if report["status"] != "captured_inert":
        print(json.dumps(report, sort_keys=True), file=sys.stderr)
        return 1

    capture = report["original_capture"]
    source = capture["files"]["source.txt"]
    print(f"Evolve | single-agent replay | {report['task']}")
    print(report["objective"])
    print(f"Attempt 1/1 | Phase 4E | requested {capture['model_requested']} "
          f"({capture['reasoning_effort_requested']})")
    print(f"Proposal {report['status']} | {source['bytes']} bytes | SHA-256 {source['sha256']}")
    print(f"Commitments verified | text checks {report['structural_checks']}")
    print(f"Execution {report['execution']} | correctness {report['correctness']} | "
          f"performance {report['performance']} | no confirmation")
    print("Replay used 0 model calls and 0 launches. Original tokens and cost unknown.")
    print("Report saved in runs/phase-5a/report.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
