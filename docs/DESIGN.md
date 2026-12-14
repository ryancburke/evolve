# MVP technical design

## Implemented in Phase 1A

Python 3.12 standard library only. The [contract and comparators](../evolve/histogram.py) accept exact bytes and check exact list and integer types in process. Purity and absence of state remain review obligations. The [public corpus](../evolve/fixtures.py) contains four literal cases and seven sizes across four patterns. SHAKE-256 expands ASCII domain labels with an unsigned 64-bit decimal seed and size. The skew mask retains a nonzero byte at 13 of 256 mask values. Some tiny or constant cases may coincide. No confirmation inputs exist.

The [recorder](../evolve/records.py) exposes `record(path, seed)` and `replay(path)` for trusted local pathlib paths. Use a fresh file under ignored runs/ in an existing directory. One writer creates it exclusively and appends canonical ASCII JSON lines in order.

1. The fixture-run/v1 manifest binds byte-histogram/v1, development/v1, seed, ordered comparator IDs and exact/v1 analysis. Bump versions when semantics change.
2. Each case records Counter then repeated count with input digest, output and diagnosis. Six final negative observations test container type, length, element type, range, total and wrong bins.
3. The final line stores the observation count and SHA-256 over preceding lines including newlines. Replay regenerates inputs, checks the plan and recomputes diagnoses without running comparators. Negative observations are reconstructed from the frozen fixture plan and compared with the entire stored line. Arbitrary negative observations are outside this format. Unexpected diagnoses appear in failures. Invalid or interrupted archives raise ValueError. Preserve them and use a new path.

This format assumes trusted local files and a single writer. It detects accidental drift but provides no authentication or crash recovery. It omits timing, machine metadata and reservations. The full experimental archive below is future work.

## Phase 1B accounting

The [ledger](../evolve/accounting.py) uses a separate execution-budget/v1 SQLite file per run under runs/. Phase 1A fixture-run/v1 JSON Lines and its digest remain unchanged. Trusted local callers own the ledger on one thread. Never share a connection, reopen for dispatch or reuse a path.

| Budget field | Unit |
| --- | --- |
| wall_ns | Monotonic elapsed nanoseconds since ledger initialisation, including idle time |
| attempts | Work attempts started |
| evaluations | Evaluations started |
| launches | Container launches, synthetic counts only in this phase |
| tokens | Combined model input and output tokens |
| usd_micros | Millionths of a US dollar |

All fields are exact nonnegative integers. Counter defaults are zero. No model or billing integration exists. Caller estimates must bound each action. Only trusted synthetic usage is tested.

1. Create a Ledger with a fresh path and Budget. Reserve a unique work ID and a positive time allowance plus maximum counters. Only a true return authorises work. A request exceeding any remaining limit records terminal exhausted with the denied request and blocking dimensions. No counters are consumed. A reservation that expires during persistence records a timeout before dispatch.
2. Allow one outstanding reservation. Settle once as completed, failed, cancelled or timeout. Supply actual counters including failed work. Omitted counters cost the full reserved amount. Replay derives released amounts from request minus charges. The ledger measures time independently of counter reports. A wall or counter overrun retains the full charge, suppresses observation credit and terminates the run as overrun.
3. Only completed settlements may reference an observation. Persist and verify the external fixture first. A reference records the controller's commitment and does not authenticate the artifact. A file without a committed settlement grants no credit. Call finish after the final settlement for normal closure. Always close the handle, including on exceptions. Closing alone never implies success.
4. After the owner stops, recover the original file with any SQLite journal intact. Replay returns committed results, spent, held, remaining, denied request and status. Missing closure yields interrupted unless already terminal. An outstanding ID remains incomplete with its entire reservation held. Elapsed time stops at the last durable event. The true crash instant is unknown. Balances are diagnostic only. Never resume interrupted work or infer refunds. Start a new run for repeats.

