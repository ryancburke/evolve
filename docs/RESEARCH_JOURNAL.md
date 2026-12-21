# Research journal

Append dated entries. Preserve failed attempts and supersede errors with linked corrections. Keep raw artifacts in the run archive and reference them by ID and digest.

## 2026-12-13 · J001 · Initial design review

**Observation** — The local main branch had no commits or project files at inspection. The [related-work scan](DISCOVERY.md) identified prior model-driven optimisation and evolutionary search systems. No independent replication was performed.

**Proposal** — [ADR 0001](decisions/0001-initial-architecture.md) limits the first experiment to an exact byte histogram with one proposer. A simple oracle reduces ambiguity. Python library baselines may leave little room for gains.

**Unknowns** — Container policy enforcement, timing noise, affordable local inference and the adequacy of the comparator remain untested. No application, experiment, measured improvement or failure result exists yet.

**Next decision** — Review the protocol and security boundary before implementation. First evidence sought is agreement among trusted fixtures followed by isolation and timing controls.

## Entry template

- Date, entry ID, author, status and related decision
- Question, prior expectation, protocol version and planned budget
- Environment, run IDs, archive digests and deviations
- Observed results, uncertainty, costs, failures and exclusions
- Interpretation, competing explanations and limitations
- Decision, follow-up and links to corrections

## 2026-12-13 · J002 · Phase 1A trusted foundations

**Decision** — Conditional review of [ADR 0001](decisions/0001-initial-architecture.md) permits trusted fixtures only. Adopt warm service latency for future trials, separate validation from warm-up and reserve two additional confirmation launches. Guest CPU accounting and isolation require independent evidence.

**Observation** — Python 3.12.12, standard library, public development/v1 seed 7. Both comparators matched the oracle on 32 cases each. Six malformed or incorrect fixture outputs received the expected diagnoses. Repeated temporary fixture-run/v1 archives produced SHA-256 `1f55e42b042aa7e7022bbf3d767f98216d34b189c9e841692621e8b5d81632ec`. The named test modules reproduce this record locally. A deliberately broken comparator yielded 32 recorded failures in its separate regression test.

**Limits** — The digest checks reproducibility, not independent correctness. Literal answers still warrant independent review. This run measures no speedup, isolation or search quality. Budget recovery remains outside Phase 1A. Stop for review.

## 2026-12-13 · J003 · Phase 1B accounting and recovery

**Decision** — [ADR 0001](decisions/0001-initial-architecture.md) adds an execution-budget/v1 SQLite ledger. Keep one reservation active, retain uncertain charges and never resume an interrupted run. The independent Phase 1A review also prompted clarification of frozen negative replay in the [design](DESIGN.md).

**Evidence** — The three named standard-library suites passed all 30 tests (14 existing and 16 accounting). In the temporary crash fixture, the trusted process exited with status 23 after reserving 8 tokens following a completed 2-token settlement. Two recovery passes agreed on the committed observation, 8 held and zero remaining. The ledger bytes stayed unchanged. Injected head-write failures rolled back both reservation and settlement transactions in separate tests. The original fixture digest test still passed.

**Limits** — Simulated units only, no spend or container launches. Reservation persistence can consume its own deadline, so the owner checks again before authorising dispatch. These tests cover process exit and transaction aborts. Physical storage failure, clock behaviour during suspension, external cost reconciliation and active deadline enforcement remain unverified. Phase 2 requires separate approval.

## 2026-12-13 · J004 · Fixed Colima diagnostics

**Decision** — [ADR 0002](decisions/0002-fixed-isolation-probes.md) separates the trusted host supervisor from finite guest utilities. The original source-loader design exceeds Phase 2A. A budget entry cannot kill a worker, and requested Docker settings cannot establish the guest mount boundary.

**Environment** — Darwin ARM64, Python 3.12.12, Colima 0.10.3, Docker server 29.5.2. Dedicated evolve-2a guest created from the local cache. Offline image ID `sha256:6f432b37d1fc8ccff0417591eace74971941c65c5e01b93f46651906933e84fe`, single layer `sha256:b1e372438e833058e41e4d6416b411b725440348543505fbbf10ed030eb62740`. No registry pull or candidate payload.

