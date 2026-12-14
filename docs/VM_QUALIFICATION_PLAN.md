# Stage B · Disposable VM qualification plan

**Review draft only · BLOCKED · zero live trials authorised or performed.** [Stage A](VM_LIFECYCLE.md) found no acceptable lifecycle owner on the installed stack. Do not execute this document, invoke recovery drills or use a personal or default VM. Approval to merge offline work does not approve any live action.

## Preconditions and scope

1. Require independent security review of the exact host, owner implementation, fail-off mechanism, resume interlock, instrumentation, bounded command list, one scenario and recovery procedure. Then obtain separate explicit operator authorisation for that revision, unique incarnation and time window. Require an attending operator with an independent safe shutdown path limited to the dedicated test machine. If unavailable, **stop before provisioning**.
2. Use a disposable, offline, single-purpose host and dedicated account with no unrelated guests, workloads, credentials or forwarded agents. Require trusted OS, verified local guest materials and binary inventory, reviewed VZ backend, no downloads or substituted images. Check capacity, no stale multiplexer, marker, hold, profile, disk, snapshot or conflicting manager. Verify no login, boot, keep-alive, scheduled, manual, saved-state or daemon restart route around the owner. Missing visibility is a failure. The inventoried Mac does not meet these prerequisites.
3. Before creation, bind a fresh 256-bit incarnation nonce, host identity and boot epoch, protected owner principal, manifest and policy hashes, exact single reservation, immutable storage generation and expiry to an external durable record. Index retired and unresolved identities outside all disposable state. Reject repeats, links, mutable ownership, rollback and ambiguous storage. The existing diagnostic alias `evolve-2a` and Lima name `colima-evolve-2a` are required by the old pins. They may only exist in a fresh isolated namespace. Never adopt or recreate an old target on this account.
4. Only the creator may hold the non-reassignable VM handle. Before worker start, independently match it to the recorded incarnation, attested boot, storage, effective VZ configuration and exclusive start/stop/resume ACLs. Require an armed outer deadline that outlives both Evolve processes and the owner, a guaranteed pre-vCPU interlock, no host shares, and verified denial of guest access to this authority. Verify the pinned profile, mounts, daemon, socket, image, policy and empty inventory before creation of the diagnostic worker. Before attach recheck the binding, exact one-container inventory, exclusive cgroup, marker and guard readiness frame with EOF. Abort on any drift. Never change a pin to continue.
5. The current CLI starts its ledger after provisioning and initial preflight, and can settle before VM retirement. A reviewed change to the trusted host path must make the outer record precede creation and defer final settlement until retirement. Keep one ledger writer and one outstanding reservation. A lost writer leaves the original hold. Do not wrap the old CLI in a second experiment ledger or treat the offline checker as enforcement.

## Command review

This command inventory identifies the limits of the historical interface. **No live commands are approved.** Pin paths and binary digests in the reviewed manifest. No step may select a default context. Run no guest command to prove a VM is off.

