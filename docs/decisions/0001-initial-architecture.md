# ADR 0001 · Start with a local evaluator and one proposer

Conditionally approved 2026-12-13. Phases 1A and 1B merged. See [ADR 0002](0002-fixed-isolation-probes.md) for the Phase 2A exception for trusted diagnostics.

## Context

The research questions concern search quality under constraints. Introducing agent teams, multiple providers and persistent retrieval together would confound attribution. The most immediate uncertainty is whether a local judge can detect meaningful improvements while resisting invalid submissions.

## Decision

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

- What transport share permits useful sensitivity, and can guest CPU accounting resolve small batches?
- Can Colima enforce every required control on this machine? What evidence warrants moving to per-trial VMs?
- Which locally available model, runtime and licence fit the memory budget and permit reproducible reporting?
- Should a future numerical-library comparator become mandatory before broader claims? How much replication is affordable after calibration?
- What project licence and artifact retention policy best support independent reproduction?

Revisit after controls fail, before introducing another search policy or when the threat model changes. Record superseding decisions separately.

## Review amendments · 2026-12-13

- **Measurement.** Use host-observed warm service latency as primary. The [protocol](../EXPERIMENTS.md) separates guest CPU accounting, calibration and function-only claims. No performance evidence exists.
- **Symmetry and reserves.** Both arms validate in separate disposable launches before fresh paired workers receive identical warm-ups. Reserve 62 confirmation launches plus bounded overhead. Feasibility under the overall cap remains untested.
- **Trust.** Require the [isolation evidence](../SECURITY.md) for a dedicated guest without host shares. Keep daemon access and supervision outside workers. Encoded counts cannot establish original Python types. Review source and withhold acceptance if uncertain.
- **Scope.** The histogram tests correctness and archive integrity. Require separately justified numerical and graph tasks before generalising. Compare manual engineering under recorded budgets. Track promising development results separately from locked confirmations.
- **Phase 1A.** Use a fixed versioned JSON Lines plan and exact replay for public trusted fixtures. Defer crash recovery, search, timing and execution infrastructure. The target machine has no verified isolation controls on record.

## Phase 1B amendment · 2026-12-13

Use one standard-library SQLite ledger per trusted run for atomic event and head commits. This is a local file with one owner. A database service and concurrent scheduling remain deferred. Keep the immutable Phase 1A archive independent. Conservatively hold unresolved reservations and permit inspection only after interruption. Never repeat work automatically. See [accounting semantics](../DESIGN.md#phase-1b-accounting).