**Negative results** — Three early runs failed the status probe during runtime startup. Bounded diagnostics exposed missing filesystem and descriptor operations. Added fstatfs, openat2, execve, getdents64 and close_range to the proposed filter. The first forced interrupt also left transient overlay and namespace mounts that blocked immediate recovery. Retained the strict idle check and introduced bounded reinspection before reconciliation.

**Results** — All 40 offline tests passed. Final standalone run 1797166368011351000 passed ten fixed probes. Forced exit in 1797166381076717000 left nine settled diagnostics and one held deadline launch. Run 1797166382999784000 removed the stale fixture and passed ten probes. [Target observations](SECURITY.md#target-observations--2026-12-13) summarise the controls. Private evidence and ledgers remain under runs/ outside version control. The dedicated VM and runtime data were removed after verification.

**Limits** — The live drill demonstrates recovery on restart, not independent watchdog enforcement. Cancellation was simulated offline. Cgroup readings do not establish saturation behaviour. Further verification and human review remain mandatory. No Phase 2B work or candidate execution.

## 2026-12-13 · J005 · Independent termination and bounded pressure

**Scope** — [PR #3](https://github.com/ryancburke/evolve/pull/3) approved only the existing worker diagnostics. The ten definitions matched commit 47c879c exactly. [ADR 0003](decisions/0003-independent-watchdog.md) moves preparation and cleanup to an independent host session with a separate guest SSH path. Reused the pinned guest layer on two fresh VMs with no registry pull. The Phase 1A evaluator and Phase 1B ledger were unchanged.

**Negative results** — In run 1797178426326101000 the CPU cap delayed startup. The first population check following cgroup.kill still saw a task. The session stopped with the reservation held and the profile fenced. Read-only inspection later showed no guest tasks, 13 throttled periods and a container still in Created state. Disposed of that VM. The guard now rechecks boundedly and verifies both Docker removal and the final cgroup state. A subsequent PID run stopped because the parent counter was zero despite a rejected fork. The guest journal recorded the full child cgroup ID. Require that exact denial and a failed start. Retain the zero counter in the report.

**Final evidence** — [Structured summary](evidence/phase-2b.json) for 1797178802896819000 and four fresh fault drills. All ten original diagnostics and three pressure checks met their stated expectations. At the tighter parent settings, CPU throttled in six of seven periods before the two-second client deadline, memory recorded one local OOM kill and the PID controller rejected a fork. These were startup effects. Neither model costs nor external workloads were involved.

**Interruption findings** — All four sleep containers exited 137 and were removed. The guard acted independently on supervisor SIGKILL and stall, cancellation and a temporary daemon pause. Three interrupted ledgers retained one launch each. Cancellation settled explicitly. The guest remained networked and the user namespace was shared. Confirmed no remaining containers and removed the second VM and runtime data. The five offline modules passed 55 tests.

**Limits and decision** — Permanent daemon loss was simulated. No combined watchdog and host failure, signed disk provenance, disk saturation, hostile code or full-limit pressure trial. A new reviewed fixture would be required to test bulk writes. Keep the [remaining gates](SECURITY.md#remaining-gates) closed. No Phase 3 work.

## 2026-12-13 · J006 · Host pipe calibration

**Decision and discrepancies** — Reviews of PRs #1–4 cover trusted methods, accounting and fixed diagnostics. No approved guest histogram command exists. Fixture replay contains counts without timing, and ledger wall time includes setup and validation. [ADR 0004](decisions/0004-host-calibration.md) separates trusted host calibration from any isolated service claim. The study protocol was frozen at 7b8967b and implementation at 8bb66f7 before collection.

**Study** — [Raw public timing archive](evidence/phase-3a.jsonl) for run 1797180739658192000, master seed 31001. One host session on AC power. Five baseline pairs selected Counter, five fixed-reply transport pairs estimated overhead, ten identical pairs tested noise and five redundant-computation pairs tested separation. All controls passed with no dropped observations. Ledger usage was 16.629 seconds, 51 evaluations and zero external spend. All observation digests and recorded source hashes matched. [Analysis replay](CALIBRATION.md) reproduced the reference JSON exactly.

**Results and limitations** — Aggregate A/A ratio 1.006× (95% interval 0.982–1.019), double-work duration 2.021× and midpoint drift −0.49%. Transport was 13.0% at 4 KiB despite just 1.14% overall. The largest size dominated. A repeat pass did not improve median timing. The 1.10× screen passed, though single small pairs differed by up to 7.1% with identical code. No calibrated isolated-service sensitivity, direct near-threshold intervention, thermal time series, independent searches or cross-session power estimate.

**Verification history** — Two post-collection interruption tests initially mocked the shared subprocess module too broadly and broke platform detection. Scoped those mocks to the collector. No study rerun, oracle changes or threshold adjustments. All 72 offline tests subsequently passed. Further replication and new worker commands require separate review. Stop before Phase 3B.

## 2026-12-14 · J007 · Replication at the confirmation boundary

**Decision.** Following the [Phase 3A review](https://github.com/ryancburke/evolve/pull/5), froze the [protocol](REPLICATION_PROTOCOL.md) at 9463254, then the collector at 0e7f716. Reused the reviewed Counter and double-Counter code without changing the worker. A separate 12-pair development median of 1.107885× qualified one redundant computation per ten scored requests per size. Committed the [freeze](evidence/phase-3b/freeze.json) at 61313c7 before confirmation. The new batch composition is subject to independent review.

**Observations.** All five separately started sessions completed. Ten 30-pair trials passed their correctness and stability gates. No null confirmations (0/5, Wilson 95% interval 0–43.4%). Three control confirmations (3/5, 23.1–88.2%). Both misses excluded parity but missed the median cutoff. The size screens gave 0/5 at 4 KiB, 1/5 at 64 KiB and 3/5 at 1 MiB. All six raw archives matched local ledger observations and totals. Used 280.692 ledger seconds, 2,328 evaluations and zero external spend. See [replay and breakdown](REPLICATION.md).

**Limitations.** The largest inputs dominated. In s5 the order medians straddled 1.10×. The independent block shuffles all placed the null first. Nearby starts on one Mac leave session dependence unresolved. The positive workload has no known constant latency ratio. Five sessions cannot bound rare errors or establish high power. Retain the unchanged rule as insufficiently validated. Any larger experiment needs a new preregistration. No Phase 4 or security gate change.

## 2026-12-14 · J008 · Offline proposal lifecycle

**Decision.** Reviewed PRs #1–6 at the Phase 3B merge 54c17c6. [ADR 0005](decisions/0005-offline-proposal-lifecycle.md) keeps the controller separate from every execution path. Used the existing public hand-case bytes to avoid introducing any executable proposal. No new dependencies, models, holdouts or containers.

**Rehearsal.** Local run 1797241371940281000 used mock-search/v1 with four attempts, a 30-second ceiling and five seconds reserved per attempt. Empty input, an unknown fixture and its duplicate were rejected. The recognised fixture reached execution_blocked. Four attempts settled in 4,799,875 ledger nanoseconds with no outstanding reservations, evaluations, launches, tokens or monetary charges. Replaying the same directory reproduced the report. The [fixed transcript](evidence/phase-4a.jsonl) has SHA-256 `42f6a11763c1fcd0f316780d38cb453145fd49e2c715df2a06336ed93763b8cc`. All 106 named offline tests passed, including 17 simulation tests. Fault injection retained a pending attempt after interruption between the evidence write and settlement.

**Findings.** No scoring, selection or confirmation took place. Phase 1B allows only one active reservation. A future controller must protect confirmation capacity before every search action. At the proposed maxima, inference, development and confirmation alone could take 1,820 seconds against 1,800 available. Fewer proposals may fit. The [Phase 4B proposal](ROADMAP.md#proposed-phase-4b) covers offline checks only. The [security gate](SECURITY.md#phase-4-security-checklist) stays closed and 1.10× remains provisional.

## 2026-12-14 · J009 · Protected capacity and synthetic decisions

**Decision.** Reviewed [PR #7](https://github.com/ryancburke/evolve/pull/7) and the existing ledger at 64efddf. Wrote the [invariants](decisions/0006-protected-decisions.md) before implementation. Preserved Phase 4A code, hard denial and transcript. Only fixed synthetic data is used. Independent review of the new fixtures is pending.

**Negative finding.** Under the [illustrative allowances](DECISIONS.md), the first full pilot attempt requires 965 + 329 + 1,114 = 2,408 seconds. Zero admitted within 1,800. The overhead terms require future validation. The separate one-second synthetic worker projection admitted three full attempts. It stopped with 667 seconds left against 556 protected, short of the 777 needed to proceed. No new limit or execution authority.

**Rehearsal.** Local group 1797242154020433000 contains three independent ledgers. The [select](evidence/phase-4b/select.jsonl) fixture locked attempt 2 after an exact tie. [Abstain](evidence/phase-4b/abstain.jsonl) had no eligible gain. [Mixed](evidence/phase-4b/mixed.jsonl) selected attempt 3. Ledger wall times were respectively 3,793,917, 3,001,167 and 2,757,375 ns. Nine mock attempts, no outstanding holds, no evaluations, launches, inference, tokens or spend. The decision files reproduced exactly. These are control tests with invented ratios, never timing or search evidence.

**Verification.** All 132 named offline tests passed including 26 decision tests. Injected private sentinels stayed out of feedback. Interrupted settlement retained the lock reservation. Missing closure, malformed records and substitution prevented finalist access. Keep the 1.10× rule provisional and the execution gate closed.

## 2026-12-14 · J010 · Evaluator feasibility

**Review.** From merge 75bc4f6, reviewed ADRs 0001–0006 and independent PR findings #3–8. [ADR 0007](decisions/0007-evaluator-qualification.md) separates the fixed utility guard from the missing VM-level termination authority. Updated readiness, policy pinning, removal identity, cancellation evidence and failure quarantine. No new guest command, VM, worker, dependency, model or candidate. No live requalification.

**Evidence.** Reproduced [Phase 2B](evidence/phase-2b.json) byte for byte from the stopped local suite 1797178802896819000 and its four recorded drills. The [cost extract](evidence/phase-4c.json) separates guard and ledger intervals. Five successful reads had a 3.884 s median trial and 1.511 s median teardown. Stalled-supervisor and paused-daemon verification took 2.166 and 4.159 s from arming. Provisioning, preflight alone and Python worker startup remain unmeasured. Local file creation times suggest 0.959–1.052 s for initial preflight plus setup. These unauthenticated wall-clock differences are excluded from the model. An attempted environment recheck could not reconstruct the original 95-byte payload. Only the original acceptance and byte count survive. Future diagnostics retain only the validated names.

**Decision.** [No-go](FEASIBILITY.md) for a genuine trial. Existing plan 2,408 s. An illustrative substitution of observed diagnostic overhead still yields 1,999.230 s for one proposal. Keep 1,800 s and all protected work. Failure recovery lacks a finite outer bound. The 1.10× rule remains provisional. First resolve independent stop and suspension fencing, then qualify a separately reviewed runtime and measurement boundary. No performance inference.

**Offline verification.** The nine named suites passed 150 tests including 18 new checks. The archived 2B summary and 4C timing extract reproduced byte for byte with the original local files. Pipe and ledger failure tests used mocks, including delayed guard completion after a wait failure. These tests establish controller decisions only. Live guard coordination and VM shutdown remain unverified.

## 2026-12-14 · J011 · VM lifecycle qualification

**Decision.** From `46b9e21`, reviewed ADRs 0001–0007, [PR #4](https://github.com/ryancburke/evolve/pull/4#pullrequestreview-6320894597), [PR #9](https://github.com/ryancburke/evolve/pull/9#pullrequestreview-6328641986), both guard revisions and the installed manager versions. [ADR 0008](decisions/0008-vm-lifecycle.md) rejects the current Colima/Lima path as an independent fence. The [Stage A review](VM_LIFECYCLE.md) separates host signal attempts from exclusive ownership, observed power-off and prevention of reactivation.

**Observation.** The unrelated default VZ profile's driver and agent PID records matched one user-owned host agent. There was no Evolve profile directory, yet three SSH multiplexer titles referenced the old alias. No liveness or disposal inference. No signal, guest connection, container, VM change, sleep or failure drill. The [live plan](VM_QUALIFICATION_PLAN.md) is blocked pending a concrete independently reviewed authority, pre-resume exclusion, owner-failure containment and separate authorisation.

**Offline evidence.** The 150 existing tests passed before the change. All 162 named tests passed with the 12 synthetic lifecycle tests, including normal settlement and retained interrupted reservations in temporary ledgers. Reproduced the private Phase 2B summary and Phase 4C extract byte for byte. No new runtime observations. The [timing plan](FEASIBILITY.md#phase-4d-lifecycle-costs) retains the 1,800 s ceiling. Neither the 2,408 s projection nor the 1,999.230 s diagnostic scenario fits. There is still no enforceable emergency bound. No model, candidate, pilot or performance claim.

### J011 · Review handoff

The [three-way comparison](VM_LIFECYCLE.md#isolation-alternatives) rejects further Colima/Lima fencing work for the candidate evaluator. Investigate direct ownership in source first, then an independent ephemeral service if owner failure or wake cannot be controlled locally. No new runtime or test code. The three previously observed SSH multiplexer titles remain unexplained and untouched.

A [development-only study](FEASIBILITY.md#smallest-proposed-change) would project 1,354 s for 67 workers and one proposal, leaving at most 446 s for extra costs and containment. These are assumptions. No approved change to the full protocol, no settlement of unresolved holds and no evidence of an enforced VM deadline. Stage B remains blocked.

## 2026-12-14 · J012 · One inert proposal and the execution decision

**Question.** Could one fresh, public request elicit a bounded replacement for the Counter histogram? Reviewed the [Phase 4D findings](https://github.com/ryancburke/evolve/pull/10#pullrequestreview-6332577271), ADRs 0001–0008, the proposal rehearsal, ledger and protocols at `dd48155`. [Commit e0642c3](https://github.com/ryancburke/evolve/commit/e0642c3768ba0c15978f471f6db3785d1d72453a) froze [the protocol](PROPOSAL_PROTOCOL.md) and prompt before the sole request.

**Observation.** A separate GPT-6.3 Astra proposer turn requested at xhigh returned [one inert source proposal](FIRST_PROPOSAL.md) using prefix sampling and full-input counts. The [manifest](../artifacts/phase-4e/manifest.json) records the exact 802-byte source digest. No iteration, execution, selection or holdout access. Unknown model usage and cost. No new paid service. Structural checks alone cannot establish behaviour.

**Decision.** [The two backend reviews](EXECUTION_DECISION.md) found no qualified candidate path. Direct Apple VM ownership leaves owner-loss and wake guarantees unresolved. The reviewed service can report deletion before actual stop. Require an independent observation path before even proposing a live empty-sandbox trial for approval. Keep the 1,800 s ceiling and all security gates. The 1,354 s development projection remains hypothetical. No live action, new runtime or performance claim.

**Verification.** All 162 existing tests and three focused [archive checks](../tests/test_proposal_archive.py) passed offline on Python 3.12.12. Replayed the Phase 2B summary and 4C cost extract from the original trusted local records with byte-identical results. No test imports or runs the proposed function.

## 2026-12-14 · J013 · Evidence of managed VM shutdown

**Question.** Could a reviewer establish that the exact guest stopped after the creator disappeared? Reviewed the [Phase 4E findings](https://github.com/ryancburke/evolve/pull/11#pullrequestreview-6338640388) at merged base `67d97e3`, [ADR 0008](decisions/0008-vm-lifecycle.md), the prior protocol and public evidence for E2B and Modal.

**Finding.** In [the pinned E2B source](SANDBOX_DECISION.md#e2b--where-the-chain-ends), the kill event can precede process exit and a checkpoint can preserve an execution ID across different Firecracker processes. Modal documents blocking termination. Neither reviewed public interface established customer-visible retirement of the exact VM and any successor after client loss. Hosted behaviour, costs and timing remain unobserved.

**Decision B.** Retain the [unsent evidence request](SANDBOX_DECISION.md#draft-enquiry-to-e2b). No provisioning. The [first public evaluation](FIRST_EVALUATION.md) would also require protected observation of Python types and exceptions, independently enforced limits, data and spend approval and isolated calibration. The 1,354 s scenario is still a projection. No change to the $0 or 1,800 s limits.

**Verification.** All 165 trusted offline tests passed on Python 3.12.12. Replayed the Phase 2B summary and 4C extract byte for byte. No model request, candidate execution, holdout, provider contact, account, guest action, paid service or change to the proposal, historical evidence or security gate.

## 2026-12-15 · J014 · One offline single-agent workflow

**Question.** Can a reviewer follow the [Phase 4E transcript](FIRST_PROPOSAL.md) from the frozen task through a recorded attempt and an independent check without requesting or executing code? Started at `6c42dba` and retained the [Phase 4F review](https://github.com/ryancburke/evolve/pull/12) restrictions.

**Implementation.** The [one-command replay](../README.md#run-the-offline-demo) uses the existing ledger and the [Phase 4A denial](decisions/0005-offline-proposal-lifecycle.md). Only the pinned adapter is available. The [checker](../evolve/screening.py) screens the reply as bytes. The controller verifies the committed report and exact copies before publishing. A repeated invocation reads the result and an incomplete attempt cannot restart.

**Observation.** Reproduced the 802-byte source digest and byte-identical report across independent local directories. Repeating the command preserved the ledger and transcript. The replay consumed one local attempt, zero model calls, zero launches and zero external spend. Original inference usage and cost remain unknown. No correctness, timing, search or confirmation result. [Execution remains blocked](SECURITY.md#phase-5a--offline-replay).

**Verification.** All 165 prior tests and 20 workflow tests passed on Python 3.12.12. Covered changed commitments, missing and malformed replies, budget denial, unexpected adapter failure, interrupted settlement and closure, and refusal of execution. A local Python audit hook observed no import, compile, exec, process launch or socket events during the initial replay and reread after loading trusted modules. This observation covers the exercised paths only.

## 2026-12-15 · J015 · Simulated managed evaluation

Starting from `7408bf7`, connected the [archived replay](FIRST_PROPOSAL.md) to a [single offline evaluation](ARCHITECTURE.md#phase-5b--offline-managed-evaluation). [ADR 0009](decisions/0009-managed-evaluation.md) records the E2B SDK review and a proposed narrowing of the provider trust requirement. No live authority changed.

The controller checked 336 public probes on each of two Counter fixtures before handling five matched pairs. The clock, lifecycle and provider replies are simulated. The evaluation report SHA-256 was `c6cd1779630a8919c309fcaadf9e70fa94bb9d9b8b176c21712bdb6e7d073c2e`. Changed bins, invalid API behaviour and missing observer evidence blocked scoring. Lost creation responses and uncertain cleanup retained reservations. No candidate correctness, timing, search or confirmation observation resulted.

All 185 prior and 26 new trusted tests passed on Python 3.12.12. With trusted modules loaded, a local audit hook observed no further import, compile, exec, process launch or socket events during the two simulations and their rereads. This covers the exercised paths only. No SDK installation, sandbox, candidate execution, new inference, private input or spend. The [first proposed smoke](SECURITY.md#one-benign-smoke-test-proposed-only) still needs separate approval and an enforceable cost bound.

## 2026-12-16 · J016 · E2B marker binding, offline verification

Started at `d799e86` after the [Phase 5B review](https://github.com/ryancburke/evolve/pull/15). The [separate controller](../evolve/e2b_smoke.py) shares the fixed marker and configuration checks with the simulation. The real binding cannot select the histogram harness. [ADR 0009](decisions/0009-managed-evaluation.md#phase-5c--marker-only-binding) records the remaining provider assumptions.

Inspected the [2.68.0 wheel](https://pypi.org/project/e2b/2.68.0/) as data. The [static check](../tests/check_e2b_wheel.py) matched its digest, nine call signatures and four result shapes. The mock now models disabled output retention. All 211 previous tests and 28 new [offline checks](../tests/test_e2b_smoke.py) passed on Python 3.12.12. A late creation ID allowed cleanup only. A lost response left the instance unknown. A kill acknowledgement without subsequent absence blocked success. Even a successful mock kept the reservation because billing was unavailable.

**NO-GO for live use.** The [checklist](E2B_SMOKE.md) requires independent review, explicit transfer and operator approval, a verified project and build, and a demonstrated spend bound. The proposed US$0.01 is a planning limit. No SDK installation or execution, real credential use, authenticated E2B request, sandbox, new inference, candidate execution, holdout access or spend. No change to the 1,800 s ceiling or scientific evidence.

## 2026-12-21 · J017 · Offline reproduction for release review

On a clean copy of the Phase 5C source tree, Python 3.12.16 passed all 239 tests in the fourteen named modules. The archived [replication analysis](REPLICATION.md#offline-replay) matched the committed report byte for byte. The [simulation](../README.md#run-the-offline-demo) completed and verified the stored report on repeat, using the reviewed fixture for both arms. No new timings, model calls, remote launches or candidate execution. The [execution decision](decisions/0009-managed-evaluation.md) remains unchanged.

## 2026-12-21 · J018 · Licence scope

The [MIT licence](../LICENSE) covers the original source and tests. The [scope](../SCOPE.md#reuse) excludes research records and the archived proposal. The execution decision is unchanged. No new experiment, candidate execution, provider call or spend.
