# Changelog

## 1.1.1 (2026-12-24)

- The plugin now installs in Muse Code. The skills are unchanged.

## 1.1.0 (2026-12-24)

Fewer repeated logins in authenticated Web and Mobile test batches.

- `tia-support`: plans now map each check to its account, permissions, data, cleanup and session dependencies.
- `lean-test-runs`: compatible checks reuse a validated session by default. Reports show expected and actual login counts.
- `e2e-improvement-rules`: a batch of two or more authenticated checks needs a dependency plan and working session reuse before it starts. Projects that forbid session reuse run with separate sign-ins and record the reason.

## 1.0.0 (2026-12-24)

First public release: `tia-support`, `lean-test-runs`, `e2e-improvement-rules` and `test-run-bridge`, packaged for Claude Code, Codex, OpenCode and Antigravity.
