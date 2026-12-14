# ADR 0008 · Require exclusive control of a disposable VM incarnation

Proposed 2026-12-14 for offline review. Extends [ADR 0007](0007-evaluator-qualification.md). No live authority.

## Assessment before implementation

The [source and installation review](../VM_LIFECYCLE.md) found an emergency path below Colima that can attempt host signals without Docker or guest SSH. Lima resolves numeric processes from files. The observed VZ driver and host agent share a PID. There is no demonstrated atomic binding from creation to stop, independent proof of power-off or control of every restart and resume. Losing both host processes can also lose the opportunity to write a quarantine marker.

## Decision

**Do not retain Colima/Lima for candidate execution.** Keep the [guest guard](0003-independent-watchdog.md) for its reviewed scope. Do not wrap forced manager stop, signal by PID, target an Apple service or rely on another watcher using the same privileges. No platform change or live test is authorised.

For any replacement require one lifecycle owner outside both Evolve processes with exclusive creation, stop, start and resume control. It must bind one disposable object to a durable, non-renewable expiry, block stale starts and prevent even transient execution after an unauthorised wake. Require containment on owner failure too. A retained VM object is worth investigating only if those properties can be established. Otherwise evaluate an independently controlled execution host or stop the pilot.

## Alternatives and next decision

The [comparison](../VM_LIFECYCLE.md#isolation-alternatives) favours investigating exclusive ownership of a disposable VZ object first. It eliminates the handoff through mutable process identifiers. Require source evidence for bounded termination on owner failure and denial of guest execution before wake authorisation. If either is missing, assess a separately managed ephemeral service with enforced expiry and independent retirement evidence. No backend has passed these gates.

Even the pre-fence pilot exceeds its ceiling. Consider a separately preregistered [development-only feasibility study](../FEASIBILITY.md#smallest-proposed-change) only after qualification. Keep the existing confirmation protocol, accounting and limits unchanged.

## Offline invariants

1. A unique owner, host boot, incarnation, manifest and outstanding reservation bind every observation to the same recorded lease. Reject substitution, stale evidence, clock ambiguity and invalid ordering. Never reacquire a target by name.
2. Record the hold, expiry and restart interlock before creation. Model at most one worker. On loss of supervision require the independent stop path. Loss of that authority itself means unresolved quarantine.
3. Distinguish a stop request, observed power-off, irreversible retirement and accounting settlement. No automatic retry, resume, replacement or refund. Even verified containment after a fault leaves the hold intact for operator investigation.
4. Only an unambiguous normal transcript with exact cleanup, retirement and a committed settlement can describe a completed trial. No transcript ever authorises dispatch.

## Consequences

Use a pure offline trace checker to challenge the decision rules. It cannot implement a timer, authenticate an observer, survive power loss or enforce quarantine. Keep the existing ledger and runtime untouched. The [live plan](../VM_QUALIFICATION_PLAN.md) stays blocked pending independent review of a concrete owner, timing guarantees and separate explicit authorisation. Short utility timings cannot establish a lifecycle bound or justify reducing the protected budget.
