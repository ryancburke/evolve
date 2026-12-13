# Discovery

## Problem and audience

An optimisation claim depends on a workload, a comparator, a correctness contract, a machine and a search budget. Recording only the winning patch loses the denominator and makes expensive or lucky searches hard to compare.

| Intended user | Decision the evidence should support |
| --- | --- |
| Performance engineer | Is a candidate worth reviewing for a defined deployment workload? |
| AI systems researcher | Does coordination earn back its additional calls and latency? |
| Independent reproducer | Can I reconstruct the inputs, recheck answers and quantify timing variation? |

These are proposed use cases. User demand and willingness to maintain a separate evaluator are untested. Before expanding, ask an independent engineer to reproduce one report and identify any missing evidence.

## Verified overlap

Primary sources reviewed 2026-12-13. These establish scope, without independent replication of reported gains.

- [Learning Performance-Improving Code Edits](https://arxiv.org/abs/2302.07867) studies adapting language models for program optimisation using performance-improving edits. Evolve could use a fixed model and study how the search budget is allocated.
- [Google DeepMind's AlphaEvolve overview](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/) describes combining language models, automated evaluation and evolutionary search. The propose–evaluate loop has clear precedent.
- [OpenEvolve](https://github.com/algorithmicsuperintelligence/openevolve) presents an open-source implementation of AlphaEvolve. It is an obvious alternative to building a search engine. Its compatibility with the proposed isolation, accounting and holdout rules has yet to be audited.

This is a focused scan. No claim of novelty or feature gap follows. Independently author problem definitions, fixtures and evaluation code. Record origin and licence before using outside material.

## Build decision

A manual optimisation session with a fixed benchmark offers a practical comparator, though its relative cost is unknown. Repeated independent model samples provide a simple control for adaptive search. An existing search framework could supply proposals if it accepts an external immutable judge and a hard budget. Review that integration cost before implementing population search. Build only the measurement and provenance pieces needed to answer a specific question.

## Feasibility and limits

The target M4 Pro has 14 CPU cores and 24 GB unified memory. Serial trials leave room for the VM and controller, subject to measurement. Local model availability, memory pressure after inference and timing stability under Colima are unknown. Separate inference and timing. A Python byte histogram exercises exact numerical counts with synthetic inputs and cheap independent checks. It may have little headroom and says little about floating point, image pipelines or graph traversal. A stronger library outside the dependency policy could change the winner.

## Decision criteria

- Require exact answers for every scored input, rejection of every known bad fixture and zero policy violations.
- Require complete terminal records for all allocated attempts, including interrupted work after recovery. Recompute the same verdict from archived samples on independent review.
- Require the [calibration controls](EXPERIMENTS.md) to pass before spending a search budget. If timing is unstable, adjust workload size or isolation in a new protocol version.
- Count a research win only on fresh confirmation under the predeclared threshold. A null result can justify releasing the evaluator. Repeated nulls warrant checking baseline headroom and user value before adding agents.

## Benchmark progression

Histograms expose bin permutations that preserve totals, boundary errors and Python type confusion. They exercise deterministic replay cheaply. They provide weak evidence about optimisation breadth, floating-point stability, input-dependent complexity or timing sensitivity. Repeated scans and a library counting loop may leave little room for search.

After calibration, propose a numerical reduction with a higher-precision reference, fixed absolute and relative tolerances and explicit non-finite rules. Then study unweighted shortest-path distances on synthetic sparse, dense and disconnected graphs with a queue-based BFS baseline and independent small-graph reference. Freeze representation and conversion costs and validate each workload separately before comparative studies.
