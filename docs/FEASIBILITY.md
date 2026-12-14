# Phase 4C · Secure evaluator feasibility

**No-go for the first genuine experiment.** Neither a bounded response to loss of the guard and guest control channel nor a qualified Python service exists. Even one proposal exceeds 1,800 seconds under both the [4B assumptions](DECISIONS.md) and the historical sensitivity calculation below. The latter is a scenario, not an observed pilot runtime.

| Decision | Disposition |
| --- | --- |
| Merge 4C | Recommend after independent source and offline evidence review. No execution permission follows. |
| Continue benign qualification | Yes for offline replay. Live work requires explicit authorisation, reviewed setup, fresh preflight and requalification of the changed guard, restricted to existing diagnostics. |
| Execute model-generated programs | **No.** See the [security gates](SECURITY.md#phase-4c-gate-review). |
| Claim a performance improvement | **No.** No isolated timings, validated sensitivity, locked real program or independent searches exist. |

## What was measured

No new guest was started. The previous profile was disposed of. Recreating it from a cache of unresolved upstream origin would not qualify the missing interpreter or VM fallback. The original [13 diagnostics and four drills](evidence/phase-2b.json) were replayed against the retained operator logs and ledgers. The [bounded cost extract](evidence/phase-4c.json) is new. All measurements predate the code changes in this branch.

Private raw references below use S for `runs/1797178802896819000/`. A task key names S/`<task>.jsonl`, the matching armed and outcome rows in S/events.jsonl and the corresponding S/budget.db reservation. A drill key names the run ID under `drills` in the [original summary](evidence/phase-2b.json) and its deadline.jsonl, events.jsonl, drill.json and ledger. Each log is limited to 256 KiB. Committed guard hashes and the suite event hash identify the historical files. Private VM details and SQLite files stay local.

| Property and raw reference | Requested limit | Observation and verification | Interpretation |
| --- | --- | --- | --- |
| VM provisioning and initial preflight · S/events | Dedicated 4 vCPU, 6 GiB, 12 GiB disk profile, no host shares. No recorded phase deadline | Profile and effective configuration hashes, guest mounts and daemon identity checked before ledger start | Configuration evidence only. No direct phase timer or VM pressure bound |
| Normal workers · S/status, limits, network, environment, mounts | 5 s client and guard, 30 s readiness wait, 45 s guard wait, 100 s accounting per trial | All five exited 0. Reservation through settlement 3.657–4.046 s, median 3.884 s. Guard arm to trigger 50.76–54.76 ms | Includes start, short utility and attached-client overhead within the armed window. Cannot isolate worker readiness or Python startup |
| Repeated preflight and setup · same five | No separate preflight budget | Ledger duration minus arm-to-verified duration 2.157–2.480 s | Residual includes process startup, preflight, create, inspect and post-verification overhead. No standalone estimate |
| Successful cleanup · same five | Verify exact removal, empty daemon and cgroup, remove parent | Trigger to verified 1.387–1.622 s, median 1.511 s. Guard counters, exit, identity and removal records | Observed on five different probes. No tail bound |
| Supervisor lost · kill and cancel | Terminate on EOF, 700 ms guard fallback | Arm to trigger 46.35 and 45.05 ms, verified by 1.388 and 1.669 s. Both exited 137 | Kill retained one launch. Cancellation settled. No combined guard failure demonstrated |
| Stalled supervisor · stall | Guard 700 ms independent of client | Trigger 700.47 ms, kill command 182.30 ms, verified by 2.166 s, exit 137 | Deadline action and removal demonstrated once. Trigger exceeded nominal duration |
| Temporary daemon outage · daemon | Same 700 ms guard, SSH kill, five daemon identity attempts | Trigger 704.73 ms, kill command 197.93 ms, one failed daemon check, teardown 3.454 s, verified by 4.159 s | Recovery after deliberately pausing and restoring the daemon. No permanent-loss bound or isolated restart timing |
| CPU · S/limits, cpu | Ordinary 100000/100000 µs, pressure parent 1000/500000 µs | Exact cgroup readbacks, 6/7 periods throttled, 2 s client deadline, created 128 | Throttling during constrained startup only |
| Memory · S/limits, memory | 268435456 bytes, swap 0, pressure parent 65536 bytes | Readback, 35 max events, one OOM kill, created 128 | Startup denial demonstrated at tighter limit. No ordinary saturation test |
| Processes · S/limits, pids | 16 PIDs, pressure parent 0 | Readback and kernel denial matching full container ID, created 128. Parent event counter remained zero | Startup rejection demonstrated. No evidence of saturation at 16 |
| Output · S/stdout, stderr | 8192 bytes per stream | Separate overflow outcomes, 8192 and 6160 bytes retained respectively | Controller discarded the crossing block. Counts are retained bytes, not total production. No hostile duplex test |
| Execution deadline · S/deadline | 3 s sleep, 300 ms client, 700 ms guard | Client timeout, returned signal at 306.37 ms from arm, verified by 1.976 s, exit 137 | Client acted first. Stalled-supervisor drill separately exercises guard expiry |

A secondary filesystem check gives a rough initial preflight estimate. In the original Mac directories, subtracting events.jsonl creation time from budget.db creation time (Python stat field `st_birthtime`) gave 996 ms for S and 1,052, 1,025, 959 and 977 ms for kill, cancel, stall and daemon respectively. In each directory the first guard log was created after the ledger. These wall-clock metadata differences include lock acquisition, temporary setup, preflight and logging. They exclude VM boot. File copying or clock adjustment could invalidate them. They are outside the hashed logs and excluded from the projection and deterministic replay.

The suite ledger recorded 53.212 s for 13 launches under a 1,500 s allowance. It excludes VM provisioning and the supervisor's initial preflight. Compare elapsed intervals on the guard's monotonic clock, never absolute timestamps across systems. In the extract, trigger_ns and verified_ns start at arming. teardown_ns is their difference. kill_command_ns is included in teardown. Drill ledger durations are deliberately omitted because three reservations never settled. The five normal observations are a descriptive subset defined by successful read-only exit, not repeated samples of one program.

## One-proposal budget

Retain 55 preparation workers (two baseline validations, five selection pairs, five transport pairs, ten parity pairs, five slow pairs, three negatives), 12 development workers (two validations and five pairs) and 62 protected confirmation workers (two validations and 30 pairs). One proposal gives the minimum end-to-end feasibility test. A second would be needed to observe adaptation to feedback.

Keep 30 s for provisioning and initial checks, 120 s inference, 5 s screening and recording, 30 s final cleanup and 30 s locking, reporting and settlement. These **215 seconds remain assumptions**. Model inference has never been measured. Charge one proposal, 10,240 projected tokens, 129 launches and evaluations, zero external spend. All six dimensions must fit independently.

For a sensitivity check take the median of each normal trial's ledger time minus its armed window through trigger, 3.831243 s. This includes guard setup and verified teardown. Substitute it once for the 4B seven-second overhead. Retain the full ten-second active window. The adjusted 13.831243 s cycle is **not a safe reservation**. The mixed utilities do not represent Python, sustained load, outliers or failed teardown.

| Component | 4B plan, seconds | Diagnostic sensitivity, seconds | Break-even design example, seconds |
| --- | ---: | ---: | ---: |
| Full cycle per worker | 17 | 13.831 | 12 |
| Provisioning and calibration | 965 | 790.718 | 690 |
| One inference and screening | 125 | 125 | 125 |
| Development validation and timing | 204 | 165.975 | 144 |
| Protected confirmation, cleanup and closure | 1,114 | 917.537 | 804 |
| Total | **2,408** | **1,999.230** | **1,763** |

The hard ceiling leaves (1,800 − 215) / 129 = **12.2868 s per complete cycle** if each receives the same allowance. With a ten-second worker this permits only 2.2868 s for everything else per launch. Even the smallest observed outside-window cost was 3.606 s. Two attempts leave just (1,800 − 340) / 141 = 10.3546 s per cycle. The 12-second example is a target to test, not permission to cut timeouts or skip safeguards. It leaves 37 seconds for any additional reserve. A smaller pilot cannot reduce the number of proposals below one.

**Worst case remains unbounded.** The 4.159 s pause drill is one observation. SSH loss, persistent daemon failure, failed VM termination and suspension have no verified time bound. Individual subprocess waits do not compose into an independent outer deadline. Before admission, prove all normal and failure branches fit, including a bounded VM stop and evidence preservation on abort. Reserve any additional non-overlapping failure allowance inside 1,800 s. Never spend the confirmation balance on further search. Check actual remaining ledger counters and a monotonic outer deadline at each dispatch, including teardown. Use one atomic reservation at a time. Stop on uncertainty with the active reservation held. The provisional 4B plan remains unchanged.

## Independent checks

From the repository root on Python 3.12 the named offline suite checks the public extract against the original summary and recomputes intervals and budget arithmetic. The [auditor](../evolve/feasibility.py) requires the original trusted stopped directories for full regeneration. Do not fetch or open third-party ledgers.

```sh
python3.12 -E -S -B -m unittest tests.test_watchdog tests.test_isolation
python3.12 -E -S -B -m evolve.feasibility | cmp - docs/evidence/phase-4c.json
```

The auditor reproduces the original summary, checks the policy, arm and removal IDs, requested and observed parent controls, retained status, mount and limit replies, ledger order and interval consistency. It cannot authenticate the original operator, inspect discarded payloads, or independently reproduce physical enforcement. A public-only checkout can run the first command. The second requires private evidence.

## Shortest next milestone

This historical Phase 4C proposal is superseded by the [Phase 4D backend decision](VM_LIFECYCLE.md#isolation-alternatives). The current stack failed the source review. No live drill is approved.

First demonstrate owner-bound **VM stop and restart fencing** with the existing sleep diagnostic under a separately reviewed test plan. Cover lost guard plus broken SSH, daemon loss and suspension. Instrument provisioning, preflight, create, readiness, kill, removal, VM disposal and ledger closure separately. Require a finite failed-run bound and verification that no resumed work can escape it. Stop or change isolation platform if impossible. Only then consider a separately reviewed, authenticated image with a fixed trusted histogram service, the [proposed protocol](ARCHITECTURE.md#proposed-isolated-histogram-protocol) and [boundary calibration](EXPERIMENTS.md#isolated-service-qualification-plan). Neither milestone authorises a generated payload.

## Phase 4D lifecycle costs

**No-go remains.** The [lifecycle review](VM_LIFECYCLE.md) identified no qualified VM stop or restart fence. No new live observations. For the five successful read-only utilities in the [historical extract](evidence/phase-4c.json), the median and maximum below are descriptive statistics over mixed commands. The maximum is the largest sample. An enforceable bound would require an authority outside the failed component that can preempt it and demonstrate the result within that bound.

| Seconds, five successful utilities unless indicated | Typical (median) | Observed maximum | Enforceable end-to-end maximum |
| --- | ---: | ---: | --- |
| Ledger reservation to settlement | 3.883533 | 4.045502 | Unknown |
| Guard arm to trigger, including attach | 0.052290 | 0.054761 | Unknown |
| Trigger to guest cleanup verification | 1.510631 | 1.621905 | Unknown |
| Ledger time less arm-to-trigger | 3.831243 | 3.991236 | Unknown |
| Emergency VM stop, independent verification and retirement | No samples | No samples | Unknown |

The residual includes teardown. Never add those rows. The earlier 4.159 s daemon-pause drill ended with guest cleanup after recovery. No VM shutdown was timed. A configured watchdog interval, Stage B abort target or proposed experiment reservation is not evidence of a maximum.

### Deadline enforcement

The [historical deadline records](evidence/phase-4c.json) distinguish a timer firing from the end of execution. All three observations below use guard arming as time zero. They predate the Phase 4C handshake changes.

| Case | Deadline and action actually observed | Verification and remaining gap |
| --- | --- | --- |
| Client timeout | The client enforced a 300 ms wait on attach. The guard received completion at 306.37 ms | Guest cleanup verified at 1.977 s. Cutting off the client wait does not stop the VM |
| Stalled supervisor | The separate guard's 700 ms timer triggered at 700.47 ms and initiated guest cgroup termination | Cleanup verified at 2.166 s with guest SSH available. No guaranteed trigger or termination latency |
| Temporary daemon pause | The same 700 ms timer triggered at 704.73 ms | Cleanup verified at 4.159 s after daemon recovery. No verified bound for permanent loss |

**No enforced VM deadline exists.** Loss of both guard and SSH, manager or owner failure, ambiguous power-off, and suspension across expiry have no verified finite recovery time. The ledger can withhold credit but cannot interrupt a VM. Reject admission if even one required containment path lacks an enforceable bound. Never infer a bound from an observed maximum.

### Instrumentation for a future approved case

Record each edge outside the guest with one independently maintained, sleep-inclusive monotonic timebase, boot identifier, tick conversion, resolution and measured observation error. Use UTC only to correlate logs. Bind events to the same owner, incarnation, lease, phase, reservation and sequence. A separate observer must survive loss of the controller and guard. During host sleep require an external time witness and proof of vCPU exclusion. Never combine raw timestamps from different clocks. Bound offsets if correlating independent observations or mark the interval unknown.

| Interval | Start and end events |
| --- | --- |
| Admission and VM provisioning | Record outer hold and lease, then mark creation request and independently observed bound VM ready. Report admission and boot separately |
| Preflight | First policy check to final identity match. Tag initial and repeated checks separately |
| Creation | First exclusive subtree setup through exact container ID and post-create inspection. Split out daemon create request and response |
| Readiness | Mark guard armed, accepted ID plus EOF, attach requested and independently observed worker start separately. No application-ready signal exists for sleep. Leave service readiness unknown |
| Active work | Verified worker start to return or fault. Mark deadline, fault onset, detection, trigger and independently observed cessation separately. A short-lived worker missed by the observer is inconclusive |
| Routine teardown | Trigger through kill acceptance, observed empty subtree, exact removal, parent absence and accepted receipt. Preserve intermediate times |
| Emergency termination | From first fault or expiry to revocation, then bound stop request to completion or error. Log in-flight normal cleanup separately |
| Power-off and retirement | Independent stopped-state observation, denial of restart and resume, disposal of storage and retirement commitment. Record request-to-proof latency even if the command never returned |
| Evidence and accounting | Final receipt or failure classification through durable archive commitment and ledger closure or verified surviving hold. Include total elapsed from admission |

Keep a bounded phase log as specified in the [Stage B proposal](VM_QUALIFICATION_PLAN.md). Report per-case raw deltas, counts, median and maximum for comparable completed cases, plus separate refused, failed, censored and unresolved cases. Report a missed observation as unknown with its last known lower bound where available. Overlapping spans are diagnostic. Use end-to-end elapsed time for admission checks. No tail estimate from one case.

### Effect on the 1,800-second ceiling

Keep all 129 workers and 215 fixed seconds from the [one-proposal projection](#one-proposal-budget). Let C cover one whole ordinary worker cycle and F cover extra non-overlapping lifecycle and abort reserve beyond the original allocations. For a common allowance, require `215 + 129 × C + F ≤ 1,800`. Count VM creation, stop, proof and disposal at their actual frequency. If each worker needs its own VM, move the repeated provisioning and retirement terms into C and remove any duplicated one-time charges. Do not cost 129 disposable VMs as a single boot.

| Extra reserve F (illustrative seconds) | Maximum uniform C (seconds, rounded) |
| ---: | ---: |
| 0 | 12.2868 |
| 30 | 12.0543 |
| 37 | 12.0000 |
| 60 | 11.8217 |

The 2,408 s projection exceeds the ceiling by 608 s. Even the historical 1,999.230 s scenario exceeds it by 199.230 s before new costs. The 12-second example has room for only 37 additional seconds total. None of these examples establishes a safe F. Separately evaluate every possible failure point as elapsed prefix plus worst remaining containment, verification, custody and closure. Compare the maximum of those paths and normal completion to the cap. Never double charge overlapping work, treat an unknown interval as zero or borrow from protected confirmation. Missing a finite bound in any path denies admission, independently of other dimensions. No change to [Phase 4B](DECISIONS.md), the threshold or the ledger.

Fencing is material even if emergency shutdown is rare. In the 12-second example a single extra 38 s reserve breaks the cap. Just 0.30 s of net additional work per launch costs 38.70 s across 129 launches. These are break-even illustrations. No incremental VM fencing overhead was measured. A new backend requires fresh estimates for every term, including repeating creation and disposal, before using this arithmetic for admission.

### Smallest proposed change

Keep the full confirmation protocol blocked. For a first engineering study, separately preregister **one proposal ending after development**, with no sealed inputs, confirmation decision, adaptation or speedup claim. The question is whether a single bounded proposal can be rejected or evaluated correctly with complete accounting, isolation and disposal evidence. Keep the 55 preparation workers, both independent development validations, five matched development pairs, symmetric warm-ups, all controls and all 215 fixed seconds including cleanup and reporting.

At the original planning allowances this gives 67 launches and evaluations, one attempt, 10,240 projected tokens, zero external spend and `215 + 67 × 17 = 1,354 s`. The remaining **446 s** is the most that additional net lifecycle costs and failure reserves could consume under those assumptions. It is unavailable for another proposal. Require measured costs and enforceable end-to-end bounds on every branch, with all six budget dimensions checked separately. Otherwise do not start.

This would be a different study approved before data collection. Never convert an underfunded confirmation run into development-only work, reduce the 30 pairs, transfer credit to a later study or release the protected balance. If confirmation is required, retain the original no-go and the provisional 1.10× rule.
