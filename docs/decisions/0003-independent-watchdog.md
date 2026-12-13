# ADR 0003 · Separate deadline authority and guest cgroup teardown

Accepted for reviewed diagnostics only in [PR #4](https://github.com/ryancburke/evolve/pull/4). Scope remains the reviewed Phase 2A worker commands.

## Decision

An independent host session owns one fixed diagnostic container and an exclusive cgroup subtree in the disposable VM. It arms before the supervisor can attach. A closed pipe or elapsed guard deadline triggers the same teardown as completion. SSH provides a guest kernel termination path while the Docker API is stalled. Removal requires the original daemon and explicit checks. A persistent marker prevents dispatch when teardown is uncertain. Only the supervisor owns experiment accounting.

## Trade-offs

An in-process timer dies with the supervisor. A Docker-only reaper cannot act during daemon unavailability. Automatic VM destruction would complicate ownership checks and evidence retention. The selected guard adds privileged guest operations and depends on host scheduling, SSH and guest kernel integrity. It targets a single trusted configuration and does not address whole-host failure. Preserve any incomplete reservations and dispose of a quarantined VM under operator supervision.

## Review boundary

Tighter parent cgroups give bounded pressure evidence without new worker commands. They do not qualify ordinary-limit workloads. Revisit before any expansion, using the [recorded limitations](../SECURITY.md#remaining-gates). No candidate interface is authorised.
