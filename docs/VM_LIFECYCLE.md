# Phase 4D · Can the host fence this VM?

**No-go for the installed Colima/Lima control path.** A host-side force attempt exists. Neither safe targeting nor a bounded, independently observed stop with permanent denial of restart and resume is established. Do not exercise it on this Mac. [ADR 0008](decisions/0008-vm-lifecycle.md) records the decision. [Stage B](VM_QUALIFICATION_PLAN.md) is a blocked proposal.

| Decision | Evidence and consequence |
| --- | --- |
| Review Stage A | Source inspection, local inventory and deterministic fault histories only. No change to the live guard, ledger, profiles or execution permissions. |
| Continue benign work | Offline review and evidence replay only. Live drills require an independently reviewed, complete plan and separate explicit authorisation. |
| Use a generated or other untrusted worker | **No.** Even a qualified fence would leave the [other security gates](SECURITY.md#phase-4c-gate-review) open. |
| Run a pilot or claim a speedup | **No.** No finite failure bound or isolated calibration. The [cost shortfall](FEASIBILITY.md#phase-4d-lifecycle-costs) remains. |

## Read-only inventory · 2026-12-14 UTC

Reviewed from Evolve `46b9e21e46d135ff736729e15df31d1cd2825174`. macOS 15.4.1 (24E263), arm64. Homebrew symlinks, versions, `shasum -a 256` and `otool -L` identify the observed tools. These local hashes support drift detection. Source links below refer to release tags. No reproducible build comparison or upstream authenticity verification was performed.

| Local tool | SHA-256 |
| --- | --- |
| Colima 0.10.3 | `addb6ffdbc7932d0075c490ab5feb87e9e28874eb9226a63a7c06af16333bb4a` |
| limactl 2.3.1 | `8d0c75b5b7907cee13b81cf1a3918ef03d8e1fb3a8f5652ea7e7c956c0095ab4` |

- The dedicated `evolve-2a` and `_lima/colima-evolve-2a` directories were absent under `~/.colima`. No Evolve-named entry appeared directly under `_lima/_disks`. There is no owned target for this study. Missing directories cannot attest disposal.
- The unrelated default profile and its effective Lima configuration both selected `vz`, aarch64 and virtiofs. The installed limactl links Virtualization.framework. Both mode-0600 `ha.pid` and `vz.pid` contained the same current-user PID. A filtered role check matched `limactl hostagent` for that profile. The other limactl role was `usernet`. This supports an in-process VZ driver for the observed default. It does not identify the historical disposable guest or a future one.
- Two host process snapshots (UID, PID, parent PID and command name) showed one Apple Virtualization.VirtualMachine XPC process and the host agent under the same user, each parented by PID 1. No unique binding between them was established. Three SSH multiplexer titles still referenced the absent Evolve profile. Titles alone establish neither live connections nor independent guest liveness. Treat this namespace as unresolved. No connection, signal, cleanup or VM state change was attempted.
- No Lima/Evolve name matched files directly under the user and system LaunchAgents or system LaunchDaemons directories, or current-domain `launchctl list` labels outside the sandbox. The sandbox alone returned zero rows and was inconclusive. This limited check misses renamed jobs, other domains, login items, manual starts and future changes. The installed Colima Homebrew service recipe includes foreground start and a KeepAlive condition. Its presence does not imply registration.

## What the actual stop paths do

1. **Colima.** [The CLI](https://github.com/abiosoft/colima/blob/v0.10.3/cmd/stop.go) passes the force flag to [the application](https://github.com/abiosoft/colima/blob/v0.10.3/app/app.go#L178-L220). A running profile can go through runtime discovery and [Docker service shutdown](https://github.com/abiosoft/colima/blob/v0.10.3/environment/container/docker/docker.go#L111-L127) before [the Lima adapter](https://github.com/abiosoft/colima/blob/v0.10.3/environment/vm/lima/lima.go#L201-L234) reaches forced stop. Errors may be tolerated, but a blocked step can delay control. Colima stop preserves profile state for later start.
2. **Graceful Lima.** [Instance stop](https://github.com/lima-vm/lima/blob/v2.3.1/pkg/instance/stop.go) asks autostart management or signals the host agent, then waits for events and status. [The host agent](https://github.com/lima-vm/lima/blob/v2.3.1/pkg/hostagent/hostagent.go#L546-L571) calls the driver. [VZ stop](https://github.com/lima-vm/lima/blob/v2.3.1/pkg/driver/vz/vz_driver_darwin.go#L539-L586) requests guest shutdown, can fall back to SSH and waits up to 30 seconds in the state loop. It deliberately avoids the destructive VZ stop API. That loop supplies no end-to-end upper bound.
3. **Forced Lima.** [The command](https://github.com/lima-vm/lima/blob/v2.3.1/cmd/limactl/stop.go) inspects by name, calls [StopForcibly](https://github.com/lima-vm/lima/blob/v2.3.1/pkg/instance/stop.go) and reconciles networks. Host signals can bypass Docker, guest SSH, guest userspace, guest cgroups and both Evolve processes. The path still needs host scheduling, manager inspection, files and process authority. Signal errors can be logged without propagating a failure. Temporary files can be removed without waiting for VZ power-off. A zero exit or subsequent missing PID files is insufficient.
4. **Identity.** [Store inspection](https://github.com/lima-vm/lima/blob/v2.3.1/pkg/store/instance.go#L95-L127) queries a host-agent socket. [PID handling](https://github.com/lima-vm/lima/blob/v2.3.1/pkg/store/instance.go#L206-L287) screens prior boots and probes existence. The [VZ implementation](https://github.com/lima-vm/lima/blob/v2.3.1/pkg/driver/vz/vm_darwin.go#L156-L169) writes its own process ID. Two files therefore need not mean two authorities. Neither these checks nor matching owner, executable and birth time binds a later numeric signal atomically to the original object. A same-boot replacement, stale directory or race could affect another process. Never target a PID, process group, XPC service, profile name or socket as the fence.
5. **Restart and rollback.** [Lima autostart](https://github.com/lima-vm/lima/blob/v2.3.1/cmd/limactl/autostart.go) supports login, boot and restart after agent loss when configured. The keep-alive flag defaults on **when enabling**. [VZ snapshot methods](https://github.com/lima-vm/lima/blob/v2.3.1/pkg/driver/vz/vz_driver_darwin.go#L659-L673) return unimplemented in this tag. That says nothing about copied disks, restored profiles, host sleep or other launchers. Distinguish reboot from disk, restore of saved memory and ordinary wake. Each must be denied independently after revocation.

## Authority and failure domains

The [PR #4 review](https://github.com/ryancburke/evolve/pull/4#pullrequestreview-6320894597) accepted benign diagnostics only. [PR #9](https://github.com/ryancburke/evolve/pull/9#pullrequestreview-6328641986) accepted offline hardening and historical analysis only. Neither reviewer reproduced the live stack. The actual controls branch rather than forming one serial kill path.

```mermaid
flowchart TD
    C[Host supervisor and ledger] -->|pipe and readiness| W[Host guard]
    C -->|attach via forwarded socket| D[Guest Docker daemon]
    W -->|create, inspect and remove| D
    W --> M[Colima and Lima host management]
    M --> S[Guest SSH and privileged controls]
    S -->|subtree kill and counters| G[Guest cgroups]
    D --> G
    G --> R[Fixed worker]
    M --> V[VZ guest]
    F[Required external owner, absent] -. exclusive lifecycle control .-> V
```

| Dependency | Unavailable, stalled or suspended | Compromise or stale evidence |
| --- | --- | --- |
| Host controller and ledger | EOF or elapsed guard timer may cut work off. A crash can strand a reservation. Losing both processes leaves no existing external timer | A forged receipt or changed local database invalidates the run. The controller must lack direct future lifecycle or restart access |
| Separate host guard | Lost after readiness can leave work running. A surviving controller can quarantine but cannot guarantee termination | Same account, Docker authority and privileged SSH can defeat the sampled policy. Require a separate owner outside that account |
| Colima, Lima and host agent | Management may block before stop, or lose the VM reference. A missing agent gives no physical verdict | Name, PID files, forwarded endpoints and state may be replaced. Refuse control on mismatch. Protect the object outside the profile |
| Guest SSH and user space | Loss prevents cgroup writes, counter reads and final directory checks even if Docker answers | A compromised guest may report false state. Ignore guest assurances for VM termination |
| Docker and forwarded socket | Direct SSH subtree kill can still work. Permanent loss precludes daemon identity, inventory and removal proof | A replaced daemon or delayed create/start defeats removal evidence. Revoke all queued starts and dispose of the VM |
| Guest kernel and cgroups | A blocked kernel may never apply kill or clear population. A suspended VM may later continue | False counters or an escaped process invalidate guest-only containment. Require external VM stop |
| Worker | A hang, sleep or closed stream gives no exit proof. Bound the full lifecycle from outside | Never trust its clock, identity, output or success claim. Invalidate the result on any uncertainty |
| External owner, host OS and hypervisor | A dead owner, stalled scheduler, unavailable storage or sleep can suppress every local watchdog. Expiry must remain authoritative without them or qualification fails | Trust the isolated owner, observation path, OS and hypervisor. Their compromise is outside the guarantee. Stop qualification if suspected |

[The guard](../evolve/watchdog.py) arms **after** creation, before attach. It writes `cgroup.kill` via SSH, checks population, retries the original daemon identity up to five times and verifies exact removal. [The supervisor](../evolve/isolation.py) checks readiness, markers and receipt. Its profile lock, `phase-2b.pending` and `phase-4c.uncertain` are local dispatch barriers. A failed write, deleted profile, rollback or simultaneous crash can leave none. The [ledger](../evolve/accounting.py) retains an active reservation on interrupted recovery, but a fresh run directory can have a different ledger. No existing mechanism enforces cross-run quarantine or preempts the VM. Never clear a marker, replay a dispatch or refund unknown consumption.

## Smallest credible replacement to investigate

- One separately protected owner must create and retain the sole object capability for **one** disposable incarnation. Bind a random non-reused identity, host boot, owner, immutable manifest, storage generation and ledger reservation in a durable record outside profile and rollback scope. Record an absolute, non-renewable expiry, earlier worker cutoff and reserved shutdown/closure window before creation. Require exclusive, fail-closed start and resume control and independent expiry enforcement before granting any work. No attach by name on recovery. Deny queued starts at the authority itself.
- On lost heartbeat, expiry or uncertainty revoke dispatch and resume first. Stop the bound object from outside the guest. Independently observe stopped state for that incarnation, deny restart and restore, destroy its disposable state and retain a permanent retirement record. Loss of exclusive ownership means **no targeting**. Escalate to a separately controlled dedicated machine boundary or remain in quarantine. A dead or blocked owner must itself fail off within the bound. Another same-host polling process cannot establish this.
- [Apple's object-scoped stop](https://developer.apple.com/documentation/virtualization/vzvirtualmachine/stop%28completionhandler%3A%29) can destructively stop a running or paused VM and reports success or error asynchronously. [VZ states](https://developer.apple.com/documentation/virtualization/vzvirtualmachine/state-swift.enum) distinguish stopped, paused and restoring. A future creator retaining that object would avoid numeric targeting. No reviewed handoff from this Lima instance, owner-death guarantee, independent observation or wake interlock was found. Direct object ownership changes the trust boundary and needs a separate design review.
- A sleep-inclusive clock such as [mach_continuous_time](https://developer.apple.com/documentation/driverkit/mach_continuous_time) can account for elapsed sleep (also documented in the installed `mach/mach_time.h`). It cannot schedule shutdown during sleep or guarantee the owner runs before the first resumed guest instruction. Require pre-sleep verified retirement or enforced denial of vCPU execution until the authority revalidates. After unexpected sleep, suspend, rollback or boot change, invalidate the lease permanently. A wake callback, sleep inhibitor or observed lack of output cannot satisfy this property.

## Isolation alternatives

**No-go for retaining Colima/Lima as the candidate execution architecture.** Preserve its fixed diagnostics and historical evidence. A genuine external fence would need to control the original VM object and every start path. Adding a timer around the observed manager leaves those powers elsewhere. Fencing a whole machine would require an exclusively dedicated machine and a different trust boundary.

The Colima assessment builds on the installed stack reviewed above. The two alternatives are unqualified design proposals. The service option assumes a separately managed, single-use VM on dedicated infrastructure, potentially self-hosted. No provider, expenditure, data transfer or deployment is assumed.

| Criterion | Colima/Lima plus external fence | Direct disposable VM | Independent ephemeral service |
| --- | --- | --- | --- |
| Isolation strength | VM separation, but forwarded management, persistent state and same-user control remain | A minimal guest with no host shares and only a bounded data channel could remove management exposure. Still trusts macOS and VZ | Can remove the developer machine from the execution boundary. Adds a service operator, control plane and data custody to trust |
| Independent termination | Guest-independent signals are possible. No verified exclusive stop path or deadline after loss of host control | Object stop bypasses the guest and Evolve guard. Owner death, a stalled host and sleep still need independent enforcement | Require a server-side lease enforced below the job controller even if the client disconnects or sleeps. Test loss of the service controller too |
| Object-bound ownership | Names and PID files cannot bind the eventual action to the original VM | Creator retains one VM handle from birth through verified shutdown. Reject attempts to reacquire by name | Require an immutable incarnation and a scoped capability bound to the backing VM. A reusable job ID is insufficient |
| Restart or resume | Persistent profiles and alternate start routes. No proven pre-resume denial | Eliminate saved state and alternate launchers. Require proof the guest cannot run on wake before the lease check | Require no retries, rescheduling, restoration or delayed starts after revocation, with independent retirement evidence |
| Reproducibility | Existing pins and logs help reproduce diagnostics. Cache provenance and host configuration remain gaps | Publish the owner source, build recipe, signed guest inputs, hardware and OS constraints | Require pinned images, disclosed machine class, scheduling policy, timing boundary and exportable raw evidence. Reject opaque substitutions |
| Apple Silicon | Observed locally with VZ | Apple documents [ARM Linux guests on Apple Silicon](https://developer.apple.com/documentation/virtualization/running-linux-in-a-virtual-machine). The required lifecycle guarantees remain unverified | A Mac could be the client. No matching execution host has been identified. Remote ARM64 alone does not reproduce an M4 Pro |
| Timing and feasibility | Historical utility costs already strain the budget. A new fence adds work | Could remove SSH and daemon setup, but boot and retirement per worker could dominate. No measured net saving | Queueing and transfer add latency and variability. Require paired runs on equivalent hosts and a trusted timer beside the VM. Calibrate this new boundary separately |
| Development and maintenance | High ongoing cost to reconcile multiple owners, versions and recovery paths | Smaller authority path. Requires a native owner, guest build, device policy and OS-specific qualification | A qualified service could simplify the client. Operating or auditing the service, outages and evidence retention remain substantial work |
| Open-source suitability | Preserve as a reproducible diagnostic reference only | Inspectable local reference for Mac users, with limited platform portability | Suitable only with an auditable deployment recipe and offline replay. Avoid making a paid account a prerequisite |

**Smallest next milestone.** Conduct a source and API review of direct VZ ownership first. This design would remove the PID handoff while keeping experiments local. It requires fresh timing calibration. Require evidence that a guest stops within a bound after owner loss and cannot execute on wake before authorisation. An object-specific stop callback alone cannot establish either. If either property lacks a credible mechanism, stop local development and assess one independently managed disposable service against the same tests. Reject both if neither qualifies. Do not write a launcher or run Stage B as part of this decision.

## Scope of offline replay

[Lifecycle replay](../evolve/lifecycle.py) checks at most seven strictly increasing synthetic events against an independently supplied lease. Five distinct 64-hex labels stand for owner, boot, incarnation, manifest and reservation commitments. They confer no authority. The model assumes a durable pre-creation hold and evidence of an exclusive expiry and resume interlock at `armed`. `started` describes one worker. `cleaned` requires an exact clean receipt. Normal work through `stop_requested` must precede expiry. All events must precede the separate closure cutoff.

A loss or expiry requires external stop. `stop_requested`, `stopped` and `retired` represent progressively stronger observations. Only retirement includes proof of non-reactivation. Only a normal trace can end with `settled`. Any other finding keeps the hold and forbids dispatch. Unrecognised or ambiguous events, identity substitution, resumed work and retries are terminal quarantine. Only authoritative complete evidence could establish a real transition. The checker cannot authenticate, detect deletion of a whole history, enforce time, prevent a fork of a trace or update the ledger. It has no production caller. [Tests](../tests/test_lifecycle.py) inject synthetic histories and separately verify recovery of an interrupted temporary ledger.
