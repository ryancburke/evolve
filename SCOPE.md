# Evidence and reuse

| Material | How to inspect it | What it establishes |
| --- | --- | --- |
| [Reference implementations](docs/CALIBRATION.md) and [replication archive](docs/REPLICATION.md) | Recompute the saved statistics with Python 3.12. | Measurements of reviewed code on the original host only. |
| [Archived proposal](docs/FIRST_PROPOSAL.md) | Use the fixed byte checks in the offline replay. Keep the text out of executable paths. | Identity and provenance of one response. No correctness or performance finding. |
| [Simulated evaluation](GUIDE.md#run-the-offline-demo) | Examine the independent checks and the simulated service timings. | Behaviour under rehearsed conditions. No validation of live isolation. |
| [Architecture drawing](GUIDE.md#target-architecture) | Compare with the [roadmap](docs/ROADMAP.md). | Proposed multi-agent design, separate from the single-agent replay. |

The offline demo, archived analysis and named test modules use Python 3.12 and its standard library. The [optional SDK pin](requirements-smoke.txt) is outside the replay path. The historical isolation studies describe separate tools and environments. No live service or generated execution is authorised by these instructions. See the [security review](docs/SECURITY.md).

## Reuse

Open-source release is intended. No licence has been selected for this snapshot. Check rights to the implementation, evidence and third-party material separately, including the archived proposal. Keep local reports, credentials, approval records and provider data out of version control.

[Return to Evolve](README.md)
