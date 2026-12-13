# Experiment protocol

Draft for preregistration. Thresholds, sizes and counts are design choices, with no pilot data yet. Freeze a version before search. Any change after observing results starts a new study and leaves the original record intact.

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
