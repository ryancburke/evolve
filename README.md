# Evolve

Evolve studies whether AI agents can find faster software implementations while preserving correctness. The first working single-agent workflow replays [one archived histogram proposal](docs/FIRST_PROPOSAL.md) from task intake to a checked, local report. **The candidate remains unexecuted.**

## Run the offline demo

From the root of a trusted checkout, use Python 3.12. No installation, credentials, model service or sandbox is needed.

```sh
python3.12 -E -S -B -m evolve.workflow replay
```

Expected output

```text
Evolve | single-agent replay | byte-histogram/v1
Target low total time on 4 KiB, 64 KiB and 1 MiB inputs with uniform, constant, alternating and zero-heavy data.
Attempt 1/1 | Phase 4E | requested gpt-6.3-astra (xhigh)
Proposal captured_inert | 802 bytes | SHA-256 3d0c1824ec8c023aaeff6674637d1033695b21ef6f09c1c8511244654e7e746f
Commitments verified | text checks passed
Execution blocked | correctness unverified | performance unmeasured | no confirmation
Replay used 0 model calls and 0 launches. Original tokens and cost unknown.
Report saved in runs/phase-5a/report.json
```

The [coordinator](evolve/workflow.py) reserves one attempt, gives the frozen public prompt to the [replay proposer](evolve/phase4e.py) and checks the reply against the original commitments. The [independent checker](evolve/screening.py) reads bytes only. It checks the response format, size, function signature and indentation. Exit code 0 means the replay verified. The checks cannot establish syntax, safety, correctness or speed.

Inspect `runs/phase-5a/report.json` for the original model request, usage, hashes and separate replay charges. The directory also holds inert copies of `prompt.txt`, `response.txt` and `source.txt` alongside the existing ledger format in `budget.db`. Keep these files private and treat the text as untrusted data.

Run the same command again to verify the saved result without another proposal. Changed evidence, a rejected reply or an interrupted run returns a nonzero exit code. Preserve the directory for investigation. A later invocation cannot resume work, retry the request or promote a pending report.

## Target architecture

![Evolve target multi-agent architecture: codebase → orchestrator → profiler/architect/engineer → isolated execution → independent evaluator, with feedback to the orchestrator](docs/assets/evolve-target-architecture.svg)

*This diagram shows the target architecture.* The orchestrator coordinates profiling, strategy and implementation. An isolated sandbox would run candidates, and an independent evaluator would supply evidence for the next iteration or a validated improvement.

**Phase 5A implements one proposer.** A future trusted adapter could call one approved model or coordinate a Profiler → Architect → Engineer team behind the same public prompt and single response boundary. Compare competing teams or different model combinations in separate runs with matched total budgets, including coordination. Keep the evaluator, inputs and rules fixed. See the [workflow boundary](docs/ARCHITECTURE.md#phase-5a--single-agent-replay) and [execution gates](docs/SECURITY.md#phase-5a--offline-replay).

## Research foundation

Phase 1A implements trusted correctness fixtures and deterministic analysis replay. Phase 1B adds a separate [budget ledger](docs/DESIGN.md#phase-1b-accounting) for trusted local experiments. Phases 2A and 2B add [fixed isolation diagnostics](docs/SECURITY.md#local-verification) with an independent watchdog in a dedicated Colima VM. The [evidence report](docs/evidence/phase-2b.json) covers these diagnostics only. Phase 3A measures the reviewed histogram implementations on the host. See the [calibration results](docs/CALIBRATION.md) and [raw observations](docs/evidence/phase-3a.jsonl). Phase 3B [replicates the 30-pair procedure](docs/REPLICATION.md) on the same host with fixed reviewed controls. Phase 4A [rehearses the proposal lifecycle](docs/OPTIMISATION.md) with inert fixture bytes and a closed execution gate. Phase 4B [checks projected budgets and locks synthetic decisions](docs/DECISIONS.md). The [Phase 4C feasibility review](docs/FEASIBILITY.md) finds no safe pilot within the current budget. The [Phase 4D review](docs/VM_LIFECYCLE.md) rejects the current VM management path as an independent termination and restart fence. Phase 4E records [one unexecuted AI proposal](docs/FIRST_PROPOSAL.md) and an [execution decision](docs/EXECUTION_DECISION.md). The [Phase 4F managed sandbox review](docs/SANDBOX_DECISION.md) requests evidence of final VM shutdown before any live qualification. No candidate runner or autonomous search exists.

## Verify the trusted foundation

From the repository root with Python 3.12, run the twelve named standard-library test modules.

```sh
python3.12 -E -S -B -m unittest -v tests.test_histogram tests.test_records tests.test_accounting tests.test_isolation tests.test_watchdog tests.test_calibration tests.test_replication tests.test_simulation tests.test_decisions tests.test_lifecycle tests.test_proposal_archive tests.test_workflow
```

Tests create temporary local records. The interruption test starts a fixed trusted Python fixture that exits without cleanup. The [fixture format](docs/DESIGN.md) covers development data only. Independent review of the hand-calculated answers is welcome.

A plausible optimisation can silently change an answer. A fast run can reflect a warm cache. A larger team can appear better simply because it spent more. Evolve aims to make those explanations testable by keeping the evaluator independent of the search and recording every attempt.

## Research questions

1. Can autonomous search beat established implementations on fresh inputs?
2. Which tasks benefit from dividing work among agents under equal budgets?
3. Does mixing providers improve results beyond using the strongest single provider?
4. Which search policies yield the most confirmed improvement per dollar?
5. Does access to previous experiments improve later searches on unseen tasks?

## First study

Start locally with a synthetic byte histogram, a quota of one CPU and one Python function. Compare against standard-library implementations. Establish the noise floor with identical implementations and exercise rejection paths with reviewed fixtures. Then allow one local model a bounded series of proposals. A well-measured failure to beat the baseline is a valid outcome.

The proposed system separates problem definitions, baseline profiling, isolated execution, validation, paired benchmarks and an experiment archive. Later studies could vary search strategy, agent count, provider mix and memory access while holding evaluation fixed. Image processing and graph workloads come after the first measurement protocol works.

**Safety** — Treat generated programs as hostile. Never run them on the host. Candidate execution remains blocked pending the [security gates](docs/SECURITY.md).

## Review guide

- [Discovery and related work](docs/DISCOVERY.md) explains why build and when to reconsider.
- [Architecture](docs/ARCHITECTURE.md) and [initial decision](docs/decisions/0001-initial-architecture.md) define responsibilities and alternatives.
- [MVP design](docs/DESIGN.md) and [experiment protocol](docs/EXPERIMENTS.md) specify what counts as evidence.
- [Roadmap](docs/ROADMAP.md) defines release gates. The [journal](docs/RESEARCH_JOURNAL.md) records decisions and results.
- [Agent instructions](AGENTS.md) apply to repository work.

Open-source release is intended. Licence selection and publication are pending.
