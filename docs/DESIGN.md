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

## Phase 2A diagnostic lifecycle

The [supervisor](../evolve/isolation.py) creates a private directory under runs/ for each invocation. It records the profile expectations, mount inventory, daemon identity, image digests, syscall policy, requested flags, inspected fields, bounded observations and removal checks in events.jsonl. Local evidence can include machine identifiers. Keep it out of Git. The log is separate from the transactional budget.db. A partial log is insufficient for a pass.

A nonblocking profile lock serialises the suite. Verify the idle guest and pinned layer, reconcile only the exact labelled fixture name and require an empty daemon. Reserve one launch per probe. Each of ten diagnostics receives a 100-second accounting envelope within a 900-second suite. Control commands have individual ten-second deadlines and 128 KiB per pipe. Worker attachment is capped at five seconds, or 300 ms for the sleep check, with 8 KiB per pipe. The host drains both streams and kills the client on overflow or deadline. Forced removal and an empty inventory check follow in a finally block. Control failures stop the suite.

Expected denials, overflow and deadline observations count as completed diagnostics only when the expected condition and cleanup were observed. Unexpected failures conservatively charge the reservation. Abrupt termination leaves a hold. The next invocation starts a separate ledger and reconciles stale containers after preflight. The finite sleep can leave transient overlay and namespace mounts. Wait up to five one-second intervals for an idle inventory and reject persistent drift. No automatic replay or refund.

The [offline suite](../tests/test_isolation.py) uses synthetic policy objects and mocked control calls. The [live interruption drill](../tests/live_recovery.py) explicitly kills its own trusted supervisor during the last probe and checks recovery on the next run. See [local verification](SECURITY.md#local-verification). The GitHub workflow invokes only four named offline modules with read-only repository permissions, disabled credential persistence and no live profile access. Repository test code still requires review before it is trusted. Keep candidate artifacts outside the import path.
