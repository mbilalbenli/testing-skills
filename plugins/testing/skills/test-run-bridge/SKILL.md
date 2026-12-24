---
name: test-run-bridge
description: Launch local tests, lint, type checks and builds with a machine-wide lock, timeout, resource check and pass records shared by agents and worktrees. Use before any heavy or long local check, when several agents or worktrees share a machine, when a run hangs, was interrupted or would repeat a pass, and when a project has no test runner, result store or lock of its own.
---

# Test run bridge

The other test skills decide. `tia-support` picks the checks, `lean-test-runs` sets the reuse and cost rules, and `e2e-improvement-rules` covers permission and coordination for E2E. This skill carries out one approved local run safely with `scripts/testrun.py`.

## 1. Use the project's own tools first

The current user request comes first, then the project's rules (`AGENTS.md`, `CLAUDE.md`, testing docs), then this skill. It never authorizes a run.

| The project has | Do this |
| --- | --- |
| A test entry point with its own records | Use only that. Do not wrap it or keep a second set of records, because the two would disagree. |
| A required wrapper for heavy jobs | Use that wrapper as documented. |
| A test command and nothing else | Launch it through `testrun.py`. |
| A rule against this kind of run, or against you running it | Do not run it. Report it as not run. |

To locate these, use `references/find-planner.md` in the `tia-support` skill.

## 2. Look at the machine before heavy work

Do this before a suite, build or browser run, or when other jobs are active. Skip it for a check that takes a few seconds.

```sh
python3 <this skill>/scripts/testrun.py probe
```

It reports cores, load, free memory, swap, memory pressure, battery, the limits of Docker's virtual machine and the heavy-job slots in use. It starts nothing, not even Docker.

- Pass `suggested_workers` to the runner, for example `vitest --maxWorkers=4`. It is an estimate for one job, so divide it among jobs that run together.
- Size container work by `docker_vm`. On a Mac, Docker often gets far less than the machine has. `null` means no separate limit was found, which is normal on Linux.
- `battery: null` means a machine without its own battery. Mouse and headset batteries are ignored.
- With `memory_pressure: true`, run one job at a time and postpone optional checks. Trust this value over the separate figures. A Mac can show plenty of free memory while it is swapping, and on Linux a large swap figure alone can be harmless.

## 3. Run

```sh
python3 <this skill>/scripts/testrun.py run --id web/unit --heavy \
  --input apps/web --input packages/shared --runtime "node --version" \
  --timeout 900 -- pnpm --filter web test
```

| Option | Use |
| --- | --- |
| `--id` | A stable name that includes the variant, such as `login/chrome`. |
| `--heavy` | For lint, type checks, builds and suites that use much CPU or memory. The jobs queue machine-wide. |
| `--input` | What the check depends on, including shared code, fixtures and test configuration. Leave it out when unsure. The whole repository then counts, which repeats more but never reuses a wrong pass. Dependency manifests are always included. |
| `--staged` | Before a commit, test exactly what is staged in a temporary copy. Your index and files stay as they are. The copy has no installed dependencies, so include the install, for example `-- sh -c "pnpm install --offline --frozen-lockfile && pnpm test"`. |
| `--runtime`, `--env` | Runtime versions and environment variables that can change the result. |
| `--resource` | A phone, database or port that only one run may use at a time. |
| `--timeout`, `--wait` | Limits for the command (default 25 minutes) and for all lock waiting (default 40 minutes). |

Let the call block, or run it in the background and wait for its completion notice. Do not start a second copy while the first has not returned. If your shell tool has a shorter limit than the timeout, use the background. Full output goes to the log file. The last line is a JSON result.

| Result | Exit | Meaning and next step |
| --- | --- | --- |
| `passed`, `reused` | 0 | Valid for the current inputs. Report reused passes as reused. |
| `failed` | the command's code | Read the log, fix the cause, run again. |
| `failed_before` | 3 | These exact inputs already failed, so nothing ran. Read that log. For a transient cause, add `--retry-reason "<cause>"`. After three failures the inputs must change. |
| `inputs_moved` | 4 | The files changed during the run, so the pass proves nothing about the current state. Stop the edits and run again. |
| `inputs_changed_while_waiting` | 4 | Nothing ran. Plan again. |
| `usage_error` | 64 | Fix the arguments. |
| `lock_not_obtained` | 75 | Nothing ran. Wait and retry. Never start the command without the lock. |
| `timeout` | 124 | The command and its children were stopped. Find out why before raising the limit. |
| `interrupted` | 130 | See section 4. |

A command can use the same exit codes itself, so trust the JSON line.

Use `--force "<reason>"` only for a mandatory repeat or a check that depends on something outside its inputs, such as a live service. **A machine that already has a wrapper** for heavy jobs needs one shared lock, or the two will run jobs at the same time. Name the wrapper's lock file in `~/.config/test-run-bridge/config.json`. The wrapper must use `flock` or `lockf` on that file.

```json
{"heavy_lock": "/tmp/heavy-jobs.lock", "heavy_wrapper": "run-heavy"}
```

`heavy_wrapper` is optional. It stops a command from waiting for a lock that its own caller holds. Create or change this file only when the user asks for it.

Do not put secrets in the command or in test output, because both are saved on this machine.

## 4. Continue after an interruption

```sh
python3 <this skill>/scripts/testrun.py status
```

It shows each check as `valid`, `stale`, `expired`, `failed`, `timeout`, `inputs_moved`, `interrupted` or `running`.

1. Leave `running` checks alone. An identical run started now waits for that one and takes over its pass.
2. For `interrupted`, look at `possibly_alive_pgid`. Inspect the processes with `ps -o pid,pgid,etime,command -g <pgid>` and stop them only if they belong to your own run.
3. If the interrupted check creates accounts, orders, payments or messages, check what it left behind and restore the start state before repeating it.
4. Repeat the same list of commands. Valid passes are reused, so only the unfinished work runs.

A shell call that timed out, or a dropped SSH connection, may have left its job running. Check `status` before you start it again.

`left_running_pgid` in a result means the command ended but left a process behind, such as a build server or a forgotten dev server. Stop it if your run started it and nothing else needs it.

## 5. What the records are worth

Agents and worktrees of the same clone on this machine share them, in `~/.local/state/test-run-bridge` (or in `$TEST_RUN_STATE` if set). A pass is reused for 24 hours unless you set `--max-age`. The limits are:

- Files that Git ignores, such as `.env` or generated code, are not compared unless you name them with `--input`.
- They are local feedback. They do not satisfy CI, release or deployment gates, and other machines do not see them.
- Never edit a record to keep a pass. If a record looks wrong, run with `--force` and report the difference.

In the report, separate executed, reused, failed, interrupted and not-run checks.

After changing the script, run `python3 -m unittest discover -s tests` in this skill's folder.
