# Phase 4E · One inert histogram proposal

**Result — `captured_inert`. An AI-generated source proposal, not a validated optimisation.** One request produced one text response. No feedback, retry, selection, candidate import, execution, timing or access to sealed data occurred. The sole attempt is spent.

## Observation

The [frozen protocol](PROPOSAL_PROTOCOL.md) asked for a CPython 3.12 replacement for the reviewed `Counter` function on byte-histogram/v1. The input is at most 1 MiB. The public objective covers three sizes and four distributions. The proposer saw the baseline, contract, public examples and constraints in the [exact prompt](../artifacts/phase-4e/prompt.txt). We supplied no measurements, oracle or private cases.

The [response](../artifacts/phase-4e/response.txt) proposes sampling the first 16 bytes to nominate a frequent value, counting that value across the full input, and taking a special path when its share reaches one eighth. It includes shortcuts for a single value and a possible second value. Otherwise it can remove the frequent value before accumulating counts in a list. The proposer expects bulk counting to help with dominant values and assumes the prefix can suggest one. It describes using full-input counts to decide shortcuts.

A misleading prefix, the extra scan and allocating a translated copy are reasons to measure the trade-off. No direction or magnitude of effect follows from reading the text. One turn cannot establish independence from training data, novelty, a search success rate or the value of feedback.

## Chain of custody

- [Preregistration commit](https://github.com/ryancburke/evolve/commit/e0642c3768ba0c15978f471f6db3785d1d72453a) preceded dispatch. The [manifest](../artifacts/phase-4e/manifest.json) binds the protocol, prompt, response and [source as text](../artifacts/phase-4e/source.txt). SHA-256 of the 802 source bytes including the last LF is `3d0c1824ec8c023aaeff6674637d1033695b21ef6f09c1c8511244654e7e746f`.
- One session-native proposer turn requested `gpt-6.3-astra` at `xhigh`, standard mode, with no inherited conversation. The controller recorded UTC immediately before the request and when it observed the answer, 15:06:44 and 15:07:30 on 2026-12-14. These timestamps include message handling. They do not measure inference latency.
- The retained bytes are the visible application messages transcribed from the session. The response was checked against the captured text and the source extracted by framing. No signed provider transcript or control over platform context was available. No tool use by the proposer was observed. This is a manually captured observation, separate from a tool-isolated autonomous run.
- Actual model tokens, reasoning consumption, server build, sampling settings and billed cost are unknown. No additional paid service or external model API was invoked. Zero evaluations and zero launches. No observed protocol deviations.
- The 1,010-byte reply and its source pass the [bounded checks](../tests/test_proposal_archive.py) for message integrity, ASCII framing, exact signature and body indentation. Visual inspection found no apparent conflict with the prompt restrictions. No syntax, safety, purity, output or performance verdict follows. Digests detect drift relative to trusted commitments and do not authenticate authorship.

Only the public contract and baseline, a one-use preregistration, exact bytes and the existing digest convention were needed. The simulation fixtures remain inert and the execution denial unchanged. The budget planner projects future work. The single-writer ledger cannot meter this session's hidden costs. No execution adapter or new accounting service was added.

## What would change the evidence

After independent qualification and fresh authorisation, check exact types, every count and rejected inputs against the trusted contract, including all public validation cases. Add cases with unrepresentative prefixes, lengths around 16, frequency immediately below and at one eighth, two distinct values with a uniform prefix, and several values sharing the prefix. Check repeated calls, mutation, peak memory and failures. Test baseline and candidate symmetrically. Stop on any mismatch or ambiguous result.

Only after correctness and boundary calibration, measure paired warm service times on fresh public inputs, by size and pattern and in aggregate. Report setup, transport, order, variation, resource use and all adverse outcomes. The [decision memo](EXECUTION_DECISION.md) separates this development evidence from a new preregistered confirmation experiment. No holdout is needed to review this observation.
