# ADR 0002 · Permit only fixed, finite guest diagnostics

Accepted for fixed Phase 2A diagnostics only on 2026-12-13. [ADR 0003](0003-independent-watchdog.md) revises lifecycle ownership for Phase 2B.

## Context

The earlier design assumes a source loader and an independent watchdog. The accounting ledger observes deadlines but cannot terminate processes. A Docker profile alone cannot establish whether Colima shares host directories. An unrestricted worker interface would exceed this phase.

## Decision

Use an explicitly provisioned disposable VM, a trusted host supervisor and a validated local image of existing guest utilities. Pin its single filesystem layer and empty image configuration, then launch by inspected immutable image ID. Import timestamps can change that ID. Verify live guest mounts separately from configuration. Require a pre-start inspection, fixed finite probes, bounded attached streams and post-removal verification. Preserve reservations after forced interruption.

## Alternatives and consequences

Sharing the default VM would expose unrelated workloads and make cleanup ambiguous. Pulling a general-purpose image requires external access and expands the available programs. Passing scripts or source to a worker introduces an execution interface before independent review. Instead, the suite is tied to one reviewed guest layout. Image, platform or runtime changes may require requalification.

Phase 2A had no independent watchdog. Finite probes and startup reconciliation are acceptable for this diagnostic study only. The operator owns VM provisioning and destruction. Further work requires separate approval. See [remaining gates](../SECURITY.md#remaining-gates).
