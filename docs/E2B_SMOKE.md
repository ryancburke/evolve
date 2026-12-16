# One E2B marker · operator checklist

**NO-GO for live use in Phase 5C.** This is a future operation requiring independent review and separate, explicit operator approval. Spend authorised today is US$0. The [binding](../evolve/e2b_smoke.py) can send one fixed marker. It has no proposal, command, file or input option. Use the [offline demo](../README.md#run-the-offline-demo) for review.

## Before authorising

- [ ] Accept the [provider trust decision](decisions/0009-managed-evaluation.md) specifically for this operation. Trust E2B's [microVM isolation](https://e2b.dev/security), clock, lease enforcement and control plane. Accept that the controller cannot see physical VM retirement or prove deletion. Keep all [candidate gates](SECURITY.md#phase-4e-gate) closed.
- [ ] Identify the account, workspace, dedicated project, [region and domain](https://docs.e2b.dev/client). Confirm exclusive use and the minimum available key privileges. Authorise processing and retention of template identifiers, SDK and connection metadata, a random request ID, resource policy and the fixed marker. Keep the [API key](https://docs.e2b.dev/api-key) solely in the trusted controller environment. No SDK logging, tracing, proxies, endpoint overrides, shell history, guest variables or files containing the key.
- [ ] Review the existing private template's image, exact build, defaults and start actions. Require no secrets, extra startup workload, host shares, persistent data or public services. Verify `user`, `/usr/bin/printf`, 1 vCPU, 512 MiB and envd ≥0.12.0. Match the [current ready default build](https://docs.e2b.dev/template/manage) and request [its UUID explicitly](https://docs.e2b.dev/template/tags). No image build or fallback to `base`.
- [ ] Verify a gross risk bound for the isolated project, including fees, failure and overage. Approve at most **US$0.01**. [Published compute rates](https://e2b.dev/pricing) imply `(0.000014 + 0.00000225) × 10 = US$0.0001625`. [Monthly project limits](https://docs.e2b.dev/billing) and credits alone establish no hard per-run cap. Stop if the bound is unavailable.
- [ ] Separately approve the isolated Python 3.12 environment, [SDK pin](../requirements-smoke.txt) and transitive dependencies. No installation or key is needed for offline review. Use one trusted checkout. Check for unresolved holds first.

## Review evidence and approval

[PyPI e2b 2.68.0](https://pypi.org/project/e2b/2.68.0/) was inspected as data. The [offline checker](../tests/check_e2b_wheel.py) accepts only the universal wheel with SHA-256 `2317ea809ebc2a95a18f0a4e2123b3efc1eacf5d74f119916f2476e450e8dc37`. It compares nine mock call signatures and four readback types to declarations without importing SDK code. This cannot test SDK runtime behaviour or authenticate a deployed template.

Keep the exact reviewed plan in `runs/phase-5c-approval.json`, a private, operator-owned regular file (mode `0600`, ≤4 KiB). Use one JSON object with exactly these fields. Keep the full plan, credential fingerprint and receipts outside Git.

| Fields | Required value |
| --- | --- |
| `provider`, `sdk`, `operation` | `E2B`, `2.68.0`, `evolve-smoke-v1` |
| `project_scope`, `transfer` | `dedicated-smoke`, `marker-and-service-metadata-only` |
| `account`, `workspace`, `project`, `template_id` | Reviewed identifiers of 1–80 ASCII letters, digits, underscores or hyphens |
| `region` | One of `US-West-1`, `US-West-2`, `US-East-1`, `EU-West-1`, `AP-Southeast-1` |
| `template`, `build_id` | Lowercase `namespace/name` and canonical lowercase build UUID |
| `max_usd_micros`, `expires_utc` | Integer `10000` and `YYYY-MM-DDTHH:MM:SSZ` with more than 30 s remaining |
| `key_sha256` | Lowercase SHA-256 of the exact approved project key bytes |
| `review_sha256`, `spend_control_sha256` | Lowercase SHA-256 of the independent review and spending-control evidence |

Verify these documents and project ownership manually. The binding checks the plan digest, fields, key match, SDK version and location. A hash cannot certify who approved the plan or prove the provider enforces spending limits.

## Future command — do not run in Phase 5C

Only after approval, have a trusted launcher supply `E2B_API_KEY` and `APPROVED_PLAN_SHA256`, the independently approved digest of the exact file bytes. Never derive approval automatically from the file at dispatch. No other `E2B_*` settings are accepted beyond the key and the retry switch below.

```sh
E2B_CONNECTION_RETRIES=0 .venv/bin/python3.12 -E -s -B -m evolve.e2b_smoke --live --approve-sha256 "$APPROVED_PLAN_SHA256"
```

1. Reserve one launch and 10,000 USD micros before provider access. A 29 s local window leaves one second for bookkeeping within 30 s. Each control call has a 2 s SDK timeout and at most 3 s of local waiting. Keep 6 s for cleanup. The SDK may issue a [health read on transport failure](https://github.com/e2b-dev/E2B/blob/67221bb43a8e1acb4c2eeeafa48ecc04cae3a670/packages/python-sdk/e2b/envd/rpc.py#L163-L188). Never retry the command or creation.
2. Require the [network controls](https://docs.e2b.dev/network/internet-access), 10 s [kill-on-expiry lease](https://docs.e2b.dev/sandbox/auto-resume), no auto-resume, matching ID, domain, template, envd and sizing. Run `["/usr/bin/printf", "%s\\n", "evolve-smoke-v1"]` by [direct argv](https://github.com/e2b-dev/E2B/blob/67221bb43a8e1acb4c2eeeafa48ecc04cae3a670/packages/python-sdk/e2b/sandbox/commands/main.py#L44-L60) as `user`, without stdin. Require exactly the marker plus LF, clean stream end, zero exit and no stderr or PTY within 2 s.
3. Inspect `runs/phase-5c-smoke/`. The ledger, `intent.json`, `identity.json` when known and `report.json` remain local. Each JSON file is capped at 8 KiB. Exit 0 requires the exact marker, kill acknowledgement and a separate lookup returning absence. Exit 1 indicates refusal or failure. Exit 2 indicates incorrect invocation. No exit code settles billing or proves physical shutdown.

## Recovery

Never rerun, delete the directory, switch checkouts to retry or target a guessed ID. A local timeout stops waiting and an in-flight call can still complete. On loss, expiry remains provider-managed. Preserve the hold and reconcile the exact project, request, time and ID against [lifecycle events](https://docs.e2b.dev/sandbox/lifecycle-events-api) and usage in the console. Capture kill time and reason within the default seven-day window. Escalate a running or unidentifiable instance to the provider and operator immediately. Do not reconnect or extend it. Keep further work blocked until independent review of disposition and charges. The binding has no automatic settlement or recovery mode.
