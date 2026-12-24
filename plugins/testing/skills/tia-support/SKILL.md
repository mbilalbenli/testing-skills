---
name: tia-support
description: Use Test Impact Analysis (TIA) when planning or making a feature, fix, refactor, test, configuration or schema change to identify affected tests before editing and verify scope afterward. Use for uncommitted changes, commit and push checks, CI/CD evidence reuse, test mapping, missed regressions and excessive selection. A routine change needs only a lightweight impact check.
---

# Test impact analysis

Decide **which checks are required and why**. Use one planner and one versioned dependency map across environments. Stage policy determines what runs and which prior results count. Analysis alone never authorizes installing hooks, publishing data, scheduling jobs or changing release gates. Use `lean-test-runs` for execution cost, `test-run-bridge` to launch and record local runs when the project has no runner of its own, and `e2e-improvement-rules` for browser, device, full-stack or deployed checkpoints.

## Whose rules win

The current user request comes first, then the project's rules (`AGENTS.md`, `CLAUDE.md`, testing docs), then this skill. A plan says which checks matter. It never grants permission to run them. Before launching anything, check whether the project allows that kind of check now, who may run it and where. If a check is not permitted, leave it out, list it as **not run** with the reason and the command, and keep it outstanding.

## Everyday development

1. **Before editing**, read the relevant project rules and find its impact planner, test discovery and verification commands. If they are not obvious, follow [find-planner.md](references/find-planner.md). Trace the intended behavior to its functions, consumers and existing tests. Identify the cheapest check that could catch the regression and any required integration coverage. A short dependency trace is enough for a small change. Keep explicit user requests for specific tests intact.
2. **While designing**, keep business rules independently testable, isolate external effects at existing boundaries and cover contracts where consumers meet. If a small edit selects hundreds of tests, trace shared setup, broad imports and real consumers before narrowing. Preserve genuine dependencies. Record unrelated design issues through the project's backlog process without expanding the change.
3. **After editing**, refresh the plan from the actual diff. Use the project's preview command for impact questions. Discovery may enumerate tests. A preview must leave test bodies, containers, CI, receipts and pending work untouched. Report the target, affected checks, reasons and uncertain coverage. Stop there for a preview request.
4. **For verification**, use the project's command for outstanding checks. Keep required format, type, lint, UI, smoke and release checks. Separate runs, valid reuse, mandatory repeats and outstanding work. Report failures and gaps independently.
5. **Without a planner**, use the build tool's own affected listing where one exists (see [find-planner.md](references/find-planner.md)). Otherwise inspect the relevant diff, discovery, imports, contracts and callers directly. Include owning suites for unknown links. Explain uncertainty. Keep new infrastructure outside routine analysis.

## Dependencies for role-based batches

For multiple authenticated Web or Mobile checks or variants, include session dependencies in the impact plan before execution. Map each check to its actor, required authorization state, prerequisite data, mutations, cleanup and any transition that requires fresh authentication. Identify shared setup, ordering constraints, invalidation points and safe reuse groups. Include all actors in multi-account journeys. Do not make a test depend on an earlier test having passed.

Provide these inputs to the required preflight in `e2e-improvement-rules` §4. Flag unknown dependencies as unresolved. Preserve the selected IDs, mandatory repeats and evidence requirements when optimizing execution order. Reusing a login supplies setup only and never counts as a test result.

## Select the right snapshot and policy

Bind the diff, dependencies, inventory and execution to the same immutable target. If inputs change during a run, keep evidence tied to the original target and replan for the new one. Never modify the user's index or discard edits to obtain a snapshot.

| Stage | Decision |
| --- | --- |
| Editing | Inspect staged and unstaged changes separately, including partial staging, deletions and renames. Include relevant untracked files. For example, combine `git diff --cached`, `git diff` and `git ls-files --others --exclude-standard`. Analyze the actual resulting working tree against the intended base. |
| Save | Only use an opted-in watcher. Coalesce rapid saves and select affected fast checks. Track expensive checks for the checkpoint. |
| Pre-commit | Compare the index with HEAD or the empty tree for an initial commit. Verify the exact staged contents in isolation. Exclude unstaged hunks and untracked files. Export the index to a temporary folder as shown in [staged-snapshot.md](references/staged-snapshot.md). If isolation is unavailable, report the gap. |
| Pre-push | Plan against the proposed commits and the project's remote base. Identify missing, stale or incompatible results for each target. Apply the push policy independently of any dirty working tree. |
| Pull request | Use the CI-selected base and tested tree. Verify affected checks and mandatory gates in the trusted environment. Local passes alone cannot satisfy CI or release gates. |
| Main | Reuse trusted PR results only where policy permits and the tested tree, relevant inputs, runtime and required checks match. Run remaining checks and mandatory repeats. |
| Deploy | Bind evidence to the artifact and target environment. Preserve required approvals, smoke checks and post-deploy verification. |
| Periodic audit | Use an authorized independent run to score a frozen prediction before updating the map. Respect project restrictions on full runs. |

## Read more only when the task needs it

A routine change in the working tree needs nothing beyond this page.

| Task | Read |
| --- | --- |
| The planner or test command is not obvious | [find-planner.md](references/find-planner.md) |
| A pre-commit check on partly staged work | [staged-snapshot.md](references/staged-snapshot.md) |
| Merging local and CI observations into the dependency map | [map-sync.md](references/map-sync.md) |
| Building, changing or reviewing a planner, its map or its reuse rules | [planner-design.md](references/planner-design.md) |
| Scoring a selection against an independent run, a missed failure or suspected over-selection | [audit.md](references/audit.md) |
