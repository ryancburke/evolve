# Proposed architecture

Use one local Python controller, a directory per run and a disposable execution environment. The boxes below are responsibilities. Only isolation and model inference warrant separate execution contexts initially.

```mermaid
flowchart LR
  subgraph Trusted["Trusted local controller"]
    P["Frozen problem and protocol"] --> O["Run controller and budget"]
    O --> J["Oracle and timing judge"]
    P --> J
    O --> A["Run archive"]
    J --> A
    J --> F["Public feedback filter"]
    F --> O
    O --> L["Restricted launcher"]
  end
  O -->|public context| M["Local model"]
  M -->|untrusted source as data| O
  subgraph VM["Dedicated Colima VM"]
    C["Disposable container"]
  end
  L -->|fixed policy and source| C
  J -->|input bytes| C
  C -->|bounded output bytes| J
```

The operator approves a manifest and records a separate cryptographic commitment to the hidden seeds before search. The controller verifies hashes, reserves budget, chooses trial order and controls state changes. The model can propose a function only. The launcher owns the fixed runtime configuration and exposes no general daemon interface to the model. The judge computes expected answers and measures elapsed time outside the candidate. The archive stores raw evidence before derived summaries. Only bounded public verdicts and development timings enter subsequent prompts.

```mermaid
sequenceDiagram
  participant R as Controller
  participant M as Proposer
  participant J as Judge
  participant W as Disposable worker
  participant A as Archive
  R->>A: Freeze protocol and reserve budget
  R->>J: Check controls and profile baselines
  loop While eligible and within budget
    R->>M: Public task and development feedback
    M->>R: Candidate text
    R->>A: Record source and attempt
    R->>J: Request development evaluation
    J->>W: Launch under verified policy and send inputs
    W-->>J: Raw answers
    J->>A: Record checks and eligible timings
    J-->>R: Sanitised verdict
  end
  R->>A: Lock one candidate or abstain
  opt Candidate locked
    R->>J: Confirm once on sealed suite
    J->>A: Store final evidence and verdict
  end
```

Each worker represents a fresh container per trial. All exits require teardown. On policy drift or uncertain cleanup the controller blocks further launches. See [security](SECURITY.md).

## Trade-offs

- A fixed sequential loop makes feedback, failure attribution and accounting inspectable. It leaves cores idle. Parallel evaluation would introduce interference into timing.
- External timing includes transport and runtime overhead. It reduces opportunities to falsify measurements but limits claims to the measured service boundary. A separate trusted benchmark would be needed for native kernel claims.
- Local files support inspection and replay. They assume a trusted operator and single writer. Hashes detect drift against a trusted manifest but cannot prevent an operator rewriting history.
- A proposer takes public context and returns text plus usage metadata. Keep provider details there. Defer a general plugin system, agent messaging, retrieval store and scheduler until a controlled comparison requires them. The archive is write-only from the search policy's perspective except for explicitly filtered current-run feedback.

See [MVP design](DESIGN.md) for run semantics and [ADR 0001](decisions/0001-initial-architecture.md) for the initial decision.

## Historical Phase 1A boundary

Only the trusted Python contract, public development inputs, standard-library comparisons and local record/replay exist. The diagrams describe future execution. The primary metric is host-observed warm service latency. The optional [guest CPU measure](EXPERIMENTS.md) requires a separately protected supervisor and calibration. Neither is implemented. No candidate-controlled clock or wrapper verdict is authoritative.

## Phase 2A implementation

The earlier proposal and sequence diagrams describe a later system. Today's only live worker is a fixed guest utility. The supervisor has no source, model, input payload, arbitrary image or command option on its command line.

```mermaid
flowchart LR
  subgraph Host
    S[Trusted supervisor] --> L[SQLite ledger]
    S --> E[Local JSON Lines evidence]
  end
  subgraph V[Dedicated Colima VM]
    D[Docker daemon] --> W[Disposable utility container]
    M[Guest mount inventory]
  end
  S -->|Profile SSH| M
  S -->|Owner-only Unix socket| D
  W -->|Bounded attached pipes via daemon| S
```

The supervisor compares guest and host endpoint identities. It inspects each created container before starting it. The VM, daemon and installed diagnostics remain trusted. Container observations are useful because the probes are fixed. A future hostile worker could lie. The controller cannot use the same self-reports as independent proof for candidate execution. See [ADR 0002](decisions/0002-fixed-isolation-probes.md).

## Phase 2B control boundary

