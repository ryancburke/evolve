# Experiment protocol

The search protocol remains a draft. The two trusted host studies below have separate frozen designs. Freeze a version before search. Any change after observing results starts a new study and leaves the original record intact.

## Hypotheses and controls

| Question | Comparison | Primary outcome |
| --- | --- | --- |
| H1, first pilot | One adaptive local proposer versus locked baseline | Confirmed paired speedup |
| H2, later | Planner and implementer versus one agent and independent samples of the same model | Difference in confirmed win rate by task class |
| H3, later | Mixed providers versus each constituent alone with the same roles | Gain over the best single-provider arm |
| H4, later | Search policies at common dollar caps | Confirmed gain per dollar across all runs |
| H5, later | Prior public experiment memory versus empty and shuffled memory | Attempts to first promising candidate and confirmed win rate on unseen tasks |

The first run demonstrates feasibility only. For later comparisons use independent searches as experimental units, block by task and seed, randomise arm order and match total spend ceilings, evaluation counts and time limits. Count planning, retrieval and failed calls. Freeze model versions and memory snapshots. Separate task families across memory construction and evaluation. Use fresh confirmation sets per study, shared across arms only after all selections lock. Treat failures as non-wins and censor time-to-success at the cap. Estimate replication needs from pilot variance and a predeclared minimum effect. Preregister primary contrasts and multiplicity correction before comparing arms. Timing repetitions do not increase the number of independent searches.

A promising candidate is the first development-valid proposal with median paired ratio above 1.00. Record its proposal index and elapsed time, censoring searches without one. A confirmed success occurs only when the locked selection passes the entire confirmation rule. Record time through that verdict. Never backdate it to the first promising proposal. Estimating first confirmed success across multiple opportunities requires a separate preregistered design with fresh holdouts and charged confirmation costs.

For a future manual arm give independent engineers the same public materials, dependency policy, submission cap, feedback and locked confirmation procedure. Exclude AI assistance, log experience, active engineering minutes, submissions and compute, and predeclare the time allowance. Report labour separately from model charges. Establish human recruitment and cost assumptions before claiming economic superiority.

## Baselines and validation

Independently implement both a collections.Counter pass with dense extraction and 256 calls to bytes.count. Charge all conversion to the required list. Record both sources and timings. Select the lower median batch time over five interleaved development trials each, breaking ties in favour of Counter. Lock it for the study. Report both development results. Claims concern the locked comparator within this Python dependency policy only.

In a separate development validation launch for each implementation, and again with fresh cases before confirmation timing, check empty input, each singleton, all byte values, repeated 0 and 255, alternating bytes, lengths around powers of two, maximum length and seeded random, skewed and periodic cases. Check repeated calls and shuffled order. Verify concatenation adds histograms componentwise. Use distinct development and sealed confirmation seeds. Compare every response, including warm-ups and timed outputs, with the trusted oracle. Any mismatch, mutation of evaluation inputs, timeout or protocol violation disqualifies the candidate for that phase. A baseline or oracle failure invalidates the run. Finite tests cannot establish universal equivalence.

## Measurement boundary and calibration

Primary outcome is paired speedup in summed warm end-to-end service latency. The trusted host times each request with a monotonic clock from first write through complete reply, including transport, guest scheduling and encoding. Exclude provisioning, warm-up and oracle checks. This measures the service on this stack.

A future secondary computational measure would use a protected in-guest supervisor outside the worker to sample kernel CPU accounting for the isolated worker group immediately before dispatch and after response, with inputs already staged in guest memory. Include worker marshalling and all charged threads. This estimates CPU work, not pure function elapsed time. Reject worker timestamps. Require evidence of exclusive attribution, sufficient counter resolution and negligible harness overhead before reporting. A function-only claim needs a stronger independently verified boundary.

Before each study measure a matched no-compute transport control with the same payload sizes and fixed replies, record its share of latency by size and check timer resolution. Predeclare acceptable overhead and noise from a separate pilot before freezing. Never subtract control latency post hoc. Require the controls below at the claimed boundary and repeat after environment changes. If overhead obscures the target effect, withhold performance claims and redesign the batch in a new protocol.

## Measurement plan

1. Fix the hardware, image, VM allocation, power mode and background workload. Record host OS, guest kernel, runtime, CPU architecture, thermal observations if available and competing load. Run serially on external power. No model inference during trials.
2. Define one batch as twelve inputs, one per combination of 4 KiB, 64 KiB and 1 MiB with uniform random, constant, approximately 95% zero and periodic data. Shuffle by recorded seed. Weight by total elapsed time, so large inputs can dominate. Report per-size diagnostics. Use one separate 64 KiB warm-up per launch. Exclude startup from the primary metric and report it separately.
3. Calibrate with 10 pairs of identical baseline copies and 5 pairs against a reviewed control doing redundant full computations. Require the identical median ratio within 0.95–1.05 and the slow control median at least 1.20 times baseline duration. Require rejection of wrong-bin, malformed-output and nonterminating fixtures. Stop on failure. These checks detect gross faults and do not estimate a false-positive rate.
4. Use five development pairs per valid proposal. Within a pair use identical input bytes and order, fresh workers and randomised baseline/candidate order. For five pairs, put the candidate first twice and the baseline first twice, then choose the fifth order by a seeded coin flip and shuffle all five. Record each pair. Select once as specified in [design](DESIGN.md).
5. Confirm the locked candidate with 30 fresh pairs, 15 in each order shuffled in advance, independently seeded batches and no early success stopping. After locking, validate each arm in its own untimed disposable launch on identical sealed cases in identical order. Destroy both workers before timing. Use the same separation in development. Give both arms of every timed pair the same single warm-up input in fresh workers. Keep validation, warm-up and timing streams separately seeded within each phase. Commit sealed seeds privately before search, reject accidental reuse of development benchmark batches and never feed sealed outcomes back. Universal edge cases can recur and provide no secrecy. Retain all observations. No trimming or reruns for disappointing samples. Infrastructure interruption, missing pairs or a failed control prevents a positive verdict.

