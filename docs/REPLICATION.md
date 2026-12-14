# Phase 3B · Can 30 pairs detect a 1.10× effect?

**Insufficiently validated.** Identical implementations produced zero confirmations in five sessions. Removing one redundant computation per ten requests produced three confirmations in five. The measurements consistently separated this control from parity. The 1.10× median cutoff made the final decision sensitive to small changes around the boundary. Keep the rule frozen for this study. It has no demonstrated guarantee of high detection or rare false positives.

## Evidence and scope

The [Phase 3A review](https://github.com/ryancburke/evolve/pull/5) covered the two worker modes and measurement path. The [pilot](CALIBRATION.md) screened noise without direct near-threshold trials. We froze the [protocol](REPLICATION_PROTOCOL.md) at 9463254 and the [collector](../evolve/replication.py) at 0e7f716. A separate 12-pair development run qualified the fixed mix at 1.107885× (AB 1.110292, BA 1.105210, drift −0.018%). Commit 61313c7 pinned the [decision and source hashes](evidence/phase-3b/freeze.json) before s1. No retries, exclusions or threshold changes.

Both arms run the locked Counter method. For the positive control, arm A uses the previously reviewed double-Counter worker on one of ten scored requests per size. B uses ordinary Counter throughout. Removing that work saves a genuine computation. The worker also verifies and encodes the second result. The new schedule combining these modes awaits independent review. There is no discovered optimisation or known constant 10% latency gain.

We applied the confirmation rule to public synthetic batches over trusted host pipes. Each arm scores 30 requests over three workers instead of the proposed search protocol's 12 requests in one worker. This lets the existing modes express an 11:10 computation ratio with equal message counts. The paired null uses the same schedule with ordinary Counter throughout. All four patterns have equal representation within a size over each trial. No sealed search, new transport run, isolated service or model was involved.

## RQ1–3 · Repeatability, detection and false positives

Each row is one independently started session with two 30-pair trials. Entries show the median of summed host pipe time A/B and the 95% order-stratified whole-pair bootstrap interval. Each trial has 15 AB and 15 BA pairs. Decisions use unrounded ratios.

| Session (UTC start, 14 Dec 2026) | Identical | Positive control | Positive confirmed |
| --- | --- | --- | --- |
| [s1](evidence/phase-3b/s1.jsonl.gz) 08:46:42 | 1.000641 [0.996656, 1.004235] | 1.101536 [1.097736, 1.109213] | Yes |
| [s2](evidence/phase-3b/s2.jsonl.gz) 08:47:45 | 0.997155 [0.994494, 1.003777] | 1.096281 [1.090052, 1.100992] | No |
| [s3](evidence/phase-3b/s3.jsonl.gz) 08:48:49 | 0.998118 [0.994023, 1.002048] | 1.098473 [1.089398, 1.109140] | No |
| [s4](evidence/phase-3b/s4.jsonl.gz) 09:04:42 | 1.003494 [0.999084, 1.011963] | 1.105008 [1.095813, 1.109576] | Yes |
| [s5](evidence/phase-3b/s5.jsonl.gz) 09:06:17 | 1.003269 [0.996964, 1.008478] | 1.100143 [1.095527, 1.113465] | Yes |

- **Repeatability.** The median of session medians was 1.000641× under the null (sample SD 0.002894) and 1.100143× for the positive control (SD 0.003287). Within-session relative MAD ranged from 0.58–1.05% and 0.69–1.30% respectively. The descriptive medians across 150 pairs per condition were 1.000136× and 1.099705×. Pooling pairs would obscure the split verdicts.
- **Detection.** All five positive intervals excluded parity, and all five included 1.10×. The median fell short twice. Passing requires a median ≥1.10× and a lower endpoint >1.00× plus valid controls. No trial established a lower bound of 1.10×.
- **False positives.** Every null interval contained parity. Zero confirmations still permits a high underlying error rate. Five sessions furnish five outcomes per condition. The 10,000 bootstrap draws estimate within-trial uncertainty only.

## RQ4 · Workload sensitivity

Rates use two-sided 95% Wilson score intervals with one vote per session. All trials were eligible, so conditional rates equal yields over the full plan. The size screens share pairs and inherit the aggregate stability gate. They cannot be counted as extra replications.

| Scope | Median of positive session medians | Positive confirmations (95% interval) | Null confirmations (95% interval) |
| --- | ---: | ---: | ---: |
| Aggregate | 1.100143× | 3/5 · 60% (23.1–88.2%) | 0/5 (0–43.4%) |
| 4 KiB | 1.082342× | 0/5 · 0% (0–43.4%) | 0/5 (0–43.4%) |
| 64 KiB | 1.093831× | 1/5 · 20% (3.6–62.4%) | 0/5 (0–43.4%) |
| 1 MiB | 1.100010× | 3/5 · 60% (23.1–88.2%) | 0/5 (0–43.4%) |

The largest size accounts for about 93.8% of scored time in every block (median share across arms and pairs). Its decisions match the aggregate exactly. Only s5 cleared the 64 KiB screen. The 4 KiB positive session medians were 1.0647–1.0899× over pipes. The secondary call clock gave 1.0779–1.1019×. Fixed costs plausibly dilute the smaller effect, consistent with the earlier transport pilot. We did not subtract overhead or establish causality. Differences in effective latency gains limit comparisons of statistical power across sizes.

## RQ5 · Robustness and limits

- **Checks.** All six validations and all 58,050 request/reply checks passed, including warm-ups, repeats and padding. Per-session calibration parity ranged from 0.9901 to 1.0049 and slow duration from 2.002 to 2.043×. Finite fixtures only test the observed contract.
- **Order.** AB minus BA aggregate median differences ranged from −0.00560 to +0.00539 under the null and −0.01613 to +0.00621 for the control. In s5 the positive order medians straddled the cutoff (1.09733 and 1.11346). The seeded block shuffles happened to put the null first in all five sessions. Balanced arm order cannot resolve confounding between condition and block position.
- **Drift.** Absolute midpoint drift stayed below 0.87% and absolute lag-one correlation below 0.35 across confirmation blocks. All passed the 10% and 0.60 screens. The last two sessions after a longer gap had higher null medians than the first three. Five nearby sessions on one host do not demonstrate independence. Wilson coverage assumes independent binary trials with a common rate.
- **Environment.** Apple M4 Pro, 14 logical cores, macOS 15.4.1 ARM64, Python 3.12.12, AC, power mode 0, sampled confirmation-session one-minute loads 1.27–2.13. Thermal warning snapshots cannot establish constant clock speed or temperature. Results apply to this workload and host boundary only.
- **Resources.** Including [development](evidence/phase-3b/dev.jsonl.gz), 12 development + 75 calibration + 300 confirmation pairs used 2,322 worker starts and six validation allocations, 2,328 ledger evaluations and 280.692 seconds of 1,020 allowed. This excludes operator gaps and offline analysis. All reservations settled. Zero containers, model tokens and external spend.

The preregistered support criteria require a false-positive upper bound ≤5% and detection lower bound ≥80%. Even perfect counts in five sessions cannot meet them. The primary lesson is that detecting a departure from parity and crossing a practical cutoff are distinct. More pairs can narrow a trial interval while leaving a true effect centred at the cutoff hard to classify. Any follow-up should preregister more independent sessions across days, balance block position, and measure a range of independently calibrated effects below, at and above the cutoff. Specify which effect must achieve high detection before considering a revised rule. No further collection or search is authorised here.

## Offline replay

From this checkout with Python 3.12, regenerate the [report](evidence/phase-3b/report.json) without launching a worker.

```sh
python3.12 -E -S -B -m evolve.power > /tmp/evolve-3b-report.json
cmp /tmp/evolve-3b-report.json docs/evidence/phase-3b/report.json
```

The [analyser](../evolve/power.py) verifies frozen source digests, the development decision, archive checksums, budgets, chronology, schedules, input hashes and timings. Each gzip file holds canonical JSON Lines with a manifest, validation duration, paired observations, final environment and accounting footer. The local ledger observation hashes were checked against raw records before export. The published files allow arithmetic and schedule replay. They cannot independently attest to clock integrity or reconstruct discarded histogram replies. The study is closed. Preserve the original commits and evidence.