SQLite FULL synchronous transactions append canonical JSON events and update a separate head digest atomically before dispatch or release. A failed database write closes the owner. Replay validates sequence, chained SHA-256, head and transitions against one snapshot without appending events or consulting a live clock. Reject invalid or incomplete databases and preserve them for inspection. Recovery may require SQLite journal rollback. The chain detects accidental corruption including tail loss relative to the head. It cannot authenticate records or detect rollback of the entire database.

This is accounting, not preemption. The final commit cost and time after a crash cannot be measured from the preceding event. Phase 2 must independently enforce deadlines, bound teardown and verify isolation. No execution path is enabled.

## Proposed pilot

All resource limits require calibration before freezing a study.

## One contract

Python 3.12 on Linux ARM64 under Colima. Implement a single deterministic function `histogram(data: bytes) -> list[int]` for lengths 0 through 1,048,576 inclusive. Return exactly 256 ordinary integers in byte order 0–255. Each equals the occurrence count of that byte. Reject booleans, negative values, side effects and state carried across calls. No approximation, external packages, native extensions supplied by candidates, files, subprocesses or input-specific lookup tables. Allow built-ins and the same reviewed standard-library subset as the baselines (initially collections). Policy checks and human source review supplement containment.

The trusted oracle increments a 256-element list once per input byte. Cross-check it with hand-calculated vectors and both comparators before freezing. Use synthetic data only. Retain generated bytes or an exact generator version, seed and digest for every case.

## Execution boundary

Use Python and uv for the future controller. Pin interpreter patch, dependencies and ARM64 image digest. No Rust component yet. A fixed worker receives source as inert bytes through a bounded pipe inside isolation. Only the worker loads it. Send length-prefixed raw inputs one at a time. Require exactly 1,024 response bytes per input, representing 256 unsigned little-endian 32-bit counts. The worker checks return type and shape before encoding. The controller checks framing, ranges, sum and every count independently. Reject extra output, premature EOF or bad exit. Worker assertions are untrusted. A forged valid frame cannot establish API compliance. Require independent source review before accepting a win.

For each trial start a fresh container, load one implementation, complete a fixed warm-up, then time a batch using the controller's monotonic clock. For each request time from first write through receipt of its entire reply, then verify outside the interval. Sum request durations. Never accept candidate clocks. Retain startup and warm-up duration separately and cap both. See [protocol](EXPERIMENTS.md).

## Run lifecycle

1. Validate the manifest and [isolation gates](SECURITY.md). Refuse missing limits, mismatched hashes, unsupported runtime settings or concurrent runs. Check controls and lock the comparator using development data.
2. Start with a reviewed fixed proposal sequence to test the pipeline. For autonomous runs use one explicitly configured offline local model with no tools. Supply the public contract, baseline source, allowed operations, development cases and previous sanitised feedback. One response supplies one complete replacement function. Count malformed responses and duplicates against the cap. No automatic retries.
3. Reserve the worst-case cost of each action before starting it, including confirmation and cleanup. Record proposal bytes before evaluation. Reject out-of-policy text without host execution. Validate before benchmarking. Return only public failure categories and aggregate development scores. Pause inference during measurement.
4. Lock the best eligible development candidate by median paired speedup, breaking ties by earliest attempt. Abstain if none beats parity. Freeze source digest before opening confirmation. Never substitute a runner-up. Publish no feedback to search from this stage.
5. Finalise as confirmed, no gain, no eligible candidate, budget exhausted, invalid run or interrupted. Preserve the reason, including inconclusive evidence. On recovery reconcile containers and reservations, mark unfinished work interrupted and start any repeat under a new ID.

## Proposed hard ceilings

One run gets 5 proposals, 8,192 input and 2,048 output tokens per call, 120 seconds per inference, 30 minutes total including calibration, 300 container launches and USD 0 external spend. Use an enforceable local inference timeout and token cap. One worker at a time, 1 CPU quota, 256 MiB RAM, no swap, 16 PIDs and 10 seconds wall time per launch. Limit source to 32 KiB. Bound the VM separately to 4 vCPUs and 6 GiB. Abort at the earliest applicable limit. Reserve 62 launches for confirmation (two validation and 60 timed), 620 seconds of launch time plus a separately calibrated upper bound for setup and teardown. Stop search before consuming this reserve. If it cannot be secured, report budget exhaustion without confirmation. Enforce an outer deadline even when estimates fail. Local energy and hardware costs remain unpriced. If calibration cannot fit, revise limits before a new study.

