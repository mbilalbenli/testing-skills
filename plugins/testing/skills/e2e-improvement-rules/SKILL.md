---
name: e2e-improvement-rules
description: Plan and coordinate end-to-end (E2E), browser, device, full-stack and deployed verification across agents and CI. Use for features needing these checks, shared environments, repeated logins, costly verification loops, delegation briefs, E2E runners, evidence and release checkpoints.
---

# End-to-end verification

Coordinate the checkpoint. Use `tia-support` for affected scenarios, mandatory gates and evidence eligibility. Use `lean-test-runs` for resource budgets, ownership, isolation and reuse. Without a project runner or lock, use `test-run-bridge` for local launches and shared devices. Keep one plan across agents and environments with explicit policy for each stage.

## Get permission before any run

End-to-end, browser, device and deployed runs are slow and can touch shared systems, so many projects restrict them. This skill plans such runs. It never authorizes one.

1. Apply the current user request first, then the project's rules (`AGENTS.md`, `CLAUDE.md`, E2E docs), then this skill. If they conflict, the project rule beats every instruction below, including "run the outstanding set".
2. Find out whether this kind of run is allowed now, who may start it, on which environment or device, and through which command. Note what the project groups with E2E. Some also restrict real-database or live visual checks.
3. If the project requires an explicit request, only a request that names the run counts, in any language. If a phrase could also mean "check thoroughly", such as "uçtan uca bak", treat it as no permission and say which words would start the run. "Test it", "verify", "finish it", a mention in a plan or checklist, and permission from an earlier task do not count.
4. Without permission, continue with the checks that are allowed. Report each skipped one as **not run: needs an explicit request**, with the exact command, and keep its gate outstanding. Never present lower-level passes as its replacement.

*Example.* The project allows E2E only when the prompt names it, and the user writes "check the login fix". Run the affected unit and contract checks. Then report: "Login E2E not run. This project needs an explicit request. Command: `pnpm run e2e:local`."

If the user or the project has already given standing permission, for example to verify every change on a development environment or a test phone, use it within its limits and do not ask again.

If nothing is said about such runs, a targeted local run that the task clearly needs is fine. In that case ask before a run that touches a live or shared environment, sends messages, spends money or covers the full suite.

## 1. Define the checkpoint before editing

- Trace the affected user journeys, roles, screens, endpoints and upstream and downstream dependencies. Identify what only an integrated run can prove. Choose the required variants from acceptance criteria, project policy and actual consumers.
- Resolve blocking decisions together where possible. If visual approval is required, agree on representative previews before broad capture. Keep scope stable. Incorporate user changes and replan affected checks. Route unrelated findings through project backlog rules.
- Read current project status. Identify the target snapshot, environment, data setup, available device or browser, verification owner and budget. Keep unrelated runner work separate. If tooling blocks the task, isolate and verify its fix.

## 2. Batch expensive work

Use fast affected checks during development. Run a focused reproduction earlier when the failure requires a browser, physical device or deployed environment. Avoid triggering broad runs on each save.

At the checkpoint, refresh the impact plan for the final snapshot. Freeze selected IDs, variants, stage, map version, reasons and required repeats. Ask the runner for missing, stale, failed and deferred checks. Run the permitted outstanding set in one coordinated batch. Include required gates even if the diff is small. Full runs need an authorized reason.

After a failure, inspect logs, fix the cause and replan. Keep passes that are still valid under section 2 of `lean-test-runs`. Repeat failed and invalidated checks plus any newly required coverage. A shared fixture fix may affect previously passing flows.

## 3. Use the project's common entry point

Use the existing central command for plan, status and execution where provided. To locate it, use `references/find-planner.md` in the `tia-support` skill. Hooks and CI should call the same planner. If absent, use documented project commands with a single coordinated plan. Introducing a runner, modifying agent configuration or installing hooks requires that work to be in scope.

When building or reviewing a runner, preserve these behaviors.

- Default to a read-only preview. Separate discovery, selection and execution. Preview must leave receipts, queues, devices, deployments and services untouched.
- Derive runnable cases and variants from discovery. Check for new, unassigned and never-run scenarios. Assign sections by test entry or explicit ownership. Use transitive dependencies for impact and invalidation. Validate any cached inventory against current sources.
- Share the frozen plan with all shards. Partition by qualified ID and variant. Reconcile all expected results, including mandatory repeats, and reject duplicates, missing cases and unrelated attempts. Check an empty plan against inventory and receipt coverage before claiming completion.
- Where expensive runners require launch authorization, enforce it centrally with a scoped, short-lived grant. A manually set CI flag is insufficient. Keep private session state and local receipts untracked. Share only approved evidence through the project store.

## 4. Protect shared environments

Use one coordinator for the batch. Check active runs before provisioning. Join compatible work, then verify its results. Reserve shared devices, mutable data and deployment targets through the project's locking mechanism. Isolate ports, data, browser profiles and output paths for parallel shards. Keep a bounded device budget in minutes and flows. Prefer isolated local or CI databases for broad coverage over a shared remote tunnel.

Declare each scenario's start state. Start authentication flows clean. For opt-in reuse, bind sessions to environment, base URL, account and role, validate them cheaply and reset scenario data. Keep login secrets out of logs and artifacts.

## 5. Coordinate agents

The lead owns verification by default. Give each worker a narrow task, exclusions and expected return. Workers report their diff, affected scenarios and gaps. Limit their checks to permitted package-level verification. Keep builds, captures, deploys and shared E2E runs with the coordinator unless explicitly assigned to a single authorized owner. Inspect the actual diff and evidence before reporting. If reporting a worker model, use the verified runtime identity.

## 6. Preserve trust through release

- Local passes can save local work. They never satisfy CI, smoke or deployment gates. The stage table in `tia-support` says what counts for a pull request, main and deployment.
- Never transfer credentials or browser sessions as evidence.
- Keep independent audits separate from the selected run, as described in `references/audit.md` of `tia-support`. Return gaps, misses and repeated setup costs to the planner through the project process.

## 7. Verify runner changes and report evidence

Compare before and after plans and receipt validity on the same snapshot. Expect no unexplained differences for orchestration-only changes. Exercise the inverse with a product change, a test or fixture change and a real runtime setting. Confirm affected checks become outstanding. Fix misclassified inputs at the source. Preserve exact package-script targets. Stream large outputs or write them to a file.

For portability changes, verify with an empty store and a clean checkout on the CI platform when available. Check case sensitivity and missing local dependencies. If CI access is rate-limited, use existing logs or an equivalent authorized local reproduction. Avoid repeated polling.

Read current status and logs before reporting. State the tested target, executed and reused checks, outstanding gates, failures, evidence locations and any limits on verification. Separate observed causes from hypotheses.
