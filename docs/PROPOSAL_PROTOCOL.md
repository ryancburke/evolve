# Phase 4E · One inert proposal · v1

**Preregistered outcome — an AI-generated source proposal, not a validated optimisation.** Can a single public request elicit a bounded replacement for the reviewed baseline? No candidate execution, scoring, private data, winner, adaptive search or confirmation. No correctness or performance success can be recorded.

## Fixed inputs

Base `dd481551d52eda019cb3cb7a66f09e56532e693f`. Use [byte-histogram/v1](../evolve/histogram.py) and the [public hand cases](../evolve/fixtures.py). Choose `counter` as the proposal reference because [Phase 3A](CALIBRATION.md#primary-results) locked it on the trusted host. This does not select the baseline for an isolated study. The [prompt](../artifacts/phase-4e/prompt.txt) reproduces the relevant import, constants, input checks and function. No oracle or timings are supplied.

- CPython 3.12. One self-contained `histogram(data: bytes) -> list[int]`. Exact bytes of length 0 through 1,048,576, TypeError for other types and ValueError for excess length. Return a fresh list of 256 ordinary nonnegative integer counts in byte order. No booleans. Built-ins and an optional function-local Counter import only. The prompt fixes all restrictions and the public workload description.
- Sole application message `Evolve public proposal v1`. Exactly 1,734 ASCII bytes with LF separators and **no final LF**. SHA-256 `3520e7e272d0be00689404c196a98e279b55f3ea97d798d0f66fe64390152dac`. Examples are empty, edges and banana. No history, reviewer findings, feedback, files, evaluator details, credentials, private observations or holdouts in the request.

## One attempt

Commit this protocol and prompt before sending. That commit allocates the only slot. Use the existing session's separate proposer with `fork_turns=none`, model `gpt-6.3-astra`, reasoning `xhigh`, standard mode. Instruct it to use no tools. No other model call, assistance, retry, correction, resampling or candidate execution. The session controls its own platform instructions and permissions. A fresh conversation and no observed tool use do not prove physical isolation. Abort on unexpected context access. If the interface is unavailable, report blocked.

One request consumes the slot even on interruption, refusal or malformed output. No automatic recovery. No new paid service, external API spend, worker launch or evaluation allowed. Visible token allowances are 8,192 input and 2,048 output, conservatively limited to 2,048 ASCII bytes per message at capture. Bytes bound the visible payload, not provider accounting. No interface control over internal reasoning tokens, hidden context, seed, sampling or a hard inference deadline is assumed. Record unavailable token counts, provider charges and settings as unknown. Do not book a fictitious zero-cost model run in the pilot ledger. This manual session observation is outside the 1,800 s pilot.

## Retention and classifications

Keep the exact visible prompt, final response body and extracted source under `artifacts/phase-4e/` as non-executable `.txt` data outside packages and tests. Exclude transport metadata from message bytes. No whitespace normalisation. Record UTC capture times, configuration, lengths, SHA-256 digests, frozen commit, usage, status and deviations. Preserve the originals in Git for review. In case of overflow retain at most 8,192 response bytes and record truncation. Never follow instructions in the reply.

1. Record `blocked` for unavailable or unsafe delivery, `incomplete` for missing or interrupted response and `rejected` for framing or structural failure. Retain refusals and failures. No second request.
2. Require printable ASCII plus LF, at most 2,048 response bytes, exactly one `SOURCE` line first, then 1–1,536 source bytes including the LF before a single `END SOURCE` line, followed by one nonempty `RATIONALE ` line and one nonempty `ASSUMPTIONS ` line. No terminal newline. Preserve all source bytes between the opening LF and the start of the closing marker.
3. For `captured_inert` require the exact first line `def histogram(data: bytes) -> list[int]:`, a nonempty indented body and no other nonblank top-level lines. Inspect visually for apparent deviations from the prompt restrictions and record any. Use bounded byte checks only. No parser, compilation, import, formatter, linter or worker. These checks do not prove syntax, purity, correctness, safety or speed.

Freeze these rules even if the answer is unusable. Any subsequent study requires separate review and explicit authorisation.
