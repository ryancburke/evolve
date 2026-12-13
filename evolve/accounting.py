"""Single-owner accounting for trusted, sequential experiments."""

import json
import sqlite3
import time
from copy import deepcopy
from dataclasses import asdict, dataclass, fields
from hashlib import sha256
from pathlib import Path

VERSION = "execution-budget/v1"
OUTCOMES = ("completed", "failed", "cancelled", "timeout")


@dataclass(frozen=True)
class Budget:
    wall_ns: int
    attempts: int = 0
    evaluations: int = 0
    launches: int = 0
    tokens: int = 0
    usd_micros: int = 0

    def __post_init__(self):
        if any(type(n) is not int or n < 0 for n in asdict(self).values()):
            raise ValueError("budgets require nonnegative integers")


COUNTERS = tuple(f.name for f in fields(Budget) if f.name != "wall_ns")


def _encode(event):
    return json.dumps(event, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _require(condition):
    if not condition:
        raise ValueError("invalid accounting event or transition")


class _State:
    """The same transitions validate live writes and replay."""

    def __init__(self):
        self.limit = None
        self.elapsed = 0
        self.used = dict.fromkeys(COUNTERS, 0)
        self.active = None
        self.results = {}
        self.status = "open"
        self.blocked = []
        self.denied = None

    def apply(self, event):
        kind = event["kind"]
        if self.limit is None:
            _require(kind == VERSION and set(event) == {"kind", "limit"})
            self.limit = Budget(**event["limit"])
            return

        _require(self.status == "open")
        now = event["elapsed"]
        _require(type(now) is int and now >= self.elapsed)
        self.elapsed = now
        if kind == "close":
            _require(self.active is None and set(event) == {"kind", "elapsed"})
            self.status = "completed" if now <= self.limit.wall_ns else "exhausted"
            if self.status == "exhausted":
                self.blocked = ["wall_ns"]
            return

        key = event["id"]
        _require(type(key) is str and key.strip() and key not in self.results)
        if kind == "reserve":
            _require(self.active is None and set(event) == {"kind", "id", "elapsed", "request"})
            request = Budget(**event["request"])
            _require(request.wall_ns > 0)
            if now + request.wall_ns > self.limit.wall_ns:
                self.blocked.append("wall_ns")
            for name in COUNTERS:
                if self.used[name] + getattr(request, name) > getattr(self.limit, name):
                    self.blocked.append(name)
            if self.blocked:
                self.denied = event
                self.status = "exhausted"
                return
            self.active = (key, now, request)
            return

        _require(kind in OUTCOMES and self.active is not None)
        _require(set(event) == {"kind", "id", "elapsed", "actual", "observation"})
        active_id, start, request = self.active
        _require(key == active_id)
        actual = Budget(**event["actual"])
        _require(actual.wall_ns == now - start)
        ref = event["observation"]
        _require(ref is None or (type(ref) is str and ref.strip() and kind == "completed"))
        for name in COUNTERS:
            self.used[name] += getattr(actual, name)
            if getattr(actual, name) > getattr(request, name):
                self.blocked.append(name)
        if actual.wall_ns > request.wall_ns:
            self.blocked.append("wall_ns")
        if self.blocked:
            self.status = "overrun"
            _require(kind != "completed")
        released = {name: max(0, getattr(request, name) - getattr(actual, name))
                    for name in asdict(request)}
        self.results[key] = {**event, "released": released}
        self.active = None

    def report(self):
        held = self.active[2] if self.active else Budget(0)
        remaining = {"wall_ns": max(0, self.limit.wall_ns - self.elapsed - held.wall_ns)}
        for name in COUNTERS:
            left = getattr(self.limit, name) - self.used[name] - getattr(held, name)
            remaining[name] = max(0, left)
        return {
            "status": "interrupted" if self.status == "open" else self.status,
            "limit": asdict(self.limit),
            "spent": asdict(Budget(self.elapsed, **self.used)),
            "held": asdict(held),
            "remaining": remaining,
            "incomplete": self.active[0] if self.active else None,
            "blocked": self.blocked,
            "denied": self.denied,
            "results": self.results,
        }


def _digest(previous, payload):
    return sha256(previous + payload.encode("ascii")).digest()


class Ledger:
    """Create one new run. Only this instance may append, never resume a run."""

    def __init__(self, path: Path, limit: Budget):
        if type(limit) is not Budget:
            raise TypeError("expected Budget")
        path.touch(exist_ok=False)
        self._db = sqlite3.connect(path)
        self._state = _State()
        self._last = b""
        self._start = time.monotonic_ns()
        try:
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute("CREATE TABLE events(seq INTEGER PRIMARY KEY, payload TEXT, digest BLOB)")
            self._db.execute("CREATE TABLE head(id INTEGER PRIMARY KEY, digest BLOB)")
            self._append({"kind": VERSION, "limit": asdict(limit)})
        except BaseException:
            self._db.close()
            raise

    def _append(self, event):
        payload = _encode(event)
        digest = _digest(self._last, payload)
        proposed = deepcopy(self._state)
        proposed.apply(event)
        try:
            with self._db:
                self._db.execute("INSERT INTO events(payload,digest) VALUES (?,?)",
                                 (payload, digest))
                self._db.execute("INSERT OR REPLACE INTO head VALUES (1, ?)", (digest,))
            self._last = digest
            self._state = proposed
        except BaseException:
            self._db.close()
            raise

    def _elapsed(self):
        return time.monotonic_ns() - self._start

    def reserve(self, key: str, request: Budget) -> bool:
        """Only True authorises work. False means denied or timed out before dispatch."""
        if type(request) is not Budget:
            raise TypeError("expected Budget")
        start = self._elapsed()
        self._append({"kind": "reserve", "id": key, "elapsed": start,
                      "request": asdict(request)})
        if self._state.status != "open":
            return False
        # The durable write itself can consume the reservation before dispatch.
        if self._elapsed() >= start + request.wall_ns:
            self.settle(key, "timeout", **dict.fromkeys(COUNTERS, 0))
            return False
        return True

    def settle(self, key: str, outcome: str, *, observation=None, **usage) -> str:
        """Charge actual counters even on failure. Elapsed time is measured here."""
        if self._state.active is None or outcome not in OUTCOMES:
            raise ValueError("missing reservation or invalid outcome")
        _, start, request = self._state.active
        now = self._elapsed()
        # Missing usage is unknown, never an implicit refund.
        charges = {name: getattr(request, name) for name in COUNTERS}
        charges.update(usage)
        actual = Budget(now - start, **charges)
        if actual.wall_ns > request.wall_ns:
            outcome = "timeout"
        elif any(getattr(actual, n) > getattr(request, n) for n in COUNTERS):
            outcome = "failed"
        self._append({"kind": outcome, "elapsed": now, "id": key,
                      "actual": asdict(actual),
                      "observation": observation if outcome == "completed" else None})
        return self._state.status

    def finish(self):
        self._append({"kind": "close", "elapsed": self._elapsed()})

    def close(self):
        """Release the handle without inventing a terminal event."""
        self._db.close()


def recover(path: Path) -> dict:
    """Inspect a stopped run. Never dispatch, release or append during replay."""
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True)
    state = _State()
    previous = b""
    try:
        db.execute("BEGIN")
        for index, (seq, payload, digest) in enumerate(
                db.execute("SELECT seq,payload,digest FROM events ORDER BY seq"), 1):
            _require(index == seq and digest == _digest(previous, payload))
            event = json.loads(payload)
            _require(_encode(event) == payload)
            state.apply(event)
            previous = digest
        _require(state.limit is not None)
        _require(db.execute("SELECT id,digest FROM head").fetchall() == [(1, previous)])
        return state.report()
    except (TypeError, KeyError, AttributeError) as exc:
        raise ValueError("malformed accounting event") from exc
    finally:
        db.close()
