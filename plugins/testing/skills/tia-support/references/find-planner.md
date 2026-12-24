# Find the project's planner and test commands

Projects name these differently, so search by meaning. Stop when you have the command that plans, the command that runs and the rules about who may run what.

1. **Rules.** Read `AGENTS.md`, `CLAUDE.md` and the testing docs, including those in the affected package. Look for a single test entry point, limits on E2E or device runs, who may run tests, and wrappers for heavy jobs. Then check the project's own skills in `.agents/skills` and `.claude/skills`.
2. **CI.** The workflow usually calls the real planner with working arguments.

   ```sh
   grep -rnE 'affected|impact|\btia\b' .github/workflows
   ```

3. **Declared commands.** Look in `package.json`, `Makefile`, `justfile`, `Taskfile.yml` and `melos.yaml` for `affected`, `impact`, `tia`, `plan`, `status` or `gate`.
4. **Files.** A planner may have no declared command.

   ```sh
   git ls-files | grep -iE '(^|[/_.-])(affected|impact|tia|test-?(map|plan|select))([/_.-]|$)|(^|/)(tools?|scripts?|ci|qa)/([^/]+/)*(tests?|planner|select)\.(m?js|ts|py|dart|sh)$'
   ```

   Ignore the planner's own tests, corpora and reports in the results.

## Before running what you found

- Read its header, usage text or argument parser. Some planners need a prepared input such as a changed-files list or a base and head commit. Confirm that the planning mode starts nothing.
- A file with "impact" or "TIA" in its name may only measure or report. The planner is the one whose output the test runner or CI consumes.
- Note its granularity. A planner that selects whole suites cannot justify skipping single tests inside them.
- If the planner fails or does not cover the changed area, say so and trace that area by hand.

## If there is none

Use what the build tool already knows. These commands list and do not run tests.

| Tool | Command |
| --- | --- |
| Turborepo | `turbo run test --affected --dry=json` |
| Nx | `nx show projects --affected --with-target test` |
| Jest | `jest --listTests --findRelatedTests <changed files>` |

Otherwise follow imports, contracts and callers from the diff as described in the main skill. Do not build a planner as a side effect of another task. Suggest it once if repeated work shows the need.
