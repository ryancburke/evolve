# ADR 0007 · Require independent VM termination before candidate trials

Merged for offline work in [PR #9](https://github.com/ryancburke/evolve/pull/9#pullrequestreview-6328641986). [ADR 0008](0008-vm-lifecycle.md) evaluates the installed management path. The only approved guest commands remain the finite [ADR 0002](0002-fixed-isolation-probes.md) diagnostics. Nothing enables candidate execution.

## Assessment before implementation

| Disposition | Scope |
| --- | --- |
| Reuse | [ADR 0001](0001-initial-architecture.md) single controller, exact oracle, synthetic generator and sequential ledger. Retain the [ADR 0003](0003-independent-watchdog.md) guest cgroup kill and teardown checks for fixed probes. Reuse paired analysis arithmetic and [ADR 0006](0006-protected-decisions.md) per-dimension checks. |
| Require fresh evidence | Independent guard failure paths, policy drift, guest and image provenance, namespace and daemon restrictions, effective limits under ordinary load, timing and worst-case costs. The [ADR 0004](0004-host-calibration.md) host path has different transport and trust assumptions. |
| Change before execution | Place deadline enforcement and start/resume authority outside both the worker VM and the supervisor/SSH/daemon failure domain. Qualify an offline pinned Python runtime, a restricted data channel, external judgment and a private holdout owner. Reject launch if any is missing. |
| Defer | VM lifecycle automation, new images, commands, source parsing or submission, model APIs, search, shared memory, multi-agent machinery and performance claims. Preserve the [ADR 0005](0005-offline-proposal-lifecycle.md) denial. |

## Decision

Require a separately supervised, ownership-checked VM stop and a persistent prohibition on restart or resume until verified disposal. The current host guard survives loss of its parent. It still needs host scheduling, SSH and an intact guest kernel. A daemon retry loop cannot cover permanent daemon loss. A marker prevents subsequent launches but cannot stop running work. A second same-path watchdog or a longer timeout does not remove these dependencies.

Before any candidate, require a demonstrated outer deadline with an independent control path to the exact disposable VM. Bind a non-reusable VM identity and expiry before creation, forbid unattended restart, fence on missed heartbeat or loss of authority, verify power-off and absence of resumable state, and keep the accounting hold until the run is abandoned. Host suspension requires fail-closed resume control before guest execution can continue. If the platform cannot enforce that invariant, reject it for this pilot. A per-trial VM still needs the same termination evidence. No such mechanism has been demonstrated or implemented here.

## Narrow changes now

Harden the existing diagnostic handshake, quarantine on ambiguous supervision, require exact ownership at deletion, check policy identity and reconstruct bounded timing evidence. Do not start a VM to retest the old lifecycle. The original guest was discarded, its upstream authenticity is unresolved and the historical data can answer only diagnostic questions. See the [gate review](../FEASIBILITY.md).
