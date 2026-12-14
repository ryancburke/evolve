# Phase 4B · Offline decision controls

**The proposed pilot is infeasible under this projection.** The one-attempt requirement is 2,408 seconds against a fixed 1,800-second cap. The three successful accounting rehearsals below use a separate synthetic workload. No program, worker, model, holdout or optimisation search is involved. See [ADR 0006](decisions/0006-protected-decisions.md) for the invariants.

## Planning before admission

[Planning](../evolve/planning.py) uses the [Phase 1B dimensions](DESIGN.md#phase-1b-accounting). For each dimension require remaining capacity ≥ next full action + protected capacity. Include preparation in the first test. If even one attempt cannot fit, admit zero and leave the projection unspent. Otherwise debit each admitted action at its maximum, including failed inference and rejected proposals. Stop before a request would touch the protected balance. Time cannot buy another attempt, evaluation, launch, token or dollar.

The design ceilings are 1,800 seconds, five proposals, 300 launches, 8,192 input and 2,048 output tokens per proposal and zero external spend. Derive a 51,200 combined token cap. For planning assume a separate 300-evaluation cap and count each worker launch as one evaluation, even controls. Model calls use no evaluations here. Token estimates do not establish bills. Keep all six checks even when two counters happen to match.

These **unverified planning assumptions** add two seconds of startup, two for watchdog handling and three for teardown to each ten-second worker allowance. Each worker includes its warm-up. The synthetic column replaces only the ten-second worker term with one second to exercise the decision branches. It provides no evidence for shortening any live limit.

| Work | Launches and evaluations | Pilot seconds | Synthetic seconds |
| --- | ---: | ---: | ---: |
| Preparation and calibration | 55 | 965 | 470 |
| One full attempt | 12 | 329 | 221 |
| Protected confirmation and closure | 62 | 1,114 | 556 |
| Minimum with one attempt | 129 | 2,408 | 1,247 |

- Preparation allows 30 seconds for provisioning and checks. Count two baseline validations, five comparator pairs, five transport pairs, ten parity pairs, five slow pairs and three negative checks.
- Each attempt includes 120 seconds for inference, five for screening and evidence handling, two validation workers and five development pairs. Charge one proposal and 10,240 projected tokens even on failure.
- Protect two sealed validations and 30 paired comparisons. Add 30 seconds for final cleanup and 30 for locking, reporting and evidence settlement. Never divert that capacity to more search.
- The synthetic projection admits three attempts. After 1,133 seconds it has 667 left. A fourth could fit alone but requires 777 seconds with protection. The exact-fit test supplies only preparation, one attempt and protection. It leaves precisely the protected vector. Removing one required unit in any positive dimension prevents admission. A separate nonzero synthetic price check exercises the money dimension.

No timings support the overhead choices. The diagnostic watchdog study used a different 100-second per-probe envelope. Even ignoring the seven extra seconds per launch, the draft five maximum rounds and confirmation already exceed the ceiling before calibration. Revisit the protocol and measure overhead under separate authority. Do not infer safety from a projection.

## Decision and feedback

[Decision code](../evolve/decisions.py) accepts only the three named fixture plans. The schema is synthetic-decisions/v1. The source identity is SHA-256 of a domain-separated fixture label, scenario and attempt. It has no executable counterpart. The baseline is a synthetic identity. Five pairs of positive bounded integers represent dimensionless ratios in invented units. These are neither nanoseconds nor independent searches.

A development reference binds the exact pairs, protocol, problem, comparator and synthetic source identity. Require attempt numbers in order, exact types and fixture agreement. Reject inconsistent or missing evidence for a claimed valid development. Explicitly rejected, incorrect and incomplete attempts have no pairs, score or measurement reference. They remain charged. Select the greatest exact rational median strictly above one, retaining the earliest on equality. This is a development ranking. The provisional [1.10× confirmation rule](REPLICATION.md) is never applied.

| Synthetic transcript | Decision | Purpose |
| --- | --- | --- |
| [select](evidence/phase-4b/select.jsonl) | Attempt 2, 5521/5000 | 1.1041, 1.1042 and 1.1042 all round to 1.10. Exact ranking beats the first and resolves the tie. |
| [abstain](evidence/phase-4b/abstain.jsonl) | Explicit abstention | Rejection, incorrect result and an exact parity median leave no winner. |
| [mixed](evidence/phase-4b/mixed.jsonl) | Attempt 3, 101/100 | Incomplete, slower and above-parity observations demonstrate eligibility separately from confirmation. |

Only the feedback subrecord is public to a hypothetical proposer. Build it from attempt index, a fixed reason or development_valid and, for correct complete development, nearest hundredths rounded ties-to-even and capped at 999 hundredths. No remaining budget, digest, raw pairs or private context is authorised. Three records bound history. Tests inject private sentinel fields, attempt substitution through allowed fields and check an exact public history. They cannot establish noninterference for a future model integration.

## Lock and replay

Each local simulation uses a fresh directory, a 30-second accounting cap and a single Phase 1B ledger. Reserve five seconds and one mock attempt before each observation. After three settlements, reserve five seconds and zero attempts for the lock. Evaluation, launch, token and financial limits are zero. Actual ledger wall time measures this bookkeeping alone.

The sole writer creates decisions.jsonl exclusively and appends canonical ASCII JSON lines. Each observation and the final lock are flushed and synchronised before settlement with a SHA-256 reference. The manifest binds the fixture list by digest, protocol, baseline, rule, projected budget and local allowances. The lock binds those identities, ordered history including feedback, budget projection and the exact winner or explicit null fields for abstention. There is no update or reopen operation.

1. Portable verification takes the expected scenario separately, reads at most 8,193 bytes for an 8 KiB limit and compares every byte with the exact recomputed schema and values. It rejects extra fields, duplicate keys, alternate types, reordering, truncation and trailing decisions. The supplied bytes never select a parser, policy or scenario.
2. Local replay also requires the original trusted ledger, exact reservations, successful ordered settlements, matching digests and closure. Only then can a reader return the single hypothetical finalist identity. Abstention, a torn lock or a complete line without settlement cannot yield a finalist. Never open external SQLite files.
3. On interruption inspect the stopped ledger with Phase 1B recovery. Preserve any hold and partial evidence. Never retry an action, repair the transcript, select a runner-up or resume. A missing or corrupt record blocks replay. Hashes cannot prevent a trusted owner rewriting or rolling back an entire directory.

From a trusted checkout, run the focused offline tests to verify all three archived transcripts, repeat fresh local simulations in temporary directories and exercise recovery.

```sh
python3.12 -E -S -B -m unittest -v tests.test_decisions
```

The example files alone establish deterministic arithmetic and ordering. The original local accounting databases stay private. Any change to the fixture semantics needs a new version. [Security approval](SECURITY.md#phase-4-security-checklist) remains outstanding.