## Minimal archive

One directory per unique run ID with an immutable manifest, append-only event stream, content-addressed blobs and a derived report. Use JSON and JSON Lines with explicit schema versions and SHA-256 digests. One writer persists reservations before dispatch and terminal records before reporting.

| Record | Required evidence |
| --- | --- |
| Manifest | Git revision and dirty diff, problem, oracle, protocol and baseline hashes, input commitments, image, policy, host and VM details, budgets, randomisation seeds, model identity and sampling settings |
| Attempt | ID and parent, UTC timestamps, prompt and response references, source hash, usage, reservations, actual charges, status and reason |
| Trial | Implementation and input hashes, pair ID, order, phase, raw nanoseconds, validation result, exit status, resource observations, bounded diagnostics and cleanup outcome |
| Report | All attempt outcomes, locked selection, raw sample references, analysis version and seed, intervals, costs, deviations and reviewer disposition |

Keep hidden material separate until selection. Preserve exact non-secret requests and outputs as inert data. No credentials in the archive. Replay analysis from records first. Re-execution uses the same isolation gates. Regeneration is a different experiment even with identical sampling settings.

## Phase 2B diagnostic lifecycle

One [supervisor](../evolve/isolation.py) holds the profile lock and reserves one launch before starting each independent [watchdog](../evolve/watchdog.py). The review gate binds the original ten worker argument vectors. Three additional cases tighten parent limits around the same commands. The suite has a 1500-second accounting allowance and 100 seconds per reservation, including setup and teardown. This conservative envelope is separate from the proposed optimisation pilot.

The guard rechecks preflight and matches the supervisor's daemon, socket and image identity. It creates a durable pending marker, configures a fresh cgroup v2 parent and verifies a single labelled container before communicating its ID. Only the supervisor attaches the Docker client. Two bounded pipes reject excess output. Completion sends one byte. EOF signals supervisor loss. The guard has its own monotonic wait and runs in a separate session. The client deadline is 300 ms for sleep, two seconds for CPU pressure and five seconds otherwise. Guard limits are 700 ms for the sleep deadline test and five seconds otherwise. Timers exclude initial preparation.

The guard kills the guest subtree independently via SSH, samples counters with bounded rechecks, and requires the original daemon before forced removal. It checks empty Docker inventory, final cgroup population, successful removal of the parent and subsequent absence. The marker survives any uncertain teardown, including a failed preparation after fencing. A marker blocks later preflight. Preflight never adopts a stale container. An incomplete ledger remains authoritative even if the guard subsequently proves cleanup. Cancellation settles when the supervisor survives and cleanup is certain. No guard writes the ledger.