```mermaid
sequenceDiagram
    participant S as Supervisor
    participant L as Accounting ledger
    participant G as Independent guard
    participant V as Guest cgroup via SSH
    participant D as Dedicated dockerd
    S->>L: Reserve launch
    S->>G: Start new session for fixed probe
    G->>V: Set and verify outer limits
    G->>D: Create and inspect pinned worker
    G-->>S: Arm deadline and return exact ID
    S->>D: Attach and start
    Note over G: Completion byte, pipe EOF or timeout
    G->>V: Kill subtree and read counters
    G->>D: Match daemon and remove exact fixture
    G->>V: Verify empty and remove group
    G-->>S: Exit after verified cleanup
    opt Supervisor survives
        S->>L: Settle verified outcome
    end
```

The watchdog shares host trust with the supervisor. Its independent process lifetime and guest control channel address supervisor failure and temporary daemon stalls. No credential or workload input crosses the guard pipe. See [ADR 0003](decisions/0003-independent-watchdog.md) and [remaining gates](SECURITY.md#remaining-gates).

## Phase 3A trusted host path

The [calibration controller](../evolve/calibration.py) reserves a pair, generates the shared inputs and computes oracle frames before either arm. It starts a fresh [host process](../evolve/host_worker.py) per arm. The pipe carries length-prefixed data and fixed binary replies. The host process uses the existing histogram methods only. A/B order changes execution order, never ratio orientation. Each accepted record is persisted before its hash is committed to the local ledger.

The [offline analyser](../evolve/analysis.py) checks schedule, inputs and timing records and reports each clock boundary separately. It never needs a live worker, VM or model. No host timings flow into an isolated study. See [ADR 0004](decisions/0004-host-calibration.md).

## Phase 4A · Implemented offline boundary

The [single-agent design](OPTIMISATION.md) groups the proposed workflow into preparation, attempts and a single locked confirmation. Only the following path exists for mock proposals. Neither the host benchmark nor the diagnostic launcher is connected.

```mermaid
flowchart LR
  R[Reserve attempt] -->|denied| E[Budget exhausted]
  R -->|granted| F[Fixed hand-case bytes]
  F --> H[Hash and check membership]
  H -->|rejected| A[Persist rejection and settle]
  A -->|open| R
  H -->|recognised| B[Execution disabled]
  B --> C[Persist denial and settle]
  C -->|open| D[Close ledger]
  D --> V[Verify local archive]
```

Interruption stops the loop. Replay gives no credit to uncommitted observations. See [ADR 0005](decisions/0005-offline-proposal-lifecycle.md) for the alternatives and [security checklist](SECURITY.md#phase-4-security-checklist) for unresolved gates.

## Phase 4B · Offline decision integrity

[ADR 0006](decisions/0006-protected-decisions.md) keeps the projected pilot and observed rehearsal on separate budgets. The [pure planner](../evolve/planning.py) checks preparation, one whole attempt and a protected final balance, then recomputes feasibility after each projected debit. The draft pilot cannot start. A separately labelled synthetic scenario exercises the early-stop path.

The [simulator](../evolve/decisions.py) uses fixed synthetic observations, restricted feedback, exact development ranking and one final selection or abstention. Each record requires a sequential ledger settlement. [Portable verification and local replay](DECISIONS.md#lock-and-replay) distinguish a structurally valid transcript from a committed decision. No worker, agent, holdout access or confirmation is connected.

## Proposed isolated histogram protocol

Design only, version histogram-service/v1. **No loader, service or candidate command exists.** [ADR 0007](decisions/0007-evaluator-qualification.md) requires independent VM termination first. Phase 2B's fixed attach path has no source or request channel. The [cost audit](FEASIBILITY.md) cannot qualify this change.

1. The host freezes task byte-histogram/v1, source byte length and SHA-256, runtime and image digests, policy, protocol, baseline, input commitments, approved launch count and deadline. It checks the source again against the immutable attempt or selection before transfer. Use identical adapters for both arms. One implementation per disposable worker. Only the trusted supervisor outside the worker controls provisioning, budget, framing, clock and disposal. A dedicated channel carries bytes. No shell, host pathname, forwarded credential, evaluator code, expected answer or caller-supplied runtime option crosses it.
2. All integers on the wire are unsigned little-endian 32-bit. A future host-to-loader startup frame contains length N (1–32,768), 32 raw digest bytes and exactly N bytes of UTF-8 source without normalisation. A trusted receiver outside the candidate checks the envelope and hash against the host commitment before staging inside isolation. Use an independently verified image and a fixed loader. No host compilation. The host awaits exactly one readiness byte 0x52 on a separate supervisor channel before the warm-up. Readiness is a phase delimiter, never proof of honesty. Charge and cap setup separately.
3. For each request send length L (0–1,048,576), then exactly L input bytes. Allow one outstanding request. The function contract is `histogram(data: bytes) -> list[int]` with 256 exact nonnegative integers in byte order. The only reply is 256 counts, exactly 1,024 bytes. No time, verdict, logging or exception fields. The host checks range 0…L, sum L and every bin against the independent oracle. The worker's original Python types and purity cannot be proven from frames. Require independent source and API review before accepting a result.
4. Predeclare counts per launch in the trusted manifest. A timed launch has a separate matched 64 KiB warm-up followed by 12 scored inputs, for exactly 13,312 response bytes. A separate untimed validation launch permits at most 384 requests and 16 MiB of payloads in total, with an exact response allowance of 1,024 times the frozen count. Reject infeasible suites before dispatch. Apply per-frame limits throughout. These future stream budgets differ from the 8 KiB diagnostic cap. Keep stderr independently bounded to 8,192 bytes per launch and reject nonempty stderr. No worker output enters prompts.
5. Precompute expected answers. Time on the host from immediately before the first write through receipt of the complete reply using a monotonic clock. Exclude host correctness comparisons, setup and warm-up from the scored sum. Retain all durations and order. Independently bound readiness, writes, reads, whole launch and teardown. Drain both streams concurrently, including during writes. Reject unsolicited bytes, premature replies, excess, invalid lengths, short reads at EOF, timeout, nonzero exit or trailing data. Close input after the final request and require clean EOF and exit within the deadline. Invalidate the entire arm on any violation. Never salvage fast partial results.
6. Reserve before work. Require external teardown proof before settlement. A baseline, infrastructure or control failure invalidates the run. Uncertain cleanup retains the hold and prohibits further dispatch. No retry or runner-up. The worker necessarily sees each served input and may remember earlier bytes in its batch. Isolate the holdout store, generator, seeds, future cases, expected responses and feedback. If even the current input must be secret from the function, this design is infeasible.

## Phase 4D · VM authority

[ADR 0008](decisions/0008-vm-lifecycle.md) rejects the installed Colima/Lima manager as an independent termination and restart fence. The [authority map](VM_LIFECYCLE.md#authority-and-failure-domains) separates the supervisor's forwarded Docker connection from the guard's guest SSH path. Both depend on host scheduling and the same guest. A future creator must exclusively own one disposable VM and enforce expiry and denial of restart or resume even when both Evolve processes are lost.

[Offline replay](../evolve/lifecycle.py) classifies synthetic evidence only. A complete fault history may describe containment while leaving an active reservation. There is no bridge to the live controls. The [test plan](VM_QUALIFICATION_PLAN.md) cannot proceed until an exact, fail-closed lifecycle authority is independently reviewed and separately authorised.

## Phase 5A · Single-agent replay

The [offline CLI](../README.md#run-the-offline-demo) connects the frozen histogram objective, one trusted proposal adapter and one independent text checker. It follows [ADR 0005](decisions/0005-offline-proposal-lifecycle.md) with a separate `single-agent-replay/v1` report for the [original transcript](PROPOSAL_PROTOCOL.md). The mock experiment and its records are unchanged.

1. The [coordinator](../evolve/workflow.py) accepts only the frozen task and objective. It creates one private directory and reserves one attempt for five seconds against a 30-second [local ledger](DESIGN.md#phase-1b-accounting). Other counters have zero allowance. The ledger detects overruns. It cannot preempt work.
2. [Phase 4E replay](../evolve/phase4e.py) pins the manifest SHA-256 in trusted code, verifies the protocol and prompt, and returns the original response bytes. The [checker](../evolve/screening.py) has no model, ledger, filesystem or execution dependency. It extracts the source by framing alone. Verify the response and extracted bytes against the commitments and original source file. Reject drift. The no-argument execution gate must deny.
3. Persist the three byte copies and pending report before committing the report digest in the ledger. Verify closure, the digest and the copies before publishing `report.json`. A committed rejection consumes the attempt. Interruption preserves any outstanding reservation. Later invocations verify the saved result without invoking the proposer. Monotonic elapsed times remain in the ledger so the report is reproducible.

`captured_inert` and passed text checks leave correctness unverified, performance unmeasured and confirmation unattempted. Verified correctness requires independent oracle and API evidence. Measured performance additionally requires calibrated paired timings. A confirmed improvement requires its own selection lock, sealed inputs and approved protocol. [None of those later stages](FIRST_EVALUATION.md) is reachable here.

### Replacing the proposer

The sole interface takes public prompt bytes and returns one byte response. The trusted controller owns provenance, accounting and decisions. The CLI exposes only the pinned transcript. A live adapter would require a separately approved configuration, provider identity, capture protocol and enforceable budget before any request. Record usage outside the model's answer. Give a specialist team the same public boundary and charge all internal work. Vary strategy or provider across independent searches under matched controls, leaving the evaluator unchanged.