## Decision and reporting

For each pair divide baseline batch nanoseconds by candidate batch nanoseconds. Report the median ratio and a percentile 95% interval from 10,000 seeded resamples of whole pairs with replacement, stratified by order. Report raw durations, quartiles, order effects and a time trace. If drift or serial dependence undermines pair independence, mark the interval exploratory and withhold confirmation pending a new blocked study.

Require all checks, source review, intact provenance, median speedup at least 1.10× and lower interval endpoint above 1.00×. The interval describes within-machine timing variation for one selected program. It excludes search variability. Report slower results, uncertain gains, abstentions, all rejection counts and budget stops. Retire revealed holdouts from future confirmation.

Report wall time, launches, tokens, peak memory where available and actual billed USD including failed proposals. For a common workload define gain as the fraction of time saved, 1 − 1/speedup, for confirmed winners and zero otherwise. Divide summed gains by summed expenditure across all searches. Report raw regressions separately. At zero cost report the ratio as undefined. Keep local resource use visible. Never infer economic superiority from a free local run.

## Phase 3A · Frozen host calibration v1

Freeze before collection. This is a public-input engineering pilot, with no sealed confirmation, search or VM execution. See [ADR 0004](decisions/0004-host-calibration.md). All times are monotonic host nanoseconds.

- Use Python 3.12 on AC power. Record host, clock resolution and 1000 consecutive clock differences, power and thermal observations where available and system load. Check both reviewed methods on public fixtures before collection. Check malformed and wrong-bin rejections. Exercise the timeout path in tests without a live nonterminating program.
- Master seed 31001. In sequence use five Counter versus count pairs to lock the faster median warm host batch (Counter wins ties), five locked versus transport pairs, ten locked versus identical pairs and five locked versus double-work pairs. Randomise balanced AB/BA order separately per block with a seeded extra arm for odd counts. Shuffle the twelve development/v1 inputs once per pair. Derive a separate 64 KiB uniform warm-up. Use identical input bytes and order in both arms. Deterministic patterns can recur.
- Start a fresh fixed host interpreter per arm. Exclude startup through readiness, precomputed oracle answers, one warm-up and answer checks. Primary host pipe time starts before writing the length and payload and stops after the fixed reply and timing metadata arrive. Secondary call time covers the reviewed implementation including dense output construction. For double work span both complete calls. Check every answer outside the intervals. Transport returns a constant zero frame with identical sizes, verified as protocol data. No transport subtraction.
- Use only the first measured pass for decisions. Repeat the same batch once in the same process for warm-up sensitivity. Compare identical cases across passes and distribution timing spread within a batch. Keep raw order, durations, input hashes and load trace. Report medians and quartiles across pairs, median absolute deviation relative to the median, order-specific medians and absolute late versus early baseline shift. Calculate aggregate ratios from summed request times, plus one sum per size. Use 10000 whole-pair resamples stratified by order with seed 31002, linear percentile endpoints.
- Apply the existing aggregate A/A band 0.95–1.05 and slow duration floor 1.20 to host pipe time. Stop before the next block on failure. As additional pilot safeguards stop on loss of AC, load average above logical core count, invalid answers or timing, or more than 10% shift in median paired midpoint duration between first and last five identical pairs. No trimming, retries or threshold tuning. Transport share is descriptive. No existing pilot sets its acceptable ceiling.
- Interpret 1.10× as provisionally resolvable at a boundary and size only if the aggregate controls and stability pass, its A/A interval contains parity, upper endpoint is below 1.10, lower endpoint times 1.10 exceeds one, and both order medians lie within 0.95–1.05. This multiplicative noise screen is an assumption, not statistical power or a confirmation. Report control and diagnostic results even if inconclusive. No independent optimisation searches occur.
- Limit total collection to 180 seconds, 25 pairs, 50 worker evaluations plus one validation reservation, no paid resources. Bound individual work and evidence size. An interrupted or damaged archive cannot establish a calibration pass.

## Phase 3B · Host replication v1

The [frozen replication protocol](REPLICATION_PROTOCOL.md) tests the proposed 30-pair rule using a constructed workload and the existing host worker. It uses public batches of 30 scored requests per arm, separate development measurements and no search or sealed inputs. See [session outcomes and uncertainty](REPLICATION.md). Leave the 1.10× median and >1.00× lower-bound rules unchanged. The evidence is insufficient to validate their operating characteristics.

## Phase 4A · Offline rehearsal

[ADR 0005](decisions/0005-offline-proposal-lifecycle.md) authorises only a fixed simulation for review. Its four records test attempt accounting and denial. They supply no candidate evaluations, timing pairs or independent searches. The [first pilot design](OPTIMISATION.md) requires fresh preregistration, credible resource bounds and separate security and measurement approvals. The provisional 1.10× rule is unchanged.
