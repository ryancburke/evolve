# Evolve

**How would you know if an AI agent really made a program faster?** Evolve separates the agent that proposes a change from the checks that could justify using it. The first task is to count how often every byte occurs in a block of data.

[Run the offline demo](#run-the-offline-demo) · [Inspect the measurements](docs/REPLICATION.md) · [Review the execution boundary](docs/SECURITY.md) · [Technical guide](GUIDE.md)

## What works today

One agent proposed a change. The workflow can replay that archived proposal, verify its identity and rehearse an evaluation. **The proposed program has never run. Its correctness and speed remain unknown.**

| Question | Current evidence |
| --- | --- |
| Is this the original proposal? | A [fixed transcript](docs/FIRST_PROPOSAL.md) and recorded digests let the workflow check the bytes. |
| Would the evaluator catch an incorrect answer? | The [offline rehearsal](GUIDE.md#run-the-offline-demo) checks results against an independent reference. Both arms use the same reviewed implementation. Timings are synthetic. |
| How repeatable is the decision rule? | [Five measured sessions](docs/REPLICATION.md) used known controls on one machine. |
| Does a team of agents do better? | This is a [future comparison](GUIDE.md#target-architecture). The current workflow replays a single proposer. |

## Run the offline demo

From a trusted checkout, use Python 3.12. This path requires no package installation, credentials, model service or remote sandbox.

```sh
python3.12 -E -S -B -m evolve.workflow evaluate --simulate
```

Look for **0 remote launches**, **336 simulated cases per arm** and **no confirmation**. Inspect `runs/phase-5b/report.json` for the check results, order of the five matched pairs and synthetic timings. Running the command again verifies the saved report. If interrupted, preserve the run and its ledger for review.

The simulator receives the proposal digest and public inputs. The candidate stays inert. Keep generated records private and treat the archived text as untrusted. Never import, compile or run it. [Execution remains blocked](docs/SECURITY.md#phase-5c--marker-binding).

## A result worth reproducing

A small timing difference can be real and still fall short of the agreed threshold. The calibration study compared identical implementations, then removed one redundant computation from every ten requests as a positive control.

![Five measured positive-control medians and their 95% intervals. Three medians met the 1.10 times threshold and two fell short. All intervals spanned that threshold.](docs/assets/replication.svg)

Across five sessions on one machine, identical implementations passed the improvement rule **0 times**. The positive control passed **3 times**. Each trial used 30 matched pairs. All five positive intervals excluded parity, and all five included 1.10×. Five sessions cannot establish a dependable detection rate.

To regenerate the analysis of these archived measurements without launching a worker, use a POSIX shell.

```sh
python3.12 -E -S -B -m evolve.power | cmp - docs/evidence/phase-3b/report.json
```

A match produces no output from `cmp` and returns status 0. [Inspect the exact estimates and method](docs/REPLICATION.md) or [run the named trusted tests](GUIDE.md#verify-the-trusted-foundation).

## Replay just the proposal

```sh
python3.12 -E -S -B -m evolve.workflow replay
```

This checks the archived transcript without requesting another proposal. See the [replay guide](GUIDE.md#replay-just-the-proposal) for the output and interruption rules.

## What remains open

Can a search beat a strong baseline on fresh data once every failed attempt and coordination cost counts? First the execution environment needs independent qualification. The existing managed-service integration has only been checked with test doubles. No live run is approved.

[Architecture](docs/ARCHITECTURE.md) · [Decision record](docs/decisions/0009-managed-evaluation.md) · [Research journal](docs/RESEARCH_JOURNAL.md) · [Roadmap](docs/ROADMAP.md) · [Dependencies and reuse](SCOPE.md)

## Licence

[MIT](LICENSE) covers original code only. Documentation, illustrations, datasets, measurement records and the entire `artifacts/` archive, including the recorded proposal and extracted candidate, are outside this grant. Third-party materials retain their own terms. See the [full scope](SCOPE.md#reuse).