| Command or operation under review | Expected effect and constraint |
| --- | --- |
| `sw_vers`, `uname -m`, `shasum -a 256 /opt/homebrew/bin/colima /opt/homebrew/bin/limactl`, `otool -L /opt/homebrew/bin/limactl` | Read-only inventory. Match the approved OS, tools and linkage. Check owner, jobs, disks and profile namespace separately |
| Historical `colima start evolve-2a --runtime docker --cpus 4 --memory 6 --disk 12 --mount none --activate=false --ssh-agent=false --ssh-config=false --port-forwarder none --binfmt=false --kubernetes=false` | Would provision or reuse a named profile. **Excluded** as an independent creator. No authorised replacement command exists. Require a reviewed exclusive creation API first |
| `colima ssh -p evolve-2a -- findmnt -rn -o TARGET,SOURCE,FSTYPE,OPTIONS,PROPAGATION` | Read the new, already bound guest mount inventory only if the backend supports the pinned path. Compare exactly with [the allowlist](../evolve/policy/guest.mounts). Require the [historical binary checks](SECURITY.md#local-verification) and verified offline image before worker creation |
| `python3.12 -E -S -B -m evolve.isolation --deadline-only` | Existing one-fixture path. Creates and attaches only the reviewed `sleep 3` worker with 300 ms client timeout and 700 ms guard. Current accounting and lifecycle prerequisites above prevent invoking it as-is |
| Normal exit control, fixed `cat /proc/self/status` | This approved fixture is part of the full suite. There is no single-status CLI. Require a separately reviewed fixed host-only selection before testing normal exit. Do not run the whole suite in its place |
| Inject fault, revoke, stop, observe power-off, retire storage | No safe, ownership-bound commands on the installed stack. Require exact operations, rights, target binding, external observer and emergency fallback in a separately reviewed addendum. No generic signals, manager force/delete, guest resume, identifier lookup or automatic retry |

The existing `tests.live_recovery` groups several disturbances and restores Docker after a temporary pause. It is excluded. It cannot establish permanent loss. No additional worker, executable, source input or management endpoint is approved here. If the replacement requires another backend, re-review every step including provisioning and instrumentation.

## Ordered tests and acceptance

First prove the external owner, including its own loss, against an **empty** sacrificial VM. Verify that unrelated synthetic identity challenges are rejected without any effect. Review evidence before proposing a worker. For a worker fault require a trusted external witness of the bound worker actually being active when the fault occurs. Record onset, blocked route and independent stop before the sleep fixture could exit naturally. A missed window, normal exit, a quiet pipe or a simulator cannot demonstrate forced termination.

Every row below is a separate proposed case, never a batch authorisation. Each uses a fresh identity. A pass requires external evidence within the bounds below, no unauthorised execution or restart, and matching custody and accounting. A correct quarantine decision alone earns no termination pass.

| Case and test stimulus | Required observation |
| --- | --- |
| Normal exit | Single status probe, exact ID and readiness EOF, clean return, empty subtree, matching removal, empty daemon, absent parent, verified VM retirement, then one committed settlement |
| Deadline and cancellation | In separate runs observe client deadline or operator cancellation after attach. Verify guard trigger, exact ID and exit, independent teardown and one correct disposition. No credit for cancellation |
| Supervisor crash or stall | Independently interrupt only the bound supervisor after attach. Distinguish pipe EOF from guard expiry. Check exact receipt if available, outer retirement and retained interrupted hold |
| Guard crash | Interrupt the bound guard immediately after readiness. Verify dispatch revocation and independent VM stop, including the race after the supervisor's last liveness check |
| Both host processes lost | Remove both control paths before marker creation in one case and after attach in another. External expiry must work without either writer or a final marker |
| SSH loss | Withhold guest management access through disposal. Observe independent stop with no guest request needed |
| Permanent daemon loss | Keep the daemon unavailable through disposal. Require external containment even when removal and inventory cannot be checked. Retain the hold |
| Guard and SSH lost | Deny both paths for the rest of the trial. Prove bounded, independent power-off and no reactivation. Otherwise quarantine and fail qualification |
| VM suspension | Pause only the owned guest. Revoke its lease while paused. Require proof it cannot run another vCPU instruction on resume or restore. Dispose without resuming |
| Host sleep and wake | With an external observer and pre-execution interlock already proven, span expiry across sleep. Verify denial **before** any guest scheduling on wake. Unexpected sleep invalidates the run even before expiry |
| VM identity replacement | Substitute a synthetic mismatched ownership observation only. No command to either a replacement or unrelated guest. Independent expiry must still contain the original |
| Stop failure or unreachable owner | Withhold the bound operation or its authority. Verify independent fail-off, no automatic retry and retained hold. If physical stop cannot be proven, fail and escalate |
| Ambiguous shutdown | Suppress stopped-state evidence after a request. Even apparent command success leaves quarantine, no retry and no settlement |
| Restart and rollback | Challenge admission with a retired identifier, stale state, delayed start and changed boot. Denial must occur before any creation or execution. Never boot a retained disk to check it |

## Prospective bounds and evidence

**One case per approval, one fresh VM, at most one fixed worker, no retries.** Proposed maximum 180 seconds wall time per case including failure handling, at most 10 cases and 1,800 seconds across an initial campaign, whichever limit is reached first. Fault variants count separately. The matrix exceeds that budget. Prioritise empty-VM authority, owner loss, restart and sleep before any worker. Leave unrun cases open. No automatic expansion or pilot spending. Zero model attempts, tokens, candidate evaluations and spend.

| Non-overlapping envelope | Proposed ceiling |
| --- | ---: |
| External reservation, binding, provisioning | 45 s |
| Initial and worker preflight, creation and readiness | 45 s |
| Attach through fault or normal return | 5 s |
| Normal guest teardown or revocation and emergency stop | 20 s |
| Independent stopped-state verification and disposal | 35 s |
| Evidence and ledger closure | 30 s |

These are abort limits to review, **not observed or enforceable bounds**. Require independent enforcement before testing. The outer authority must preempt blocked calls. On any failure begin revocation immediately, even during provisioning. For any claim of active forced containment require externally observed stop within **2 s of verified worker start** and before natural exit. The longer cleanup envelope cannot rescue a miss. For sleep use the empty-VM case first. If timing or pre-resume observation is unavailable, do not attempt a worker sleep drill.

Cap the VM at 4 vCPU, 6 GiB memory and 12 GiB guest disk. Require a separate verified host storage quota including overlays and logs. Worker limits remain 1 CPU, 256 MiB, no swap, 16 PIDs and 8,192 bytes per stream. Limit each evidence log to 256 KiB and each complete case archive to 4 MiB including the ledger. Bound incidental storage before start. Abort on overflow, missing timestamps, lost identity, time discontinuity, unverified fault, excessive load, any unexpected device, route, workload or policy change. No unbounded wait for an operator or proof.

Use the [timing plan](FEASIBILITY.md#phase-4d-lifecycle-costs) and one externally sequenced record per event. Include relative times and clock uncertainty, requested and effective limits, exact version and identity commitments, receipts, guard and owner disposition, independently observed power state and restart denial, storage retirement and stopped ledger digest. Record skipped and failed cases. Preserve bounded private originals outside VM rollback scope. Redact host identifiers, credentials, paths and raw private output from review summaries. Review all records independently before another case.

## Recovery

Revoke start and resume, stop dispatch globally for the affected owner and keep the reservation. Do not retry, reconnect by alias, clear either marker, restart Docker, resume a guest or erase evidence. A failed or timed-out command leaves power state unknown. Invoke only the pre-approved independent containment procedure for the exact dedicated machine. If none exists the test cannot start. Escalate unresolved containment immediately to the attending operator. Expiry of the test budget ends experimentation, never the quarantine.

After verified power-off, the operator must confirm identity and independent restart denial, record and retire all disposable disks, clones, saved memory, registrations and pending requests, and verify no executable state remains. Preserve tombstones and unresolved holds. Inspect the stopped ledger using trusted offline recovery. No completion invented after a crash. Require incident review and a new qualification decision for a fresh incarnation. An ambiguous outcome ends the campaign.
