# ADR 0005 · Rehearse the proposal lifecycle with inert data

Proposed 2026-12-14 for Phase 4A. Extends [ADR 0001](0001-initial-architecture.md) without expanding [diagnostic](0002-fixed-isolation-probes.md), [watchdog](0003-independent-watchdog.md) or [measurement](0004-host-calibration.md) authority.

## Decision before implementation

Start with one sequential controller, a fixed list of reviewed data fixtures, an immutable record of each decision and the existing single-owner ledger. The question this phase can answer is whether we account for every attempt, disclose only bounded feedback and stop at the right boundary. There is no evidence from which to rank candidates yet.

Use the Phase 1A hand cases as opaque mock source bytes. Include malformed, unsupported and repeated input before a recognised fixture. Compute identity over exact bytes. Static admission here means only that a fixture matches the mock format. On recognition stop at an unconditional denial with no payload argument, execution backend or override. Never convert a mock into a live submission. A future study will need a separate schema and security decision.

Record one charged attempt per requested proposal, including rejections. Persist evidence before settling its digest. The ledger controls commitment and recovery. No completion or automatic retry after interruption. Keep evaluation, launch, token and monetary allocations at zero. A completed ledger can describe an experiment blocked by policy.

## Alternatives and scientific costs

- A simulated leaderboard or invented timings could exercise selection but would conflate a control-flow test with evidence for a search. Leave selection, locking and confirmation empty.
- A disabled executor with a configuration switch would create a path from text to execution before review. Reusing the trusted host worker would also invalidate the measurement boundary. Keep both out.
- A Python parser adds risk and policy complexity before real proposals exist. Exact fixture membership suffices here. Syntax or an allowlist could never certify safe execution.
- A generic agent API, event bus, second database and persistent retrieval would obscure attempt ordering, budget attribution and information leakage. A later comparison needs only different proposal policies against the same frozen evaluator, histories, resources and confirmation rule. Measure team coordination and failed calls too.
- The ledger permits one outstanding request. Nesting a confirmation hold around search cannot work. A future study must enforce a protected tail of the budget before every search action and reserve actual work sequentially. If calibrated bounds do not fit, abstain or stop for a new protocol.

## Consequences

Replay can verify the exact fixture plan against trusted local records. It cannot authenticate a rewritten directory, establish candidate correctness, estimate speed or validate isolation. Reconsider after independent review of the [loop and gates](../OPTIMISATION.md), before changing input type, enabling any model or permitting any sandbox payload.
