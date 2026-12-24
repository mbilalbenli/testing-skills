# Design or audit a planner

For advice, inspect and report. For implementation, extend the existing planner and its tests where feasible. Inspect CI definitions, discovery, stage policy, the evidence store and a representative run. Separate queue, setup, build, test, evidence processing and deployment costs. Keep thresholds, trust boundaries, retries and mandatory checks project-specific.

Derive inventory from each runner's discovery, including parameters, variants and generated tests. Give each runnable case a stable qualified ID. Distinguish observation precision from the granularity the runner can select.

## Build and update the map

1. Compare the actual base and target trees. Follow renames, deletions and removed dependencies using both revisions. Include test code, fixtures, shared helpers, generated code, schemas, migrations, runtime configuration, dependencies and relevant infrastructure.
2. Join static dependencies with observations recorded per test. Use existing compiler and runner graphs, source-mapped browser execution, route templates, message dispatch, instrumented handlers and storage dependencies where available. Trace asynchronous work across processes with isolated test and attempt identities. Mark unresolved links explicitly.
3. Keep the evidence precise. A loaded bundle, an executed function, an HTTP request, an executed handler and an assertion establish different facts. Trace spans establish instrumented operations. Method or branch coverage needs corresponding instrumentation. Avoid attributing shared setup or concurrent requests to the wrong test.
4. Store provenance for each link, including source revision, test identity, relevant configuration, recorder version, observation kind, freshness and completeness. Keep only needed identifiers and normalized paths. Exclude tokens, request bodies, personal data and raw URL parameters.
5. On each eligible change, recompute affected links. Merge trustworthy positive observations incrementally. Absence from a partial run cannot remove a link. Retire links only with evidence such as verified deletion or sufficiently complete, compatible independent observations. Reject incompatible, stale or untrusted evidence for narrowing. Keep a recoverable previous map.
6. For new or unknown code, use the smallest justified conservative scope. Consider owning suites, contracts and transitive consumers. Make manual exceptions narrow, explain their rationale and define when to revisit them. Preserve architectural boundaries when splitting files.

## Select, reuse and explain

- Form the candidate union before applying policy. Include required checks, changed or new tests, detected consumers and required repeats. Freeze the candidate list, final selection, reasons, exclusions and map version before seeing results. Shards must consume that same plan.
- Report any sampling and the tests it leaves out. Preserve required checks. If a budget conflicts with them, surface the conflict. A cap cannot establish completeness. Follow the project's allowed escalation when evidence is weak. If full runs are restricted, respect the restriction and report outstanding uncertainty.
- Decide evidence reuse separately from selection. A pass counts only for matching inputs, test, platform, runtime and freshness. The full rules are in section 2 of `lean-test-runs`. Reconcile every selected ID with valid reused evidence or an actual execution. Reject missing, duplicate and unexpected results.
- Explain both inclusion and exclusion with a traceable chain. For example, a changed handler is linked to a message, an endpoint and two observed scenarios. List additional fallback cases separately.
- Preserve assertions, isolation and release checks. Avoid suppressing collector errors, widening timeouts to hide failures, or treating missing evidence as a pass. A collector failure must disable any narrowing that depends on it.
