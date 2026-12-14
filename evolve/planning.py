"""Pure projections in Phase 1B units. No reservations, clocks or dispatch."""

from dataclasses import dataclass, fields

from .accounting import Budget

SECOND = 10**9
PILOT = Budget(1800 * SECOND, attempts=5, evaluations=300, launches=300, tokens=51200)
DIMENSIONS = tuple(f.name for f in fields(Budget))


def total(*costs: Budget) -> Budget:
    return Budget(**{k: sum(getattr(c, k) for c in costs) for k in DIMENSIONS})


def shortfall(available: Budget, *costs: Budget) -> tuple[str, ...]:
    required = total(*costs)
    return tuple(k for k in DIMENSIONS if getattr(available, k) < getattr(required, k))


def _subtract(available: Budget, cost: Budget) -> Budget:
    return Budget(**{k: getattr(available, k) - getattr(cost, k) for k in DIMENSIONS})


@dataclass(frozen=True)
class Projection:
    limit: Budget
    preparation: Budget
    attempt: Budget
    protected: Budget
    admitted: int
    remaining: Budget  # Before spending the protected portion.
    status: str
    blocked: tuple[str, ...]


def project(limit: Budget = PILOT, *, synthetic: bool = False) -> Projection:
    """Full charges even for failed attempts. Synthetic uses a one-second fixture."""
    if type(limit) is not Budget or type(synthetic) is not bool or shortfall(PILOT, limit):
        raise ValueError("outside pilot caps")

    # Illustrative allowances per launch, never measurements or enforced maxima.
    worker = 1 if synthetic else 10
    seconds = worker + 2 + 2 + 3  # startup, watchdog, teardown

    def workers(n):
        return Budget(n * seconds * SECOND, launches=n, evaluations=n)

    # Provision, validate baselines, select, transport, parity, slow and negatives.
    prep = total(Budget(30 * SECOND), workers(2 + 2 * (5 + 5 + 10 + 5) + 3))
    inference = Budget(120 * SECOND, attempts=1, tokens=8192 + 2048)
    attempt = total(inference, Budget(5 * SECOND), workers(2 + 2 * 5))
    # Two validations, 30 pairs, final cleanup, reporting and evidence settlement.
    protected = total(workers(2 + 2 * 30), Budget((30 + 30) * SECOND))
    blocked = shortfall(limit, prep, attempt, protected)
    if blocked:
        return Projection(limit, prep, attempt, protected, 0, limit, "infeasible", blocked)

    remaining = _subtract(limit, prep)
    count = 0
    while not (blocked := shortfall(remaining, attempt, protected)):
        remaining = _subtract(remaining, attempt)
        count += 1
    return Projection(limit, prep, attempt, protected, count, remaining, "stopped", blocked)
