# ADR 0001 · Start with a local evaluator and one proposer

Proposed 2026-12-13. Pending maintainer review.

## Context

The research questions concern search quality under constraints. Introducing agent teams, multiple providers and persistent retrieval together would confound attribution. The most immediate uncertainty is whether a local judge can detect meaningful improvements while resisting invalid submissions.

## Proposed decision

Use one sequential Python controller, immutable task definitions, disposable restricted workers in a dedicated VM and an append-only local experiment archive. Start with reviewed fixtures, then a single offline proposer for a bounded adaptive search. Measure externally and confirm one locked candidate on fresh inputs. See [architecture](../ARCHITECTURE.md) and [protocol](../EXPERIMENTS.md).

## Alternatives considered

| Alternative | Reason to defer or reject |
| --- | --- |
| Manual tuning only | Useful comparator, insufficient to test autonomous iteration |
| Adopt OpenEvolve immediately | Could save search engineering. First assess external judge integration, independent provenance and budget enforcement. |
| Multi-agent population with vector memory | Adds costs and leakage paths before a single-agent control exists |
| Host subprocess for candidate timing | Violates the required isolation boundary |
| Per-trial VM | Stronger separation may justify extra startup cost if a shared guest cannot be secured |
| Database and distributed queue | Revisit when concurrent writers or archive queries become a measured bottleneck |

## Consequences and open questions

The pilot sacrifices throughput and breadth for auditability. Transport costs can obscure small improvements. Archive replay can reproduce a calculation but cannot promise identical timings or model output.

- Does end-to-end batch latency match the intended research claim? If kernel time is essential, design a separately trusted measurement boundary.
- Can Colima enforce every required control on this machine? What evidence warrants moving to per-trial VMs?
- Which locally available model, runtime and licence fit the memory budget and permit reproducible reporting?
- Should a future numerical-library comparator become mandatory before broader claims? How much replication is affordable after calibration?
- What project licence and artifact retention policy best support independent reproduction?

Revisit after controls fail, before introducing another search policy or when the threat model changes. Record superseding decisions separately.

## Questions for independent review

These issues remain open. No protocol change is assumed.

- **Measurement symmetry.** The [protocol](../EXPERIMENTS.md) runs sealed checks in the first confirmation launches. Could that extra warm-up bias the first pair or expose checks to candidate state?
- **Evidence of API compliance.** The [worker protocol](../DESIGN.md) transmits counts, losing Python type information. What evidence should reviewers require if the candidate can interfere with the wrapper?
- **Budget feasibility.** Thirty confirmation pairs require 60 launches. At the full per-launch timeout those launches alone take ten minutes of the thirty-minute run. How should the controller reserve time for teardown and handle insufficient remaining time?
- **Memory study.** H5 asks when the first success occurs. A single locked confirmation reveals nothing about whether earlier unselected candidates would have passed. How should that outcome be defined before the later study?
