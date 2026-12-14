# ADR 0006 · Protect the final decision before search

Proposed 2026-12-14 for offline review. [PR #7](https://github.com/ryancburke/evolve/pull/7) approved the [4A rehearsal](0005-offline-proposal-lifecycle.md) only. Its schema and execution denial remain unchanged.

## Invariants before implementation

1. Model every cost as a Phase 1B Budget. Admit only if the next full action **and** the protected remainder fit in every dimension. Test setup and at least one full attempt before starting. Never increase 1,800 seconds. Stop before a speculative request could exhaust the ledger.
2. Keep projections separate from ledger charges. One owner reserves one action at a time. Never nest holds, dispatch on a projection, refund unknown work or resume an interrupted run.
3. Only versioned synthetic records participate. Validate identity, order, exact types and measurement completeness. Wrong or rejected attempts cannot win. Missing expected evidence invalidates the decision.
4. Rank exact five-pair development medians strictly above parity, earliest attempt on exact ties. Round only public feedback. Keep private data outside the projection.
5. Commit exactly one final selection or abstention bound to the entire ordered history, manifest, rule and budget. A pending write grants no credit. Require independent recomputation and completed accounting before treating any hypothetical finalist as committed. Never substitute or send feedback after lock.
6. No source intake, executable proposals, model, timing trials or confirmation. No synthetic result supports an optimisation claim.

## Decision and alternatives

Use a pure per-dimension [projection](../../evolve/planning.py) and one separate [synthetic simulator](../../evolve/decisions.py). The manifest commits the projection. The existing ledger records only the rehearsal. A nested confirmation reservation would violate its single-active-request invariant. Asking the ledger to deny a speculative search request would terminate the run prematurely. A future controller must recheck the full remaining envelope against an authoritative monotonic deadline before every dispatch and stop on stale or uncertain balances.

Reject floating-point or public rounded ranking, mutable best-so-far files, last-write-wins replay and a feedback blacklist. Each could silently change a tie, substitute a finalist or disclose private data. Use exact fractions, one append-only final record and a fresh allowlisted feedback object. No second database or general ingestion format is needed.

## Consequences

The [projection and evidence](../DECISIONS.md) exercise deterministic control flow. They cannot qualify service limits or authenticate against a malicious operator. A live implementation would need independently measured bounds, real immutable source and input commitments, enforcement beyond accounting and separate security and scientific approvals. Keep the 4A denial and provisional threshold intact.

## Phase 4C review · 2026-12-14

The [historical sensitivity calculation](../FEASIBILITY.md#one-proposal-budget) leaves the original assumptions, projection and protected allocations intact. Even one proposal cannot currently be admitted. Revisit only with a measured and independently enforceable envelope for both completion and failure.
