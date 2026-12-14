"""Fixed synthetic decisions only. No proposal intake, evaluation or confirmation."""

import json
import os
from contextlib import closing
from dataclasses import asdict, dataclass
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from statistics import median

from .accounting import Budget, Ledger, recover
from .histogram import PROBLEM
from .planning import SECOND, project

PROTOCOL = "synthetic-decisions/v1"
RULE = "exact-development-median/v1"
BASELINE = "synthetic-counter/v1"
MAX_BYTES = 8192
# Ratios in invented units over 10,000, in pair order. No timing data.
_CASES = {
    "select": ((11043, 11039, 11041, 11040, 11042),
               (11040, 11042, 11044, 11041, 11043),
               (11044, 11041, 11042, 11040, 11043)),
    "abstain": ("rejected", "incorrect", (9999, 10001, 10000, 9998, 10002)),
    "mixed": ("incomplete", (9998, 9999, 9997, 10000, 10001), (10100,) * 5),
}
FAILURES = ("rejected", "incorrect", "incomplete")
# Only the local accounting overhead and mock attempts are actually charged.
LOCAL = Budget(30 * SECOND, attempts=3)
ATTEMPT = Budget(5 * SECOND, attempts=1)
LOCK = Budget(5 * SECOND)


def _require(ok):
    if not ok:
        raise ValueError("invalid or incomplete synthetic decision")


