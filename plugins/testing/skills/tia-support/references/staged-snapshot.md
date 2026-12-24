# Verify exactly what is staged

Use this when a pre-commit check must see the staged content only. The working tree may hold unstaged hunks, so running checks there can pass on code that is not being committed.

## Shortest way

If the project has no pre-commit runner of its own, use the script of the `test-run-bridge` skill. It exports the index, runs the command there, binds the result to the staged tree and removes the copy.

```sh
python3 <test-run-bridge>/scripts/testrun.py run --id unit --staged -- \
  sh -c "npm ci --offline && npm run test:unit"
```

The copy has no installed dependencies, so the command installs them first. Leave that part out if the project has none. "What the export lacks" below has more on this. The rest of this page is for doing it by hand or inside a project's own runner.

## Export the index by hand

Run from the repository root.

```sh
dir=$(mktemp -d)
git checkout-index --all --prefix="$dir/"     # the trailing slash is required
```

This reads the index and writes only to `$dir`. The index, working tree and `git status` stay as they were, so there is no need for `git stash`, `git add` or a reset. Inside a hook, Git sets `GIT_INDEX_FILE` for `git commit <path>` and `git commit -a`. Leave it set for this command so the export matches the commit being made.

Run the affected checks with `$dir` as the working directory. Afterwards remove that directory only: `rm -rf -- "$dir"`.

## What the export lacks

- **Installed dependencies.** Prefer an offline install from the lockfile in `$dir`, for example `pnpm install --offline --frozen-lockfile`, `flutter pub get --offline` or `dotnet restore`. Linking the existing `node_modules` is acceptable only for a single-package repository whose manifests and lockfile have no unstaged changes. In a workspace those links lead back to the working tree and bring the unstaged code in again.
- **Ignored files** such as `.env` and generated code. Generate what the check needs. Report a check that needs a real secret as a gap instead of copying the secret.
- **Git metadata.** `$dir` is not a repository. A check that calls Git needs another method or gets reported as a gap.
- **Submodule contents.** They are not exported.

A file added with `git add -N` appears as an empty file, because its content is not staged yet.

## Bind the result

The tested target is the tree of the index. Record it with `git write-tree`, which stores the tree object without changing what is staged. If `git write-tree` gives a different ID when the checks finish, the result belongs to the earlier content. Plan again for the new one.

If you cannot isolate the content, say so and report the check as unverified for this commit. A pass from the mixed working tree is feedback, not pre-commit evidence.
