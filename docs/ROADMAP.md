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
| 3B · Replication (review pending) | [Frozen study](REPLICATION_PROTOCOL.md) and [results](REPLICATION.md) | Independently assess cross-session variability and near-threshold sensitivity. Require separate review before any new isolation commands. |
| 4 · Local MVP (blocked) | One bounded single-agent search | Record a complete run including all failures, either a locked confirmation or documented abstention, zero external spend and verified teardown. Repeat analysis independently. A speedup is optional. |
| 5 · Comparative studies | Replicated task suite | Add separately validated numerical, graph and later image tasks with credible domain baselines. Preregister replication counts, matched budgets and independent-sampling control. Test coordination, provider mix and memory separately. Require explicit approval and enforceable accounting before paid calls. |

Before public release select a licence, check dependency and data rights, review artifacts for secrets and unsafe content, reproduce from a clean environment and document negative results. Publish only with separate authorisation.

Stop expansion if repeated measurements cannot distinguish the controls, the isolation boundary is unreliable or provenance cannot explain a verdict. Reconsider using an existing proposal engine before funding custom orchestration.
