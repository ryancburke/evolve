# Phase 3A · Trusted host histogram calibration

**A 1.10× change appears distinguishable from ordinary paired noise in this session.** The aggregate identical-implementation median was 1.006× with a 95% interval of 0.982–1.019×. This is a feasibility result for trusted host pipes. It gives no estimate of isolated service sensitivity or optimisation success.

## Reproduce the analysis

From the repository root with Python 3.12, replay the [raw records](evidence/phase-3a.jsonl) and compare against the [reference report](evidence/phase-3a-report.json).

```sh
python3.12 -E -S -B -m evolve.analysis docs/evidence/phase-3a.jsonl > /tmp/evolve-host-report.json
cmp /tmp/evolve-host-report.json docs/evidence/phase-3a-report.json
```

The [protocol](EXPERIMENTS.md#phase-3a--frozen-host-calibration-v1) was committed at 7b8967b before collection. The [collector and analysis](https://github.com/ryancburke/evolve/commit/8bb66f796830984beb65fd05df7eae6622604461) were committed before the single study. Run 1797180739658192000 used an Apple M4 Pro, 14 logical cores, macOS 15.4.1 ARM64 and Python 3.12.12. Collection used 51 evaluations including initial validation and 16.629 seconds of ledger time. All 26 observation references matched the archived record hashes. No models, paid services or containers were used.

An independently authorised repeat on the study Mac uses `python3.12 -E -S -B -m evolve.calibration` on AC power with macOS telemetry available. Preserve the fresh directory under runs/ even if controls fail. Supply its timings.jsonl to the analyser. Repeating the experiment produces new timings. Only replay of the archived evidence should be byte-identical.

## Primary results

Five selection pairs locked Counter at 74.239 ms median per twelve-request batch versus 519.949 ms for repeated count. The following table compares identical Counter copies over ten fresh pairs. Each size sums four distributions. Relative MAD is the median absolute deviation of the paired ratio divided by its median. Intervals use 10,000 seeded, order-stratified whole-pair resamples. Transport and redundant work have five separate pairs each.

| Input | Median batch ms per arm¹ | A/A median | 95% interval | Relative MAD | Transport share | Double / single |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4 KiB | 0.374 | 1.022 | 0.969–1.040 | 2.58% | 12.99% | 1.811× |
| 64 KiB | 4.230 | 1.005 | 0.992–1.036 | 1.23% | 2.08% | 1.933× |
| 1 MiB | 69.792 | 1.006 | 0.980–1.017 | 1.14% | 1.04% | 2.027× |
| Aggregate | 74.393 | 1.006 | 0.982–1.019 | 1.37% | 1.14% | 2.021× |

¹ Median over the 20 first-pass A/A arms. Medians need not add. About 94% of aggregate duration came from 1 MiB cases. No transport subtraction was applied. The fixed-reply control bypasses answer construction and packing. It estimates framing and transfer costs, not the complete non-computational cost of a real request.

Both aggregate controls passed the original thresholds. The slow control interval was 2.012–2.060× in duration, above the 1.20 floor. Doubling also adds a second encoding and equality check. The secondary call-only median slowdown was 2.035×. The fixed control establishes gross separation and does not directly test a 10% improvement.

## Order, variation and stability

| Input | A first / B first median A/A | Repeat / first | Median absolute same-case change | Call-only A/A interval |
| --- | --- | ---: | ---: | --- |
| 4 KiB | 1.019 / 1.026 | 1.004 | 4.72% | 0.976–1.042 |
| 64 KiB | 1.013 / 0.996 | 1.009 | 4.08% | 0.993–1.041 |
| 1 MiB | 1.009 / 1.003 | 1.005 | 2.64% | 0.980–1.017 |
| Aggregate | 1.009 / 1.003 | 1.006 | 3.90% | 0.982–1.019 |

The order split was largest at 64 KiB. Only five identical pairs per order were available. Aggregate first-pass batch quartiles were 73.853 and 75.147 ms. Repeating a warm batch was slightly slower in every size group. These are warm-state comparisons, with no cold-start arm. Initial validation took 783.3 ms. Median process startup was 12.59 ms and the separate 64 KiB warm-up took 0.823 ms in identical arms.

Median individual request durations in microseconds across both identical arms show the distribution effect. Distinct workloads contribute to within-batch spread, so this spread is not an estimate of timing noise.

| Input | Uniform | Constant | Periodic | Skewed |
| --- | ---: | ---: | ---: | ---: |
| 4 KiB | 74.7 | 99.5 | 98.1 | 100.2 |
| 64 KiB | 834.7 | 1108.7 | 1115.0 | 1161.1 |
| 1 MiB | 16741.7 | 17523.9 | 17324.5 | 18296.8 |

The aggregate early-to-late paired midpoint shift was −0.49%, within the 10% stop rule. One-minute load ranged from 1.12 to 1.19 on AC power. Power mode was 0. macOS reported no recorded warnings and no CPU power status. This gives no temperature trace or assurance of fixed CPU frequency. The monotonic clock reported 41.67 ns resolution, minimum positive increment 41 ns and 322 zero deltas in 1,000 back-to-back reads. Every scored duration was positive.

## Interpretation and next milestone

The predeclared screen passed at each size and in aggregate for both clock boundaries. Even so, individual 4 KiB pipe pairs ran from 0.959× to 1.071× with identical code. A 1.10× call-level gain need not become a 1.10× end-to-end gain. A true effect right at the decision boundary may also miss the median cutoff. The screen assumes multiplicative noise and gives no power guarantee. This study used a single machine and session, one selected baseline and zero search replications. Block order, temporal dependence, core scheduling and warming may matter.

For a separately reviewed next milestone, repeat across sessions and power states under a preregistered design. Include a reviewed near-threshold control, check false positives and power with 30-pair batches, then decide whether to retain the threshold. Any future isolated service needs independent calibration and security review. No search or candidate execution is authorised.
