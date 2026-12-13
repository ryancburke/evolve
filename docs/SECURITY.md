# Execution threat model

**Status — fixed Phase 2A probes only. Candidate execution is blocked.** Never import, test, compile, install or run generated programs on the host. This includes debugging, replay, CI and code suggested by another agent.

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

## Historical Phase 1B review status

Every proposed control remains unverified on the target machine. No launcher, guest or container is used in this phase. The trusted fixture checks run locally on project code and synthetic data only. The crash test invokes a fixed trusted module with a temporary ledger path. Accounting detects overruns but cannot stop work. Never open external SQLite files as trusted ledgers.

For a future gate, treat the dedicated Colima VM as a second containment boundary around containers sharing its guest kernel. Configure an empty host mount list explicitly, including removal of any default home and temporary directory shares. Inspect effective guest mounts and each container mount independently. Reject unexpected shares even if read-only. Only the trusted host launcher may reach the dedicated daemon endpoint. Check the selected daemon identity, forwarding rules and effective socket permissions. No worker receives that endpoint.

Keep the trusted supervision wrapper outside the candidate process and its writable namespaces. It owns framing, deadlines and any guest accounting. The loader inside a worker can be compromised after loading code. Its type checks are advisory. Validate frames and counts independently on the host and withhold API compliance claims where source review cannot resolve ambiguity. Capture effective policy observations alongside the requested configuration and fail closed on missing evidence. Guest compromise invalidates guest measurements.

## Local verification

Phase 2A uses only the existing guest cat, touch and sleep utilities. The offline import also contains yes, which is never invoked. No shell, interpreter, compiler, host directory, source payload or user-specified program is supplied to the container.

Reproduce on an authorised ARM64 Mac with Colima 0.10.3, a trusted cached guest disk and an unused evolve-2a profile. Check the cache and profile inventory first. Stop if a download would be needed. Never repurpose an existing profile. The following commands describe the reviewed local setup.

```sh
colima start evolve-2a --runtime docker --cpus 4 --memory 6 --disk 12 --mount none --activate=false --ssh-agent=false --ssh-config=false --port-forwarder none --binfmt=false --kubernetes=false
colima ssh -p evolve-2a -- findmnt -rn -o FSTYPE,SOURCE
```

Inspect the live inventory for unexpected shares before importing. Confirm the daemon is dedicated and empty. The guest provisioning command packages only existing binaries and libraries.

```sh
colima ssh -p evolve-2a -- sh -c 'cd / && tar --format=gnu --owner=0 --group=0 --mtime=@0 -chf - usr/bin/cat usr/bin/touch usr/bin/yes usr/bin/sleep lib/ld-linux-aarch64.so.1 lib/aarch64-linux-gnu/libc.so.6 | docker import - evolve-probes:local'
python3.12 -E -S -B -m evolve.isolation
python3.12 -E -S -B -m tests.live_recovery
```

Review each private runs/ directory, including the intentionally interrupted ledger. Verify no remaining containers and destroy only the disposable profile with `colima delete evolve-2a --data` after confirming ownership. Repeat provisioning for a new study. A changed layer digest requires independent review. Never substitute a different image to bypass a rejection.

## Target observations · 2026-12-13

| Implemented check | Observed on this Mac with Docker server 29.5.2 |
| --- | --- |
| Dedicated profile, explicit mount suppression and guest filesystem allowlist | Colima serialised mounts as null. No host share appeared in the live guest inventory. The guest and owner-only mode 0600 Docker socket reported the same daemon ID. |
| No worker binds, volumes, forwarded credentials or daemon access | Empty Docker mount list, no Docker socket at the expected path, only PATH, HOME and HOSTNAME in the worker environment. Docker configuration came from an empty temporary directory. |
| Network none and custom deny-by-default syscall filter | Only loopback appeared. The filter excludes socket creation. No external connection attempted. |
| Non-root, dropped capabilities, no privilege escalation | All UID/GID fields 65534, all five capability masks zero, NoNewPrivs 1 and Seccomp 2. |
| Read-only root | Overlay mount read-only and touch returned a read-only filesystem error. Runtime pseudo-filesystems still had writable paths. |
| One CPU, 256 MiB, no swap, 16 PIDs | cgroup v2 reported cpu.max 100000 100000, memory.max 268435456, memory.swap.max 0 and pids.max 16. No destructive saturation tests. |
| Bounded streams and host timeout | Finite repeated reads and missing-file diagnostics exceeded the two independent 8192-byte caps. Sleep was still running at the deadline and was forcibly removed. |
| Cleanup and recovery | Empty daemon after each completed probe. Forced supervisor exit retained the final hold. Startup removed the stale fixture before a successful new suite. |

## Remaining gates

The observations are specific to one guest, kernel and runtime configuration. They do not authenticate the cached disk or prove absence of all channels. The host trusts Colima, the SSH control path and the daemon. Guest management sockets remain forwarded to the host. A process with the same host UID can reach the daemon. The guest itself has networking. Only the worker was network restricted.

The profile check recognises the tested configuration text and samples the live inventory before the suite. It cannot exclude mid-run changes. Independently audit mount targets, forwarding, writable runtime mounts, daemon access, image provenance and the syscall list. The filter allows initial program execution. It has not been reviewed for hostile workloads. Validate resource enforcement under controlled pressure, real cancellation, daemon loss and independent watchdog teardown before expanding scope. A failed cleanup requires inspection and disposal. No untrusted execution is authorised by passing these probes.
