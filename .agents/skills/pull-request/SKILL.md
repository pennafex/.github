---
name: pull-request
description: Commit changes and open or update a GitHub pull request in a Pennafex repository. Use when asked to commit, push, open a pull request, or write its title or description.
---

# Commit and open a pull request

1. Inspect `git status` and the full diff. Keep unrelated work out of the change. On the default branch, create a branch named `<type>/<short-topic>` first.
2. Run `mise run check` and fix failures. If a check can't run locally, say which one and why.
3. Commit with a Conventional Commit subject, such as `fix(ci): restore the pinned workload set`, and a blank line before any body. Leave out `Co-authored-by` trailers and other agent attribution. `mise run agents:commit-message <file>` validates a message file.
4. Push the branch and open the pull request with `gh pr create`. Use a Conventional Commits title, because it becomes the squash subject on the default branch. Describe what changed and why, how you verified it, and any follow-up or deployment step. Leave out agent attribution.
5. Follow the checks with `gh pr checks --watch`. Read a failure with `gh run view <run-id> --log-failed`, fix it and push again. Leave merging to the reviewers unless asked.
