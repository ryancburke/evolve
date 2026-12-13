# Execution threat model

**Status — proposed controls only. Candidate execution is blocked.** Never import, test, compile, install or run generated programs on the host. This includes debugging, replay, CI and code suggested by another agent.

## Scope and trust

Protect the developer machine, credentials, other workloads, private inputs, evaluation integrity and finite resources. Assume arbitrary hostile model output, including misleading logs and protocol-compliant lies. Trust reviewed controller code, the operator, pinned runtime, VM boundary and host clock. A compromised controller or hypervisor exceeds this pilot's protection. No multi-tenant use or sensitive data.

Docker's [security overview](https://docs.docker.com/engine/security/) describes kernel and daemon risks. [Resource limits](https://docs.docker.com/engine/containers/resource_constraints/) require explicit configuration. [Network none](https://docs.docker.com/engine/network/drivers/none/) retains loopback. The [default seccomp policy](https://docs.docker.com/engine/security/seccomp/) filters system calls. These documented behaviours do not verify a local Colima installation.

## Proposed controls

| Threat | Required control |
| --- | --- |
| Escape or lateral access | Dedicated disposable Colima VM with no host shares, forwarded agents, other workloads or accessible management services. Preload a reviewed digest-pinned minimal image. No candidate builds, pulls or package installs. Only the trusted launcher controls the daemon. |
| Privilege escalation | Fresh non-root worker, drop all capabilities, no new privileges, private namespaces, no privileged mode, host devices or daemon socket. Require a reviewed seccomp allowlist and verify effective enforcement. Deny network socket creation, tracing and unnecessary process creation. |
| Exfiltration | No network, ports, credentials, inherited environment, cloud metadata access, host paths or persistent volumes. Use fixed environment values and pipes only. No external model calls in the pilot. |
| Tampering | Read-only root, disable bytecode writes, no writable working directory. Remove or bound writable runtime mounts including shared memory. Keep expected answers, seeds, controller and archive outside. No worker-controlled paths, commands or runtime flags. |
| Resource exhaustion | Enforce [design limits](DESIGN.md) on CPU, memory, swap, PIDs and wall time. Bound VM disk and daemon logs. Cap stderr at 8 KiB per trial and stdout at the exact protocol allowance. Drain streams concurrently and kill on excess. |
| Forgery or prompt injection | Parse fixed-size data only. Escape diagnostics for display. Never evaluate output or use unsafe deserialisation. Pass only controller-generated feedback to the model. Check answers externally and inspect finalist source for shortcuts, caching or worker manipulation. |
| Persistence after failure | Independent watchdog kills and removes the entire container on deadline, cancellation or controller loss. Reconcile labelled resources at startup. Verify removal before reuse and destroy the dedicated VM after the run. |

## Gate before any generated execution

1. Review the launcher and image provenance. Record image digest, policy hash, runtime versions and VM configuration. Confirm no shared host directories or secrets. Verify effective cgroup and namespace settings before passing source. Fail closed on unknown settings.
2. Use independently reviewed benign fixtures inside the isolated environment to check denied networking, absence of host mounts and secrets using synthetic canaries, read-only paths, privileges, CPU quota, memory and PID limits, output flooding and timeout handling. Verify watchdog cleanup after forced controller interruption.
3. Exercise invalid frames and forged timings. Confirm policy drift prevents launch, a failed cleanup blocks the next trial and no sealed data reaches prompts. Archive results for the exact configuration. Repeat after any relevant change.
4. Require explicit human security review of the evidence. If the boundary cannot be verified, keep execution disabled and evaluate stronger per-trial VM isolation.

Residual risks include kernel vulnerabilities, timing channels, shared-host interference and candidates recognising input distributions. A worker can subvert its own Python wrapper. Hidden inputs become visible when served. Do not equate exact outputs with proof of pure function behaviour.

On suspected compromise stop dispatch, isolate the VM, preserve bounded external evidence, invalidate affected runs and notify the operator. Revoke potentially exposed credentials and rebuild from trusted inputs before repeating all gates. Never replay a suspicious artifact on the host.

## Phase 1B review status

Every proposed control remains unverified on the target machine. No launcher, guest or container is used in this phase. The trusted fixture checks run locally on project code and synthetic data only. The crash test invokes a fixed trusted module with a temporary ledger path. Accounting detects overruns but cannot stop work. Never open external SQLite files as trusted ledgers.

For a future gate, treat the dedicated Colima VM as a second containment boundary around containers sharing its guest kernel. Configure an empty host mount list explicitly, including removal of any default home and temporary directory shares. Inspect effective guest mounts and each container mount independently. Reject unexpected shares even if read-only. Only the trusted host launcher may reach the dedicated daemon endpoint. Check the selected daemon identity, forwarding rules and effective socket permissions. No worker receives that endpoint.

Keep the trusted supervision wrapper outside the candidate process and its writable namespaces. It owns framing, deadlines and any guest accounting. The loader inside a worker can be compromised after loading code. Its type checks are advisory. Validate frames and counts independently on the host and withhold API compliance claims where source review cannot resolve ambiguity. Capture effective policy observations alongside the requested configuration and fail closed on missing evidence. Guest compromise invalidates guest measurements.
