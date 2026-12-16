# Execution threat model

**Status — Phases 3A and 3B permit reviewed host benchmarks. Containers remain limited to fixed Phase 2A diagnostics. Candidate execution is blocked.** Never import, test, compile, install or run generated programs on the host. This includes debugging, replay, CI and code suggested by another agent.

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

Phase 2B reuses only the existing guest cat, touch and sleep utilities. The offline import also contains yes, which is never invoked. No shell, interpreter, compiler, host directory, source payload or user-specified program is supplied to the container.

These are historical instructions. The Phase 4C guard received offline review only. The [Phase 4D gate](#phase-4d-gate-review) blocks live qualification. Reproduce on an authorised ARM64 Mac with Colima 0.10.3, a trusted cached guest disk and an unused evolve-2a profile. Check the cache and profile inventory first. Use the locally measured cache entry under ~/Library/Caches/colima/caches/ named b0992ab88f5a3c0c436bbb3065c01466f20dc1dd0eb0a60299d410176f21a1c3. Before boot, verify its SHA-256 with shasum -a 256 against 1fc0354f4f99734ce3886628cc7af8b0437c1a1d391b126bd09cba0df35ee53f. This is a local pin, not a publisher signature. Stop if a download would be needed. Never repurpose an existing profile. The following commands describe the local setup used for this study.

```sh
colima start evolve-2a --runtime docker --cpus 4 --memory 6 --disk 12 --mount none --activate=false --ssh-agent=false --ssh-config=false --port-forwarder none --binfmt=false --kubernetes=false
colima ssh -p evolve-2a -- findmnt -rn -o TARGET,SOURCE,FSTYPE,OPTIONS,PROPAGATION
colima ssh -p evolve-2a -- dpkg-query -W coreutils libc6
colima ssh -p evolve-2a -- sha256sum /usr/bin/cat /usr/bin/touch /usr/bin/yes /usr/bin/sleep /lib/ld-linux-aarch64.so.1 /lib/aarch64-linux-gnu/libc.so.6
```

Compare the live inventory to [guest.mounts](../evolve/policy/guest.mounts) and binary hashes to [guest.sha256](../evolve/policy/guest.sha256) before importing. The cached Ubuntu 24.04.4 LTS ARM64 guest reported coreutils 9.4-3ubuntu6.2 and libc6:arm64 2.39-0ubuntu8.7. The dynamic loader and libc are the only libraries in the single-layer image. The tar command fixes entry order, timestamps and numeric ownership, dereferencing library links. The same import on two fresh VMs reproduced the Phase 2A layer b1e372438e833058e41e4d6416b411b725440348543505fbbf10ed030eb62740. Docker image IDs can vary with import time. Resolve the local tag only to inspect the layer and empty image configuration, then launch by the recorded immutable ID with pulling disabled.

The live recovery command is opt-in. It temporarily stops the dedicated guest's main Docker daemon process with SIGSTOP after scheduling an independent SIGCONT via systemd. The client also requests resume in a finally block. Never use a shared daemon. It exercises only the already reviewed sleep fixture. Stop on any failure and preserve the private evidence. Confirm the daemon is dedicated and empty. The guest provisioning command packages only existing binaries and libraries.

```sh
colima ssh -p evolve-2a -- sh -c 'cd / && tar --format=gnu --owner=0 --group=0 --mtime=@0 -chf - usr/bin/cat usr/bin/touch usr/bin/yes usr/bin/sleep lib/ld-linux-aarch64.so.1 lib/aarch64-linux-gnu/libc.so.6 | docker import - evolve-probes:local'
python3.12 -E -S -B -m evolve.isolation
python3.12 -E -S -B -m tests.live_recovery
```

Review each private runs/ directory, including the intentionally interrupted ledgers. Rebuild the [bounded report](evidence/phase-2b.json) from trusted local evidence with the full run ID followed by the four drill IDs. For the recorded study the command is

```sh
python3.12 -E -S -B -m evolve.report 1797178802896819000 1797178866512266000 1797178871223384000 1797178876414142000 1797178881759886000
```

For a new study replace the numeric IDs with those in runs/ and the drill output. The private ledgers and logs are required for exact replay. The committed summary omits raw machine identifiers and cannot independently authenticate the private records. Do not feed untrusted SQLite or JSON files to the reporter.

Verify no remaining containers and destroy only the disposable profile with `colima delete evolve-2a --data` after confirming ownership. Repeat provisioning for a new study. A changed layer digest requires independent review. Never substitute a different image to bypass a rejection.

## Target observations · 2026-12-13

Historical Phase 2A observations follow. The Phase 2B watchdog replaces restart-based cleanup.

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

## Phase 2B results

The [independent review of PR #3](https://github.com/ryancburke/evolve/pull/3) covered the fixed worker definitions at 47c879c. Their source block matches that commit byte for byte. The canonical argument digest in the report is enforced before use. The three pressure cases reuse existing argument vectors. New host supervision, reporting and fault injection are submitted for independent review here. No new worker programs were run.

| Boundary | Check and observation | Limit of evidence |
| --- | --- | --- |
| Guest shares | Exact Colima and home-normalised Lima configuration hashes. Compare every guest target, source, type, option and propagation entry including stacked mounts. Only autofs descriptor and pipe numbers vary. No host share was present. | Internal guest mounts are shared within Linux. The read-only provisioning ISO and virtual disks remain trusted. No defence against a compromised guest. |
| Control path | Host socket owner, mode 0600, device and inode. Guest socket 0660 root:docker. Matched daemon ID, kernel, cgroup driver, runtime, version and TCP listener owners. Only sshd and dnsmasq observed. | Same-host-UID clients and guest docker group members can control Docker. Colima forwards Docker and containerd sockets to the host. The VM has networking. |
| Worker mounts | Compare [mountinfo policy](../evolve/policy/worker.mounts) including read-only root, propagation fields, pinned runtime file paths and /dev/null masks. No shared worker mount fields. Successful root write denial. | /proc, /dev, /dev/pts and /dev/mqueue have writable flags. Device tmpfs is 64 MiB. Mount flags alone cannot establish every write permission. |
| Process | All five capability masks zero, UID/GID and only group 65534, namespace PID 1, NoNewPrivs and one active filter. Guest namespace comparison during the stall showed private mount, PID, network, IPC, UTS and cgroup namespaces. | User namespace shared with the guest. The process self-report is trusted only for reviewed fixtures. |
| Syscalls | Deny by default. Removed ioctl and dup from the Phase 2A list. Exact inspect comparison plus active filter check. Socket creation, cloning, tracing, BPF and mount operations are outside the list. | execve is required for initial runtime launch. openat, openat2, file mutations and executable mappings remain possible within OS permissions. No hostile syscall testing or independent filter attestation. |
| Resource pressure | A dedicated parent cgroup throttled six CPU periods at 1000 µs per 500000 µs, recorded 35 max events and one local OOM kill at 65536 bytes, and rejected a fork with pids.max zero. The kernel journal matched the full child ID. | Tests constrained startup. CPU client reached its two-second deadline. Memory and PID tests denied startup. They do not prove saturation behaviour of a running program at the ordinary limits. |
| Deadline and output | Both 8192-byte streams overflowed independently. The three-second sleep exited 137. During supervisor stall the 700 ms watchdog triggered at 700.47 ms and verified removal by 2.17 s. | Trigger time, kill delivery and cleanup completion are different. No real-time guarantee. |
| Recovery | Separate SIGKILL, SIGINT, stalled supervisor and paused daemon drills verified removal and empty inventory. During the daemon pause the watchdog triggered at 704.73 ms and verified removal by 4.16 s after recovery. | Transient daemon unavailability was live. Persistent loss and identity replacement were simulated offline. |

## Remaining gates

Stop on a failed preflight, unknown counter, uncertain cleanup or profile fence. Do not clear the fence by hand, reuse the VM or refund an interrupted reservation. Preserve evidence, inspect the dedicated VM through a trusted channel, then dispose of it. Review and requalify a fresh profile before further diagnostic work.

A simultaneous watchdog or host failure, loss of the SSH channel, storage rollback, guest compromise, a malicious same-UID client and permanent daemon replacement remain outside the demonstrated guarantees. Policy sampling cannot exclude races. Disk exhaustion was not attempted because the approved diagnostics have no bounded bulk-write fixture. Read-only root and no daemon logs do not prove disk-pressure enforcement. No signed upstream chain was available for the cached disk. Independent review must address these gaps, writable pseudo-filesystems, syscall scope, user namespaces, ordinary-limit pressure and the separate future evaluator protocol. The gate remains closed for untrusted execution. The [PR #4 review](https://github.com/ryancburke/evolve/pull/4) accepted diagnostic hardening only. The [Phase 4C review](#phase-4c-gate-review) adds offline EOF, unexpected output and wait-failure tests. Live requalification is outstanding.

## Trusted host measurement in Phases 3A and 3B

[ADR 0004](decisions/0004-host-calibration.md) permits local execution of the two reviewed Phase 1A histogram methods, their redundant repetition and a fixed empty protocol response. Only synthetic byte inputs are allowed. The local process is trusted and has normal host privileges. Pipe framing, fixed method selection and timeouts provide measurement hygiene only. Do not supply external implementations or add a source loader. No Colima profile, policy or command is changed. The host alarm cannot guarantee termination under machine suspension or an uninterruptible operation. Keep external files and candidate artifacts outside the import path.

[Phase 3B](REPLICATION_PROTOCOL.md) reuses the unchanged Counter and double-Counter commands on synthetic data. The controller checks hashes against the Phase 3A archive before collecting. Source hashes detect accidental changes within a trusted checkout. They cannot establish trust in a modified checkout. Local study identifiers are exhausted. Offline statistical replay requires neither workers nor Colima. No new isolation command, arbitrary input implementation or untrusted execution is approved.

## Phase 4 security checklist

**CLOSED.** [Phase 4A](OPTIMISATION.md) has no candidate input channel. Its immutable source bytes are public hand cases. Recognition leads to an unconditional denial. The checklist below is for a future, separately authorised security review. No item is satisfied by replaying the simulation. The [Phase 2B observations](#phase-2b-results) apply to the pinned benign utilities only.

- [ ] **Controller and proposer.** Human reviewers approve the threat model, controller revision, offline model provenance, exact public prompt and budget policy. Separate tool-free inference from the judge, ledger, private seeds, credentials and daemon. Treat response bytes, parser input, diagnostics and archive rendering as hostile. Enforce size, depth, time and output bounds before processing. Reject ambiguous fields. No dynamic imports, unsafe deserialisation, code in logs or source-derived paths or flags.
- [ ] **VM and daemon.** Establish trusted upstream provenance for the guest disk, runtime, libraries and digest-pinned image. Recheck effective host and guest mount inventories, targets, propagation and options, with no shares or forwarding of files, agents or credentials. Address same-UID socket access and guest Docker group privileges. Isolate VM egress and management endpoints. Worker network isolation alone leaves the current VM networked.
- [ ] **Worker.** Independently verify requested and effective policy before dispatch and detect runtime drift. Require non-root private namespaces including user isolation, zero capabilities, no privilege escalation, read-only root, no devices or writable persistence, no network or daemon socket, fixed clean environment and bounded pipes only. Resolve writable pseudo-filesystems, executable mappings and the exact syscall allowance for the real runtime. Keep supervision outside the worker. Static checks cannot prove containment.
- [ ] **Enforcement.** Demonstrate ordinary-limit CPU, memory, swap, PID, disk, stream and deadline enforcement under separately reviewed bounded benign fixtures. Include setup, blocked input writes, timeouts and teardown. Startup pressure under tighter limits is insufficient. Verify exact frame lengths, independent oracle checks, no forged clock credit and no leakage of synthetic canaries into output or feedback. Review finalist source for shortcuts and API compliance.
- [ ] **Failure containment.** Drill guard EOF, unexpected output, wait failure, invalid task, cancellation, supervisor loss, simultaneous watchdog/SSH loss, daemon loss or replacement and host suspension. Verify independent VM fencing or disposal when guest termination cannot be established. Require the original daemon identity, exact ID removal, empty inventory and absent cgroup for routine cleanup. On uncertainty stop all dispatch, quarantine the VM, retain incomplete holds and invalidate affected results. Never infer cleanup from a missing response or manually clear a marker to continue. Require operator-led investigation and verified disposal before requalification.
- [ ] **Release decision.** Independently review the evidence for the exact host, guest, worker, policy, protocol and controller. Obtain explicit human security approval before any untrusted execution. Reopen review on drift. Requalify transport, calibration and statistical sensitivity at the intended service boundary under a separate preregistration. Security approval alone cannot validate a performance claim.

## Phase 4B · Offline evidence only

The [decision controls](DECISIONS.md) use digest labels for invented observations. Neither a recognised label nor a valid lock can authorise execution. The Phase 4A gate remains unchanged. Tests check allowlisted projection with sentinel fields, rejection of altered public values, bounded transcript verification, missing settlement and substitution. No secrets or real held-out inputs are used.

- [ ] Before any live integration independently review private input separation, feedback projection, source and manifest commitments, authenticated custody and release after verified teardown. Repeat leakage tests at the actual interface.
- [ ] Establish enforceable startup, watchdog, teardown, inference and settlement bounds. Stop on uncertainty. The offline feasibility calculation grants no runtime authority. All [existing security gates](#phase-4-security-checklist) remain open review items.

## Phase 4C gate review

**Closed for all generated or otherwise untrusted execution.** [ADR 0007](decisions/0007-evaluator-qualification.md) requires a verified VM-level fallback. The [cost and enforcement audit](FEASIBILITY.md) describes the raw references, configured limits, observations and confidence boundaries. Historical entries above are retained as observations of the earlier implementation. No live qualification of the changes below was performed.

### Diagnostic hardening

- Preflight pins the existing host policy, exact syscall filter and task mapping alongside the approved command digest. Reject either profile marker, including dangling links. These hashes detect drift relative to trusted code only. Future environment checks require three unique, approved names in NUL-terminated entries. Retain the checked names only and suppress the probe's raw output and diagnostic text.
- The guard binds the task, PID and exact container ID in phase-2b.pending. The supervisor requires a 64-byte lowercase hexadecimal readiness frame followed by EOF, matching marker and live guard before attaching. EOF on the separate completion channel means supervisor loss. An invalid completion message fails closed. The guard checks the expected ID again at deletion, after inventory and label lookups.
- The surviving supervisor checks guard exit, absence of markers, one matching removal with empty inventory and the final ID-bound receipt. A verified cancellation can settle without credit. Trial exceptions including malformed readiness, missing receipt and guard wait failure leave the reservation held and create a separate phase-4c.uncertain marker. The guard cannot clear that marker. Keep it through investigation. Never delete either marker to resume. Dispose of the identified profile under operator control, verify disposal and requalify a fresh profile.
- These checks assume trusted host files and processes. A guard can die just after a liveness check. Failed storage, simultaneous process loss, profile rollback, same-UID modification or VM suspension can defeat local evidence. A quarantine file cannot stop running tasks. Deadline trigger, guest termination and verified disposal are different observations.

### Evidence required for a real candidate

Each row is a separate gate. A yes in the last column blocks this project's first generated-code trial. No test result changes approval automatically.

| Requirement | Available evidence | Missing evidence and risk | Required remediation | Blocks |
| --- | --- | --- | --- | --- |
| Independent deadlines and recovery | Historical sleep exit 137 after lost supervisor, cancellation, stall and temporary daemon pause. New negative cases offline only | Guard plus SSH failure, permanent daemon loss or replacement, unexpected VM shutdown, host or VM suspension could leave work alive or restart it. Losing the VM is not proof of disposal | Prove independent owner-bound VM stop, no restart or unsafe resume, confirmed power-off and loss-of-control handling. Bound all abort paths with separate fault drills | Yes |
| Teardown and accounting | Original guard verified cgroup population, removal and inventory. Local tests reject conflicting IDs, EOF and uncertain settlement | Stale IDs, delayed starts and guard or controller races may invalidate cleanup. No independent proof after a guest compromise | Repeat on the exact stack with external inventory and disposal evidence. Quarantine, preserve incomplete holds and invalidate on any uncertainty | Yes |
| Guest, runtime and image provenance | Local VM disk pin, Ubuntu 24.04.4 ARM64, kernel 6.8.0-117-generic, Docker 29.5.2, runc name, cgroup v2, offline utilities and library hashes, repeated identical layer | No authenticated upstream chain for cached disk or runtime, incomplete runtime component inventory, no qualified Python image. A compromised base can forge guest reports | Verify publisher signatures against trusted keys, record runtime and OS component versions and signed materials, independently rebuild and compare a minimal offline image and immutable digests before any runtime expansion | Yes |
| Mounts and storage | Recorded empty share configuration and exact guest mount sources, targets, options and propagation. Worker overlay read-only and root write denied | Writable flags on /proc, /dev, /dev/pts and /dev/mqueue. Races after sampling, ordinary disk saturation and writable persistence untested | Inspect effective runtime mounts externally, reject drift and host shares, minimise or mask writable paths, verify bounded storage and disposal with approved fixtures | Yes |
| Control access, network and secrets | Owner-only host socket, guest root:docker socket, no worker bind, missing worker socket path, only loopback seen. Historical environment check passed | VM networked. Forwarded Docker/containerd endpoints, same host UID and guest docker group remain trusted. No verified egress denial or secret canary tests. Environment payload intentionally absent from archive | Segregate management identity, remove worker routes to host, guest services and credentials, block guest egress, verify synthetic canaries and channel restrictions from outside worker | Yes |
| Privileges and syscalls | UID/GID 65534, zero capabilities, NoNewPrivs, filter active, private mount, PID, network, IPC, UTS and cgroup namespaces observed | Shared guest user namespace. Policy permits launch, file and memory operations. Worker self-reports do not establish hostile-code safety | Demonstrate user mapping and separation, external privilege checks and independently reviewed minimal syscall policy for exact runtime. Requalify after drift | Yes |
| Resource control | Configured CPU, memory, swap and PID limits, constrained-startup pressure evidence, output cutoffs and deadlines | No ordinary-limit running-worker saturation, disk, blocked duplex I/O, full failure envelope or live handshake evidence | Validate bounded benign pressure and malformed channel controls with independent outer limits and teardown proof. No new commands authorised here | Yes |
| Host judgment and information separation | Host oracle, synthetic fixtures, no real source intake, fixed feedback tests and immutable mock locks | A hostile wrapper can precompute or forge replies, retain served inputs or leak through errors. No approved guest framing or private-input release path | Separately review the [protocol](ARCHITECTURE.md#proposed-isolated-histogram-protocol), source custody, API review, hostile framing tests, precommitment, canaries and separate sealed storage | Yes |
| Budget and authorisation | Single-reservation ledger and pure projection. First attempt exceeds the cap | Unbounded provisioning, inference and fault recovery could strand a run without confirmation or cleanup. No operator approval for candidate execution | Demonstrate worst-case fit in all dimensions including teardown. Require explicit human approval for exact VM, worker, policy, model and experiment manifest | Yes |
| Performance inference | Trusted host-only studies show workload dependence | No isolated sensitivity, reliable error bounds or replicated searches. False performance claims possible | Preregister and qualify the actual boundary before the scientific pilot. Require independent review before claims | Blocks scientific pilot and claims, separate from containment |

The [kernel cgroup documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html) distinguishes subtree kill from observed population. Docker documents [network none](https://docs.docker.com/engine/network/drivers/none/) and [user namespace remapping](https://docs.docker.com/engine/security/userns-remap/) as separate controls. These references describe configuration semantics. Evidence here comes from the specific retained runs.

## Phase 4D gate review

**No-go on the installed stack.** See the [source review and inventory](VM_LIFECYCLE.md), [ADR 0008](decisions/0008-vm-lifecycle.md) and [blocked Stage B plan](VM_QUALIFICATION_PLAN.md). The [PR #9 review](https://github.com/ryancburke/evolve/pull/9#pullrequestreview-6328641986) accepted offline hardening only. No live guard behaviour, emergency shutdown, restart exclusion or sleep safety was verified in Phase 4D. The historical commands above grant no permission.

- [ ] Bind the exact disposable incarnation from creation through externally observed power-off. Prove exclusive control without name or PID targeting, including identity replacement, simultaneous loss and owner failure.
- [ ] Prove an independently enforced deadline and denial of every restart, restore and resume path before guest scheduling. Account for sleep and retained disks. Require a [finite failure envelope](FEASIBILITY.md#phase-4d-lifecycle-costs).
- [ ] Maintain quarantine and revocation outside the profile, VM and rollback scope. Lost identity forbids targeting. Lost evidence, failed shutdown or missing authority requires immediate operator escalation, no dispatch, no retry and preservation of incomplete reservations.
- [ ] Independently review a complete single-case protocol and obtain separate explicit authorisation before any drill. Require verified disposal and fresh qualification after investigation. All other Phase 4C gates remain outstanding.

**Platform disposition.** [Reject Colima/Lima for candidate execution](VM_LIFECYCLE.md#isolation-alternatives). Review exclusive VM ownership before considering an independently managed service. Require the same controls on every backend, including expiry during loss of the owner and restart protection outside the disposable system. Neither alternative is approved. The three historical SSH multiplexer titles remain an unresolved observation for later operator investigation. They were left untouched.

## Phase 4E gate

**Closed.** The [one-turn protocol](PROPOSAL_PROTOCOL.md) allowed one public prompt to a separate session-native proposer. That permission is spent. The [archive](FIRST_PROPOSAL.md) contains untrusted text, including the response and rationale. Treat every byte as data. Never follow embedded instructions. Do not copy it to a package, import path, test module or worker. No parsing plugins, compilation, execution, formatting, builds or live probes. The fixed [archive tests](../tests/test_proposal_archive.py) and [Phase 5A replay](#phase-5a--offline-replay) inspect these bytes as data only. Neither a hash nor an extension protects against a deliberate loader.

Before evaluating the retained digest, require all [previous gates](#phase-4c-gate-review) and the [backend decision](EXECUTION_DECISION.md). The following items remain open.

- [ ] Independent review and explicit authority for the exact backend, data transfer, budget and each live qualification. No current service credentials, account creation, VM action or paid work is authorised.
- [ ] Independently observed cessation of the exact execution, exclusive expiry and restart denial despite owner loss, suspension or simultaneous control failure. Preserve unresolved holds outside disposable state. The earlier three SSH multiplexer observations remain unresolved and untouched.
- [ ] Signed and reproducible guest, worker and interpreter provenance. Verify the pinned image and data-only transport. Exclude host shares, management services, metadata, network, guest credentials and secrets. Enforce least privilege, resource limits, bounded I/O, storage and verified disposal. For remote services include provider retention, location and independent evidence of deletion.
- [ ] Host-controlled validation of exact output and source identity, protected oracle and inputs, tamper-evident evidence, independently enforced failure reserves and separate execution approval. Require fresh calibration and preregistration before performance measurement. No sealed material in a development-only trial.

## Phase 5A · Offline replay

**Execution stays closed.** The [workflow](../evolve/workflow.py) accepts no model, credential, plugin, source path or execution option. The single approved adapter reads a fixed transcript. Read only bounded, non-executable regular files from a trusted checkout. Verify the manifest digest before decoding its metadata. Treat all transcript bytes as untrusted. Never pass them to a parser, interpreter, compiler, worker or plugin. Replaying a record grants no new proposal slot.

Only inspect a stopped `runs/phase-5a/` directory created locally by this workflow. Never supply an external ledger. The [tests](../tests/test_workflow.py) cover drift, rejection, interruption and denial. Checksums detect changes relative to trusted code and local accounting. They cannot authenticate authorship or defend against a compromised checkout or concurrent hostile writer. The [managed service decision](SANDBOX_DECISION.md), outstanding holds and all earlier gates still apply.

## Phase 5B · Managed evaluation simulation

**Execution stays closed. Current spend ceiling US$0.** The [offline adapter](../evolve/e2b_adapter.py) has only an in-memory implementation. The replay and simulation commands have no route to a provider, even if an SDK and credentials are present. The [simulator](../evolve/e2b_fixture.py) supplies synthetic lifecycle and timing evidence and calls the reviewed Counter fixture. The Phase 4E source never enters the harness. Preserve the existing proposal, host and quarantine restrictions.

[ADR 0009](decisions/0009-managed-evaluation.md) proposes a narrower trust assumption **for review**. Assume hostile Python and trust a reviewed managed provider's hypervisor, clock, isolation, expiry and control plane for a single public-data pilot. Accept residual provider error, timing noise, visibility of transferred public data and incomplete insight into physical deletion. Provider or controller compromise is outside this pilot. Retain the following requirements even if the change is accepted.

- **Developer and data.** No local execution, synced directories, host mounts, secrets, controller keys, shared volumes, identity tokens, public listeners, external egress, evaluator internals or holdout material. Use a fresh private instance and an allowlisted transfer only. Check template and guest defaults. No alternate source, plugin, shell input or controller endpoint from a reply.
- **Integrity.** Keep expected answers, verdicts, pairing, clocks, feedback and ledger on the controller. A digest echo cannot authenticate a running implementation. A candidate can interfere with a Python observer sharing its interpreter. Require independent source and staging verification plus a protected means of observing pre-encoding types, freshness and exceptions. Missing evidence means unverified and no candidate timing.
- **Containment and costs.** Require immutable runtime provenance, an unprivileged worker and effective [worker and channel limits](FIRST_EVALUATION.md). The VM allocation alone does not establish these. Enforce an external expiry, bounded reads, writes and output before allocation, fixed spend and one durable reservation. Preserve the hold on identity loss, interrupted control, unexpected revival, ambiguous termination or unreconciled costs. Block further live dispatch pending operator investigation.

### One benign smoke test proposed only

Rehearse with `python3.12 -E -S -B -m evolve.workflow smoke-e2b --simulate`. The original `evolve.workflow` live option still refuses with exit 2. Phase 5C uses a [separate marker-only entry point](E2B_SMOKE.md). Before any live action require all of the following.

- [ ] Independent acceptance of the managed threat model and of the specific SDK, dependencies, template and smoke-only code. Record an explicit, single-use operator approval binding **E2B, exact account/workspace/project, region, template ID and build, permitted transfer and US$0.01 maximum gross spend**. Any missing or changed field blocks creation.
- [ ] Transfer only the fixed command arguments, configuration, random one-time request key and necessary service metadata. Use a dedicated controller credential solely to authenticate the provider connection. No guest secrets, files, stdin, source or public test data. Approve retention and location. Verify the existing project has no competing use, unbounded overage, extra build/subscription costs or automatic top-ups. Require a demonstrated gross bound including failures. A monthly alert, credits or a price estimate alone is insufficient.
- [ ] Reserve one launch and 30 s including cleanup. Create exactly one fresh instance with the [reviewed policy](decisions/0009-managed-evaluation.md), 1 vCPU, 512 MiB, 10 s kill expiry, no resume, internet, public access or mounts. No retries or timeout extension. Match instance ID, template, size, expiry, network and lifecycle before running anything. Stop if unavailable or uncertain.
- [ ] As `user` execute exactly `["/usr/bin/printf", "%s\\n", "evolve-smoke-v1"]` by direct argv with a 2 s stream limit. Require exactly `evolve-smoke-v1` then LF, clean EOF, exit 0 and no stderr or PTY. Bound allocations and apply the outer controller deadline independently. Always request cleanup for a known owned ID. Never retarget from conflicting information.
- [ ] Save redacted requests and observed settings, ID, start, expiry, output check, elapsed times, kill acknowledgement, absence, provider lifecycle events and usage reconciliation. Fail on any deviation. After client loss rely on server expiry and reconcile manually without resubmitting. A normal smoke cannot demonstrate loss behaviour, hostile containment or timing quality. Require separate approval of benign qualification and then of the [exact candidate study](FIRST_EVALUATION.md).

## Phase 5C · Marker binding

**Closed for live use.** The [operator checklist](E2B_SMOKE.md) describes the separate command for a future approved test. The [binding](../evolve/e2b_smoke.py) verifies the plan hash, project key fingerprint and pinned SDK, then checks the private template before creation. Only a fixed direct `printf` can be sent. It never accepts a path to candidate code, an input payload or a user-selected endpoint. A trusted operator must verify the supporting review and spending evidence. Neither the file hash nor a mock can establish that authority.

The controller compares reported allocation, lease, domain, template ID, guest agent, network settings and mounts to policy. Missing essential readback or configuration drift blocks the command. No roles, secrets, volumes or guest environment variables are requested. The project still needs evidence of effective DNS, IPv6 and metadata isolation, guest defaults, private services, template provenance and bounded SDK allocations. The approved output shape caps accepted text after SDK decoding. No hostile workload is permitted.

An exclusive directory prevents competing dispatch in this checkout. Controller deadlines bound local waits and cannot cancel an in-flight request. Loss of control may leave a running instance until provider expiry. A missing or disputed ID forbids guessing a target. Preserve all records, retain the unresolved budget and follow [recovery](E2B_SMOKE.md#recovery). No change to the 1,800 s research ceiling or the [original experiment protocol](FIRST_EVALUATION.md).
