---
name: lean-test-runs
description: Choose how to run required tests with the least time and resource use. Use before planning, running or repeating unit, integration, API, contract, visual, performance, browser or device checks, when changing runners, or when agents share results, compute, containers or busy environments.
---

# Lean test runs

Use `tia-support` to determine which checks apply to the target and stage. Consume that plan through the project's runner. Use `e2e-improvement-rules` to coordinate expensive end-to-end checkpoints. If the project has no runner, result store or lock of its own, launch local runs through `test-run-bridge`. Keep explicit user requests and mandatory gates intact.

**Permission comes first.** The current user request, then the project's rules (`AGENTS.md`, `CLAUDE.md`, testing docs) decide whether a check may run now, who may run it, where, and through which wrapper. This skill only makes a permitted run cheaper. Report a check that is not permitted as not run, with the reason. Do not count it as passed and do not replace it silently with a cheaper one.

## 1. Choose the least expensive proof

Check the project plan and existing results before starting services. For optional feedback, prefer the fastest check that exercises the behavior. A renamed form helper may need a type check and one unit spec. A changed browser interaction needs evidence from a browser. Lower-level passes cannot replace required higher-level checks.

If there is no planner, trace the actual change and consumers as described in `tia-support`. For an impact preview, stop before execution.

## 2. Reuse verified successes across agents and sessions

A receipt is a record of a successful check with verifiable inputs and provenance. Consult the project store before launching work. Match the test ID and variant, code and dependency fingerprints, test logic, fixtures, configuration, platform, runtime, freshness and stage policy. Honor any exact-tree requirement and mandatory repeats. A commit name or another agent's summary alone is insufficient. Reject results from another project or run and incomplete batches. Stricter smoke and release rules still apply. These are the reuse rules for all the test skills.

Read failures before retrying. After a fix, replan and run failed checks plus newly affected or invalidated checks. If two of sixteen device flows fail, reuse the other fourteen only if the fix leaves their evidence valid. Follow project retry rules for transient failures and retain failed attempts.

## 3. Coordinate before spending resources

- Look up matching work by project, target inputs, check, variant and runtime. Join an equivalent run or wait for its result. Revalidate the receipt against the current target after waiting. If it fails or disappears, inspect its status and claim only outstanding work.
- Use the runner's atomic claim or lock when available. Otherwise coordinate one owner explicitly. Check again for completed work after acquiring ownership. Give independent attempts separate output paths. Publish complete results atomically for the tested snapshot.
- Serialize access to a shared device, mutable database, port or deployment. Check ownership before recovery. Never take over a live run. Release only your own resources. Parallelize independent work with isolated state.

## 4. Budget local and CI resources

Use available CPU, memory pressure, battery or power state, Docker limits and current workloads to size concurrency. Count workers across agents, parallel jobs and nested runners. On battery or under memory pressure, reduce workers, batch changes and defer optional heavy checks. Avoid starting Docker or a browser for pure unit tests. Reuse a healthy service only when its version, configuration and test isolation match.

Use existing project budgets for time, flow count and CI capacity. Batch expensive work at a checkpoint. A budget may limit optional sampling. If required checks cannot fit, report the constraint and use the permitted escalation. Keep every unmet requirement visible. Run a full suite when required or justified and authorized by project policy.

## 5. Avoid repeated transactions

Exercise a transaction once per distinct behavior. For an appearance-only variant, restore the appropriate state and inspect the screen instead of repeating account creation, payment or SMS verification. Use approved APIs, seeds or fixtures for prerequisites. Keep the actual interaction when the test covers that path, including variants with different behavior.

## 6. Start from known state

Apply the mandatory role-based batch preflight in `e2e-improvement-rules` §4 before launching multiple authenticated checks or variants. Reuse validated sessions by default for compatible checks, unless the project's rules forbid it. A flow must work alone and in sequence. Establish a session on demand when running alone.

- Group by environment, base URL, platform and isolated browser or device context, account, role and effective permissions, including tenant where relevant. Authenticate once per compatible group. Reuse across screens, locales, themes and viewport sizes when these leave the session compatible.
- Validate identity, permissions and freshness cheaply before reuse. Reset scenario data independently. Invalidate on logout, expiry, revocation or incompatible identity or permission changes. Re-establish only the affected session when allowed. Never hide a failed authentication assertion by signing in again.
- Authentication tests start clean. Require a concrete behavioral, isolation or project-policy reason for each reset or repeated login. Report expected and actual login counts, deviations and reasons. Keep secrets and session material out of receipts.

## 7. Invalidate by behavior

Separate orchestration from test inputs. Verify a reporting-only change with a small runner check and compare plans before and after. Changes to assertions, fixtures, dependencies, browser settings or launch behavior invalidate affected results. Never edit receipts to preserve a pass.

## 8. Close the loop

For expensive work, state the selected checks, owner and expected cost using available measurements. After execution, record the tested snapshot, actual runtime, outcome and evidence path through the project tooling. Distinguish executed, reused, deferred, failed and missing checks. Report actual savings only when measured. Feed mapping gaps back to `tia-support` and keep unexpected work out of the current scope.