def _line(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode("ascii")


def _hash(value):
    return sha256(_line(value)).hexdigest()


def _identity(case, attempt):
    # Domain-separated stand-in. No corresponding program or Phase 4A payload.
    return _hash([PROTOCOL, "synthetic-source", case, attempt])


@dataclass(frozen=True)
class Observation:
    attempt: int
    source_sha256: str
    correct: bool
    reason: str | None
    pairs: tuple[tuple[int, int], ...]
    development_sha256: str | None
    statistic: str | None


def _reference(source, pairs):
    return _hash([PROTOCOL, "development", PROBLEM, BASELINE, source, pairs])


def _median(pairs):
    return median(Fraction(a, b) for a, b in pairs)


def _fixture(case, attempt):
    value = _CASES[case][attempt - 1]
    source = _identity(case, attempt)
    if type(value) is str:
        return Observation(attempt, source, False, value, (), None, None)
    pairs = tuple((n, 10000) for n in value)
    return Observation(attempt, source, True, None, pairs, _reference(source, pairs),
                       str(_median(pairs)))


def _validate(case, row):
    _require(type(case) is str and case in _CASES and type(row) is Observation)
    _require(type(row.attempt) is int and 1 <= row.attempt <= LOCAL.attempts)
    _require(type(row.source_sha256) is str and row.source_sha256 == _identity(case, row.attempt))
    _require(type(row.correct) is bool and type(row.pairs) is tuple)
    if not row.correct:
        _require(type(row.reason) is str and row.reason in FAILURES and not row.pairs
                 and row.development_sha256 is None and row.statistic is None)
        return None
    _require(row.reason is None and len(row.pairs) == 5)
    for pair in row.pairs:
        _require(type(pair) is tuple and len(pair) == 2
                 and all(type(n) is int and 0 < n <= 10**6 for n in pair))
    score = _median(row.pairs)
    _require(type(row.development_sha256) is str
             and row.development_sha256 == _reference(row.source_sha256, row.pairs)
             and type(row.statistic) is str and row.statistic == str(score))
    return score


def feedback(case: str, row: Observation) -> dict:
    """Only public development fields. No private context or diagnostic strings."""
    score = _validate(case, row)
    _require(row == _fixture(case, row.attempt))
    public = dict(attempt=row.attempt, outcome=row.reason or "development_valid")
    if score is not None:
        public["speedup_hundredths"] = min(999, round(score * 100))
    return public


def select(case: str, rows: tuple[Observation, ...]) -> Observation | None:
    _require(type(rows) is tuple and len(rows) == LOCAL.attempts)
    best, winner = Fraction(1), None
    for number, row in enumerate(rows, 1):
        score = _validate(case, row)
        _require(row.attempt == number and row == _fixture(case, number))
        if score is not None and score > best:
            best, winner = score, row
    return winner


def _manifest(case):
    _require(type(case) is str and case in _CASES)
    plan = project(synthetic=True)
    _require(plan.admitted == LOCAL.attempts == len(_CASES[case]))
    return dict(schema=PROTOCOL, task=PROBLEM, baseline=BASELINE, rule=RULE, scenario=case,
                units="synthetic ratios only", projected_worker_seconds=1,
                fixture_sha256=_hash(_CASES[case]), projection=asdict(plan),
                accounting=asdict(LOCAL), request=asdict(ATTEMPT), lock_request=asdict(LOCK))


def _records(case):
    """Same fixed plan for writing and byte-exact verification."""
    manifest = _manifest(case)
    yield "manifest", manifest
    rows = ()
    history = sha256(_line(manifest))
    for number in range(1, LOCAL.attempts + 1):
        row = _fixture(case, number)
        event = dict(synthetic_development=asdict(row), feedback=feedback(case, row))
        history.update(_line(event))
        rows += (row,)
        yield f"attempt-{number}", event
    winner = select(case, rows)
    yield "lock", dict(protocol=PROTOCOL, task=PROBLEM, baseline=BASELINE, rule=RULE,
                       manifest_sha256=_hash(manifest), history_sha256=history.hexdigest(),
                       budget_sha256=_hash(manifest["projection"]),
                       decision="selected" if winner else "abstained",
                       attempt=winner.attempt if winner else None,
                       source_sha256=winner.source_sha256 if winner else None,
                       development_sha256=winner.development_sha256 if winner else None,
                       statistic=winner.statistic if winner else None)


def _append(stream, event):
    data = _line(event)
    _require(stream.tell() + len(data) <= MAX_BYTES)
    stream.write(data)
    stream.flush()
    os.fsync(stream.fileno())
    return sha256(data).hexdigest()


def simulate(directory: Path, case: str) -> dict:
    """A fresh owner only. Never resume after partial writes, denial or overrun."""
    records = _records(case)
    _, manifest = next(records)
    directory.mkdir(mode=0o700, parents=True)
    with closing(Ledger(directory / "budget.db", LOCAL)) as ledger, \
            (directory / "decisions.jsonl").open("xb") as stream:
        _append(stream, manifest)
        for key in ("attempt-1", "attempt-2", "attempt-3", "lock"):
            if not ledger.reserve(key, LOCK if key == "lock" else ATTEMPT):
                raise RuntimeError("local reservation denied or expired")
            expected, record = next(records)
            _require(expected == key)
            reference = _append(stream, record)
            if ledger.settle(key, "completed", observation=reference) != "open":
                raise RuntimeError("local accounting overrun")
        ledger.finish()
    return replay(directory, case)


def verify(path: Path, case: str) -> dict:
    """Portable evidence only. Exact schema and values, no accounting authority."""
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    records = dict(_records(case))
    _require(len(data) <= MAX_BYTES and data == b"".join(map(_line, records.values())))
    return records


def replay(directory: Path, case: str) -> dict:
    """Stopped trusted directory only. Reject any uncommitted decision."""
    records = verify(directory / "decisions.jsonl", case)
    ledger = recover(directory / "budget.db")
    _require(ledger["status"] == "completed" and ledger["limit"] == asdict(LOCAL))
    _require(list(ledger["results"]) == list(records)[1:])
    for key, result in ledger["results"].items():
        _require(result["kind"] == "completed" and result["observation"] == _hash(records[key]))
        request = LOCK if key == "lock" else ATTEMPT
        _require(all(result["actual"][k] + result["released"][k] == n
                     for k, n in asdict(request).items()))
        _require(result["actual"]["attempts"] == request.attempts)
    return records["lock"]


def hypothetical_finalist(directory: Path, case: str) -> str:
    """Read the unique committed identity. There is no confirmation operation."""
    lock = replay(directory, case)
    _require(lock["decision"] == "selected")
    return lock["source_sha256"]
