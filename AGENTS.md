# herdr-autoname Repository Instructions

Community toolkit for the Herdr desktop app: a zero-dependency tab auto-naming daemon (`bin/herdr-autoname`) paired with a compact two-line Agents sidebar mod (`mods/agents-cards/`) that surfaces full task titles and `hc` terminal IDs.

## Definition of Done

- Before declaring a writing turn done, run `python3 -m unittest discover -s tests -v` (and `herdr-app check mods/agents-cards` when `herdr-app` is installed) and require exit code `0`. Skip checks on read-only turns.

### Git & Parallel Worktrees

- Treat `main` as the single source of truth (trunk-based): cut short-lived feature branches directly from `main` (do not chain feature branches), merge back to `main`, delete merged branches, and push `main` regularly once a remote is configured.
- Keep small doc or config edits in the coordinator on the current branch; do not spawn a subagent or `git worktree` just to edit docs.
- Read-only subagents share the working tree. Give each code-writing subagent its own `git worktree` and temporary branch (`wt/*` or `subagent-*`) under `.worktrees/<name>` rather than sibling directories outside the repo. Keep concurrent writers in separate worktrees.
- Commit each self-contained green step on the current branch with explicit paths (`git add <paths>`); avoid `git add .` when unrelated edits exist.
- Worktree subagents report their branch, commit SHAs, and verification summary. The coordinator integrates by SHA (`git merge` or `git cherry-pick`), verifies on `main`, and removes the temporary worktree and branch. Run `./scripts/worktree-tidy` (read-only by default; `--apply` prunes stale metadata and merged `wt/*` / `subagent-*` branches safely) for periodic hygiene.

## Rule ↔ Enforcement Matrix

| Rule | Enforcement Mechanism |
| --- | --- |
| Local caches, worktrees, and archived code stay out of Git and default search | `.gitignore` (`/.worktrees/`, `/.harness/`) and `.ignore` (`archive/`, `.worktrees/`, `.harness/`). |
| Trunk-based Git flow, worktree isolation for writers, commit each green step | `prose-only` workflow discipline, supported by `./scripts/worktree-tidy`. |
| Automated checks, lints, ratchets, and turn-end hooks | Add via the `repo-harness` skill once project code and checks take shape. |