Each private run has events.jsonl, budget.db and a JSON Lines file per guard. Normal evidence writes are limited to 32 KiB per event and 256 KiB per log. The [reporter](../evolve/report.py) reads trusted stopped runs, checks commitments and matching removal IDs and emits at most 16 KiB. Summary hashes support local comparison. They are not signatures. See [reproduction and restrictions](SECURITY.md#local-verification).

CI runs only the explicitly named offline suites, including fixed small host fixtures and timing replay. No discovery, VM, execution fixture or live interruption drill is part of the workflow. The offline accounting child remains a trusted fixed crash test. Repository code itself requires review.

## Phase 3A collection and replay

Use the [frozen protocol](EXPERIMENTS.md#phase-3a--frozen-host-calibration-v1) with public development inputs only. The canonical host-pipe/v1 JSON Lines archive starts with a manifest containing source digests, budget, seed, machine and timer metadata. Validation is timed separately. The study has one validation reservation and 25 two-evaluation reservations. Each has a 20-second ledger envelope and a 19-second POSIX alarm. The overall 180-second ceiling is enforced by reservation checks. No token, monetary or container allocation. A local interruption leaves an incomplete archive and the ledger retains unresolved work. Never accept partial runs or resume by appending samples.

Each pair stores the case order, derived seeds, input SHA-256 digests, system observations and both arms. Hash zero refers to the warm-up. Subsequent hashes follow the twelve cases. Each 25-element timing vector has warm-up at index 0, scored requests at 1–12, and the diagnostic repeat at 13–24. The control process receives a little-endian uint32 length then bytes. Its reply is a uint64 call duration then 256 uint32 counts. Zero call duration is reserved for transport. A one-byte ready signal ends startup. Preparing data, oracle frames and request headers is outside the clock. Host pipe timing includes request transfer, dispatch, type checks, encoding and receipt of the full reply. Parent-side comparison and process exit are excluded. Double work encodes both results and verifies equality. Durations are nanoseconds. at_ns is a chronological wall timestamp, never a duration source.

The footer commits all preceding canonical lines with SHA-256. A complete failed control block can be reported with status control_failed. Runs stopped mid-study have no usable decision. The 512 KiB archive ceiling excludes the separate bounded-event ledger. Ledger references bind record bytes. The shareable archive supports replay without opening a SQLite file. Checksums cannot authenticate a rewritten study. Reproduction commands and selection results are in [calibration](CALIBRATION.md).

## Phase 3B replication and analysis

The [replication controller](../evolve/replication.py) schedules only fixed Phase 3A worker modes. One local owner creates a fresh directory per invocation. Development fixes eligibility before any confirmation. Each of five sessions has its own schedule, environment trace and Phase 1B ledger. Six fresh worker starts share one atomic pair reservation. Incomplete rows never become successful trials. Preserve interrupted archives and outstanding reservations locally without retry. A complete recorded calibration failure is reportable as an inconclusive session. A damaged or partial archive blocks full replay.

The [offline analyser](../evolve/power.py) reconstructs the schedule, validates the archives and reuses the order-stratified bootstrap. It keeps both clocks separate. The unit for Wilson intervals is one eligible session per condition. See the [frozen design](REPLICATION_PROTOCOL.md) and [results](REPLICATION.md). This extension leaves the host worker, isolation diagnostics, accounting schema and Phase 3A data intact.

## Phase 4A · Offline mock-search/v1

One [simulation module](../evolve/simulation.py) owns a frozen Experiment snapshot, MockProposal, Attempt and Feedback records. No model or worker interface. The public task ID is byte-histogram/v1. The source selects only existing hand-case bytes in the manifest order. They are identifiers for a rehearsal and cannot represent a real submission. SHA-256 covers exact immutable bytes. The recognised fixture contains all byte values, including NUL. No parser, syntax check, score, selected source or holdout exists.

- A fresh run has a 30-second ledger allowance and four attempts, reducible to zero. Each request reserves one attempt and five seconds before accessing its fixture. Evaluation, launch, token and USD limits are zero. Ledger time measures elapsed accounting time and provides no independent preemption.
- READY enters RESERVED on a grant. A rejection returns to READY. The only recognised case enters execution_blocked. The no-argument gate must raise its specific denial. Even an unexpected normal return halts the run. Only attempt number and a fixed reason enter feedback. No feedback is sent anywhere.
- The owner creates budget.db and events.jsonl exclusively. Canonical ASCII JSON lines contain a manifest and fixed observations. Persist each line before settling the cumulative SHA-256 including newlines. Completed means proposal handling finished, even for rejection. Denial for insufficient budget ends as exhausted. A late settlement can end as overrun without credit.
- Replay only a stopped trusted local directory. Reconstruct the fixed transitions and compare exact bytes and ledger commitments. Incomplete accounting remains interrupted. An outstanding or timed-out attempt may leave a prefix of one uncommitted record. Ignore that prefix for feedback and preserve the file. A missing manifest or corrupt committed record prevents replay. Use Phase 1B recovery separately to inspect holds. Never resume or silently repeat work.

The [reference transcript](evidence/phase-4a.jsonl) is deterministic across ordinary completed rehearsals. Full replay needs the original private ledger, including actual elapsed times. Neither copy authenticates the operator.
