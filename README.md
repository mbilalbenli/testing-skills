# Testing Skills

Four agent skills that help coding agents run the right tests, once, without freezing the machine. They work in Claude Code, Codex, OpenCode, Antigravity and Muse Code.

| Skill | What it does |
| --- | --- |
| `tia-support` | Test impact analysis. Finds which tests a change affects, explains why, and checks exactly what is staged before a commit. |
| `lean-test-runs` | Picks the cheapest sufficient proof and sets the rules for reusing earlier passes. |
| `e2e-improvement-rules` | Plans end-to-end, browser and device runs. It asks for permission where the project requires it and avoids duplicate runs and repeated logins. |
| `test-run-bridge` | Launches a local check with a machine-wide lock, a timeout, a resource check and pass records that agents and worktrees share. |

They ship as one plugin because they refer to each other. Project rules such as `AGENTS.md` and `CLAUDE.md` always take precedence over the skills.

## Install

### Claude Code

```text
/plugin marketplace add mbilalbenli/testing-skills
/plugin install testing@testing-skills
```

### Codex

```sh
codex plugin marketplace add mbilalbenli/testing-skills
codex plugin add testing@testing-skills
```

### Antigravity

```sh
agy plugin install https://github.com/mbilalbenli/testing-skills
```

Antigravity installs straight from the repository. It has no separate catalog entry.

### OpenCode

Add the catalog to `skills` in `~/.config/opencode/opencode.json`, then restart OpenCode:

```json
{
  "skills": ["https://raw.githubusercontent.com/mbilalbenli/testing-skills/main/plugins/testing/skills/"]
}
```

This needs OpenCode 2. The address follows `main`. To stay on one release, replace `main` with a tag such as `v1.1.1`.

### Muse Code

```sh
muse plugins marketplace add testing-skills https://github.com/mbilalbenli/testing-skills
muse plugins install testing@testing-skills
```

### Any other client

Copy the four folders in `plugins/testing/skills/` to the client's skill folder, for example `~/.agents/skills/`.

Install them one way per client. OpenCode, Codex, Antigravity and Muse Code also read `~/.agents/skills`, so a copy there plus a plugin shows every skill twice.

## Use

Ask in your own words, for example:

- "Which tests does this change need, and why?"
- "Do my staged changes pass the tests?"
- "Run the checks that are still missing, but don't freeze my machine."

`test-run-bridge` includes a script that you can also call yourself:

```sh
python3 scripts/testrun.py probe                                   # load, memory and lock state
python3 scripts/testrun.py run --id unit --heavy -- npm test       # run once, or reuse a valid pass
python3 scripts/testrun.py run --id unit --staged -- npm test      # test only what is staged
python3 scripts/testrun.py status                                  # what is valid, stale or interrupted
```

## Requirements and limits

- The script needs Git, Python 3.9 or later, and Linux or macOS. It does not run on native Windows. The written guidance works anywhere.
- It has no dependencies and makes no network requests. It runs only the commands you give it.
- Records and logs stay on your machine in `~/.local/state/test-run-bridge`. They contain the command line and its output, so keep secrets out of both.
- A recorded pass is local feedback. It does not replace CI.
- If the script itself is killed with `SIGKILL`, the command it started keeps running without the lock. `status` reports it.

## Development

Edit the skills in `plugins/testing/skills/`. The client manifests and the OpenCode catalog are generated, so change them in `scripts/build_manifests.py`.

```sh
python3 scripts/build_manifests.py
python3 -m unittest discover -s tests
python3 -m unittest discover -s plugins/testing/skills/test-run-bridge/tests
```

For a release, raise `VERSION` in `scripts/build_manifests.py`, add a [changelog](CHANGELOG.md) entry and tag the commit.

## License

[MIT](LICENSE)
