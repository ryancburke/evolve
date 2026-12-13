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
