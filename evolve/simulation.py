"""One fixed offline rehearsal. No source input, executor or model adapter."""

import json
import os
import sys
import time
from contextlib import closing
from dataclasses import asdict, dataclass, replace
from enum import StrEnum
from hashlib import sha256
from pathlib import Path
from typing import Never

from .accounting import Budget, Ledger, recover
from .fixtures import HAND
from .histogram import PROBLEM

SCHEMA = "mock-search/v1"
REQUEST = Budget(5_000_000_000, attempts=1)
# Reviewed hand-case bytes, never Python. The recognised case contains a NUL.
_CASES = {name: data for name, data, _ in HAND}
_PLAN = ("empty", "text", "text", "all")


class Stage(StrEnum):
    READY = "ready"
    RESERVED = "reserved"
    BLOCKED = "execution_blocked"
    EXHAUSTED = "exhausted"
    INTERRUPTED = "interrupted"
    OVERRUN = "overrun"


@dataclass(frozen=True)
class MockProposal:
    task: str
    source: bytes

    def __post_init__(self):
        if type(self.task) is not str or type(self.source) is not bytes:
            raise TypeError("expected task identifier and immutable bytes")

    @property
    def digest(self) -> str:
        return sha256(self.source).hexdigest()


@dataclass(frozen=True)
class Feedback:
    attempt: int
    reason: str


@dataclass(frozen=True)
class Attempt:
    source_sha256: str
    size: int
    mock_admitted: bool
    feedback: Feedback


def rejection(proposal: MockProposal, previous: tuple[Attempt, ...]) -> str | None:
    if proposal.task != PROBLEM:
        return "wrong_task"
    if not proposal.source:
        return "empty"
    if len(proposal.source) > 32768:
        return "oversize"
    if any(a.source_sha256 == proposal.digest for a in previous):
        return "duplicate"
    if proposal.source != _CASES["all"]:
        return "unknown_fixture"
    return None


@dataclass(frozen=True)
class Experiment:
    stage: Stage = Stage.READY
    history: tuple[Attempt, ...] = ()

    @property
    def next_id(self) -> str:
        return f"attempt-{len(self.history) + 1}"

    def reserved(self) -> "Experiment":
        if self.stage != Stage.READY or len(self.history) >= len(_PLAN):
            raise ValueError("unexpected reservation")
        return replace(self, stage=Stage.RESERVED)

    def decide(self) -> "Experiment":
        if self.stage != Stage.RESERVED:
            raise ValueError("no reserved attempt")
        index = len(self.history)
        proposal = MockProposal(PROBLEM, _CASES[_PLAN[index]])
        reason = rejection(proposal, self.history)
        feedback = Feedback(index + 1, reason or "execution_disabled")
        attempt = Attempt(proposal.digest, len(proposal.source), reason is None, feedback)
        stage = Stage.BLOCKED if reason is None else Stage.READY
        return Experiment(stage, self.history + (attempt,))


class ExecutionDisabled(PermissionError):
    pass


def require_execution() -> Never:
    """No payload, backend, configuration switch or permission token."""
    raise ExecutionDisabled("candidate execution is closed")


def _line(value) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def _limit(attempts: int) -> Budget:
    if type(attempts) is not int or not 0 <= attempts <= len(_PLAN):
        raise ValueError("invalid attempt cap")
    return Budget(30_000_000_000, attempts=attempts)


def _header(limit: Budget) -> bytes:
    return _line(dict(schema=SCHEMA, task=PROBLEM, fixtures=_PLAN, limit=asdict(limit),
                      request=asdict(REQUEST), execution="disabled"))


def _append(stream, data: bytes) -> None:
    stream.write(data)
    stream.flush()
    os.fsync(stream.fileno())


def simulate(directory: Path, *, attempts: int = len(_PLAN)) -> dict:
    """Create once. A crash leaves the current reservation and evidence in place."""
    limit = _limit(attempts)
    directory.mkdir(mode=0o700, parents=True)
    state = Experiment()
    with closing(Ledger(directory / "budget.db", limit)) as ledger, \
            (directory / "events.jsonl").open("xb") as stream:
        header = _header(limit)
        _append(stream, header)
        digest = sha256(header)
        for _ in _PLAN:
            key = state.next_id
            if not ledger.reserve(key, REQUEST):
                break
            state = state.reserved().decide()
            if state.stage == Stage.BLOCKED:
                try:
                    require_execution()
                except ExecutionDisabled:
                    pass
                else:
                    raise RuntimeError("execution gate unexpectedly returned")
            line = _line(asdict(state.history[-1]))
            _append(stream, line)
            digest.update(line)
            if ledger.settle(key, "completed", observation=digest.hexdigest()) != "open":
                break
            if state.stage == Stage.BLOCKED:
                ledger.finish()
                break
    return replay(directory)


def _check(condition):
    if not condition:
        raise ValueError("inconsistent simulation evidence")


def replay(directory: Path) -> dict:
    """Verify a stopped local run. Only settled observations count as feedback."""
    ledger = recover(directory / "budget.db")
    limit = _limit(ledger["limit"]["attempts"])
    _check(asdict(limit) == ledger["limit"])
    expected = _header(limit)
    state = Experiment()
    timeout = False
    for key, result in ledger["results"].items():
        _check(not timeout and key == state.next_id)
        pending = state.reserved()
        if result["kind"] == "timeout":
            timeout = True
            continue
        _check(result["kind"] == "completed" and result["actual"]["attempts"] == 1)
        state = pending.decide()
        expected += _line(asdict(state.history[-1]))
        _check(result["observation"] == sha256(expected).hexdigest())

    uncommitted = b""
    if ledger["incomplete"] or timeout:
        # A partial or fully written but uncommitted last observation has no credit.
        _check(ledger["incomplete"] in (None, state.next_id))
        last = state.reserved().decide().history[-1]
        uncommitted = _line(asdict(last))
    with (directory / "events.jsonl").open("rb") as stream:
        _check(stream.read(len(expected)) == expected)
        _check(uncommitted.startswith(stream.read(len(uncommitted) + 1)))

    status = ledger["status"]
    if status == "completed":
        _check(state.stage == Stage.BLOCKED and not timeout)
    else:
        if ledger["denied"]:
            _check(state.stage == Stage.READY and ledger["denied"]["id"] == state.next_id
                   and ledger["denied"]["request"] == asdict(REQUEST))
        state = replace(state, stage=Stage(status))
    return dict(schema=SCHEMA, stage=state.stage, attempts=[asdict(a) for a in state.history],
                selection=None, confirmation=None, accounting=ledger)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        path = Path("runs") / f"simulation-{time.time_ns()}"
        result = simulate(path)
    elif len(args) == 2 and args[0] == "replay" and args[1].isascii() and args[1].isdigit():
        path = Path("runs") / ("simulation-" + args[1])
        result = replay(path)
    else:
        raise SystemExit("use no arguments or replay <numeric run ID>")
    print(json.dumps(dict(directory=str(path), **result), indent=2, sort_keys=True))
