"""Offline review of one synthetic VM history. No VM, clock or dispatch interface."""

import re
from dataclasses import dataclass
from enum import Enum, auto


@dataclass(frozen=True)
class Lease:
    # Opaque synthetic commitments. Names, paths and numeric process IDs are not targets.
    owner: str
    boot: str
    incarnation: str
    manifest: str
    reservation: str
    recorded_ns: int
    expires_ns: int
    close_ns: int


@dataclass(frozen=True)
class Event:
    lease: Lease
    at_ns: int
    kind: str


class Finding(Enum):
    QUARANTINE = auto()
    STOP_REQUIRED = auto()
    STOP_REQUESTED = auto()
    STOPPED = auto()
    RETIRED_HELD = auto()
    SETTLED = auto()


_LOSSES = frozenset({
    "supervisor_lost", "guard_lost", "both_lost", "ssh_lost", "daemon_lost",
    "guard_and_ssh_lost", "suspended", "host_sleep", "expired",
})


def _time(value):
    return type(value) is int and 0 <= value < 2**63


def _valid(lease):
    if type(lease) is not Lease:
        return False
    ids = (lease.owner, lease.boot, lease.incarnation, lease.manifest, lease.reservation)
    return (all(type(v) is str and re.fullmatch("[0-9a-f]{64}", v) for v in ids)
            and len(set(ids)) == len(ids)
            and all(_time(t) for t in (lease.recorded_ns, lease.expires_ns, lease.close_ns))
            and lease.recorded_ns < lease.expires_ns < lease.close_ns)


def replay(expected: Lease, events: tuple[Event, ...]) -> Finding:
    """Classify a finite trace against an independent commitment, never perform an action.

    All incomplete and fault histories retain the hold. A recorded failure or
    ambiguity cannot be cleared by appending an eventual success.
    """
    if not _valid(expected) or type(events) is not tuple or not 1 <= len(events) <= 7:
        return Finding.QUARANTINE
    last = expected.recorded_ns
    state = "reserved"
    lost = False
    for event in events:
        if (type(event) is not Event or not _valid(event.lease) or event.lease != expected
                or not _time(event.at_ns) or not last < event.at_ns < expected.close_ns
                or type(event.kind) is not str):
            return Finding.QUARANTINE
        last, kind = event.at_ns, event.kind
        if kind in _LOSSES:
            if state not in ("armed", "started", "cleaned"):
                return Finding.QUARANTINE
            if kind == "expired" and last < expected.expires_ns:
                return Finding.QUARANTINE
            state, lost = "lost", True
        elif kind in ("armed", "started", "cleaned"):
            previous = {"armed": "reserved", "started": "armed", "cleaned": "started"}
            if previous[kind] != state or last >= expected.expires_ns:
                return Finding.QUARANTINE
            state = kind
        elif kind == "stop_requested" and state in ("cleaned", "lost"):
            if not lost and last >= expected.expires_ns:
                return Finding.QUARANTINE
            state = kind
        elif kind == "stopped" and state == "stop_requested":
            state = kind
        elif kind == "retired" and state == "stopped":
            state = kind
        elif kind == "settled" and state == "retired" and not lost:
            state = kind
        else:
            # Includes identity loss, management failure, uncertain stop, wake,
            # rollback, retries and every unknown event. Never infer power-off.
            return Finding.QUARANTINE

    return {
        "stop_requested": Finding.STOP_REQUESTED,
        "stopped": Finding.STOPPED,
        "retired": Finding.RETIRED_HELD,
        "settled": Finding.SETTLED,
    }.get(state, Finding.STOP_REQUIRED)
