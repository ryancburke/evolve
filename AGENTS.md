# Working in Evolve

Phase 2A permits trusted fixtures only. Stop before Phase 2B pending review. Live probes require the dedicated offline setup in docs/SECURITY.md and explicit local authorisation. Keep live probes out of CI. Read README.md, docs/ROADMAP.md, docs/SECURITY.md and relevant decisions before making changes.

- Inspect Git status and local instructions first. Preserve unrelated work. Keep changes small, independently authored and reviewable. Prefer Python 3.12 and uv for future local work. Justify new dependencies and abstractions against a measured need.
- Never run untrusted generated candidates on the host, including through imports, test discovery, build tooling or replay. Keep artifacts outside executable paths. Follow the security gates for every execution environment. Stop on uncertainty. Never weaken controls to make tests pass.
- Keep evaluators separate from proposal logic. Freeze contracts, comparators, seeds, metrics, budgets and selection rules before search. Never tailor a judge to rescue a candidate. Version protocol changes and preserve prior evidence.
- Require explicit authorisation for external expenditure, transmitting research data, installing dependencies or publishing. Keep secrets out of prompts, logs and version control. Use synthetic or rights-checked public data.
- Record every attempt, failure, cost and termination reason. Preserve raw measurements. Label proposals, observations and interpretations separately. Link consequential decisions to an ADR and append dated findings to docs/RESEARCH_JOURNAL.md.
- For documentation changes check local links and cross-document consistency. For future code changes run applicable trusted tests and report exact checks, omissions and residual risks. Include negative cases for budgets, validation and cleanup. Run only the named trusted modules with `python3.12 -E -S -B -m unittest -v tests.test_histogram tests.test_records tests.test_accounting tests.test_isolation`. Avoid test discovery.
- Cite primary sources for external claims. Never claim novelty, correctness beyond the tested contract or general speedups from a single machine.
