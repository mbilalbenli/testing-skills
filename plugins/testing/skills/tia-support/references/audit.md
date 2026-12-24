# Audit a selection independently

Use a previously frozen selection and an independent, comparable run. Prefer existing authorized full runs, held-out samples or controlled regression fixtures. Keep a new selector in shadow mode while validating it. Never let the map learn from the audit before scoring the prediction. Historical replay measures planned scope unless comparable outcomes are also available.

For a missed failure, reproduce the case, trace the first missing dependency or invalid reuse decision, and add a focused regression. For suspected over-selection, check setup, indirect consumers and assertion relevance before narrowing. A passing test alone cannot prove that it was unnecessary.

Test changes against realistic cases such as new and deleted paths, partial or failed recordings, stale evidence, unrelated changes, shared dependencies and a known failing consumer. Compare equivalent changes and runner capacity. Report elapsed time, total runner time, selection share, reuse, mapping gaps, collector cost and independently observed misses. State the denominator and separate measurements from estimates. With no observed failures, failure recall is unknown.

## Optional local audit

Prefer the repository's equivalent checker when available. Otherwise run `python3 scripts/audit_selection.py PLAN.json RUN.json` relative to the skill directory, the parent of this `references` folder. It reads two files locally and never runs tests. Use a shared snapshot fingerprint derived independently from the tested tree, relevant environment and inventory. Verify provenance and independence before using the tool. The script only compares supplied data.

Use the final selection **before** subtracting reused results. Include skipped tests and normalize retries per project policy. Preserve intermittent outcomes as `flaky`. A plan and an independent result might look like this.

```json
{"snapshot":"example-A","inventory":["api/save","ui/send"],"selected":["api/save"]}
```

```json
{"snapshot":"example-A","results":[{"id":"api/save","status":"passed"},{"id":"ui/send","status":"failed"}]}
```

This example reports `ui/send` as a missed failure. Exit 1 means an observed miss, even in a partial audit. Exit 2 means invalid or incomplete evidence without a known miss. Exit 0 means complete results with no observed miss. It does not certify a release. Missing results and statuses `skipped`, `cancelled`, `flaky`, `error` or `unknown` prevent a complete audit.
