# Roadmap

Each phase requires review of evidence from the previous phase. No release or publication is authorised by this plan.

| Phase | Deliverable | Exit criteria |
| --- | --- | --- |
| 0 · Conditional approval | Protocol and initial decision | Maintainer approves scope, measurement boundary, limits, threat model and implementation start. Record dissent and amendments. |
| 1A · Trusted fixtures (merged) | Synthetic corpus, oracle, comparators and archive | Hand cases and both baselines agree. Known incorrect outputs fail. Replaying a fixture archive yields the same verdict. Incomplete records fail closed. |
| 1B · Accounting (merged) | Local budget and interruption accounting | Demonstrate atomic reservations, terminal exhaustion and deterministic interruption recovery with trusted fixtures. Enforced execution deadlines require the Phase 2 watchdog. No container or generated code execution. |
| 2A · Isolation foundations (merged) | Fixed diagnostics only | Named offline tests, target-machine evidence, cleanup and forced-exit recovery reviewed independently. No candidate path. |
| 2B · Diagnostic hardening (merged, security gate closed) | [Watchdog and bounded evidence](evidence/phase-2b.json) | Reproduce bounded pressure and interruption checks on reviewed diagnostics. Remaining [security gates](SECURITY.md) block untrusted execution. |
| 3A · Host calibration (merged) | [Trusted pilot](CALIBRATION.md) | Check timing controls, disclose sensitivity and limitations, and independently replay raw evidence. |
| 3B · Replication (merged) | [Frozen study](REPLICATION_PROTOCOL.md) and [results](REPLICATION.md) | Independently assess cross-session variability and near-threshold sensitivity. Require separate review before any new isolation commands. |
| 4A · Offline architecture (merged) | [Single-agent design and simulation](OPTIMISATION.md) | Reproduce charged rejections, interruption and deterministic gate denial. No model or evaluation. |
| 4B · Offline controls (merged) | [Protected budgets and synthetic decisions](DECISIONS.md) | Independent review of budget protection, selection, abstention and leakage tests. No execution approval implied. |
| 4C · Secure evaluator feasibility (merged) | [Historical audit and decision](FEASIBILITY.md) | Replay costs and review the new guard failure paths. No-go for real execution. |
| 4D · VM lifecycle (merged) | [Authority review and synthetic replay](VM_LIFECYCLE.md) | Reject the current manager as an external fence. No live qualification. |
| 4E · One inert proposal (merged) | [Single observation](FIRST_PROPOSAL.md) and [decision memo](EXECUTION_DECISION.md) | Audit the frozen prompt, provenance, source extraction and execution denial. No correctness or performance result. |
| 4F · Managed sandbox decision (merged) | [E2B and Modal assessment](SANDBOX_DECISION.md) | Review decision B and the [unsent enquiry](SANDBOX_DECISION.md#draft-enquiry-to-e2b). Stop this route if the provider cannot show exact retirement after creator loss within budget. |
| 5A · Single-agent replay (merged) | [Offline workflow](../README.md#replay-just-the-proposal) | Reproduce the exact transcript and report from a clean checkout. Verify one reservation, fail-closed interruption and no model, worker or performance verdict. |
| 5B · Managed evaluation simulation (merged) | [One-command rehearsal](../README.md#run-the-offline-demo) | Verify the pinned replay, independent checks, matched synthetic timings, failure handling and no real dispatch. Review [ADR 0009](decisions/0009-managed-evaluation.md) separately from permission to execute. |
| 5C · E2B marker binding (review pending) | [Isolated smoke CLI](E2B_SMOKE.md) | Verify the pinned SDK interface, mock successes and failures, unchanged offline simulations and zero live actions. Code review grants no operational authority. |
| Next · One lifecycle case (blocked) | [Empty E2B smoke](E2B_SMOKE.md#before-authorising) | The Phase 4F retirement requirement stands pending independent review of the proposed change. Approve an exact account, transfer, enforceable spend bound and one benign command before any provisioning. Require lifecycle and usage evidence. No Mac drill. |
| Later · Public correctness and development timing (blocked) | [Proposed first evaluation](FIRST_EVALUATION.md) | Only after independent qualification. Check the retained digest against the oracle first. Require calibration and fresh preregistration before paired development measurements. No confirmation credit. |
| Later · Local MVP (blocked) | One bounded single-agent search | Record a complete run including all failures, either a locked confirmation or documented abstention, zero external spend and verified teardown. Repeat analysis independently. A speedup is optional. |
| Future · Comparative studies | Replicated task suite | Add separately validated numerical, graph and later image tasks with credible domain baselines. Preregister replication counts, matched budgets and independent-sampling control. Test coordination, provider mix and memory separately. Require explicit approval and enforceable accounting before paid calls. |

Before public release select a licence, check dependency and data rights, review artifacts for secrets and unsafe content, reproduce from a clean environment and document negative results. Publish only with separate authorisation.

Stop expansion if repeated measurements cannot distinguish the controls, the isolation boundary is unreliable or provenance cannot explain a verdict. Reconsider using an existing proposal engine before funding custom orchestration.

## Phase 4B review

The [decision rehearsal](DECISIONS.md) accepts fixed offline records only. Review [ADR 0006](decisions/0006-protected-decisions.md), independently reproduce the decisions, verify denial on missing commitments and review the failed pilot budget projection. Preserve earlier study protocols and the Phase 4A simulation.

Further work requires a separate decision on a feasible resource envelope within the existing ceiling. Resolve isolation, watchdog and service calibration gates before any real experiment. No model or worker activation follows from a successful simulation.

## Proposed Phase 4B

Original plan below, retained for comparison with the review above.

Require independent review of 4A and explicit authorisation to start. Keep the 4A schema, example and hard denial intact.

1. Specify the resource envelope for the future 12-request service. Count validation, paired workers, calibration, all inference and teardown. Test a pure budget calculation with synthetic charges against single-reservation ledger semantics. A denial is terminal. Show how search ends early with enough capacity to confirm or reports infeasibility.
2. With reviewed synthetic records only, test eligibility, above-parity selection, earliest ties, abstention and one immutable lock. Reject mismatched digests, missing observations, duplicate decisions and attempts to substitute a runner-up. Use a distinct fixture schema with no performance claims.
3. Test that only bounded development feedback reaches a mock history. Use sentinel data to detect holdout, stderr and diagnostic leakage. Rehearse interrupted writes and replay before and after the simulated lock.
4. Deliver an independent offline review of those invariants and update the remaining [security checklist](SECURITY.md#phase-4-security-checklist). No model, source loading, container change or live confirmation in this proposal. A separate security phase must approve any new benign worker, then qualify the actual boundary before a further decision on hostile code.
