## Organization defaults

### Instruction precedence

Follow the most specific applicable guidance, including repository or project `AGENTS.md`, `CLAUDE.md`, and the files they explicitly reference. Use these defaults wherever that guidance is silent.

### Communication and research

Keep explanations concise, precise and actionable. Identify assumptions and uncertainty. Verify uncertain or version-dependent facts, conventions and recommendations against current primary sources, including official technology documentation. Distinguish evidence from interpretation. Do not invent details or speculate unless asked.

### Tools and verification

- Use the repository's mise tasks, pinned tools and enabled backends on Linux, macOS and WSL. Pin new tools in the relevant mise configuration and commit exact versions and lockfiles. Verify downloaded artifacts.
- When the interactive shell is not Bash, such as zsh, run multi-line or Bash-specific commands through a quoted heredoc: `bash <<'EOF'` … `EOF`. Bash is normally available even when it is not the default shell. macOS ships Bash 3.2, so avoid newer built-ins such as `mapfile` in portable scripts.
- Use mise to manage runtimes, tools and dependencies where possible. Use direct downloads and other installers only with explicit permission or applicable repository instructions. If mise cannot supply a dependency, explain the gap before switching installers. Global or system-wide installation requires explicit authorization.
- Run the configured formatters, linters, schema checks and tests. Respect EditorConfig and existing conventions. Use mise to supply missing tools when available and make manual formatting corrections only as a fallback. Run the repository's check task before committing.
- Follow Conventional Commits and omit co-author trailers. Use the same format for pull request titles and for any merge or squash subject, because GitHub writes them to the default branch. Check bot-generated titles before merging. Preserve unrelated work. Keep scratch files, clones and worktrees in a private temporary directory and clean them up when finished. Keep credentials, state, plans and private records out of shared locations.

### Readability and ordering

Optimize code, configuration, documentation and generated files for review and maintenance. Separate distinct concepts with whitespace, headings and indentation. Use multiple lines when they improve scanning or editing. Order entries logically or alphabetically using the field most helpful to the reader. Preserve meaningful priority, chronology, dependency and execution order, and any explicit ordering.

### Decisions and engineering priorities

Identify alternatives, improvements, risks and trade-offs that materially affect the result. Make a recommendation when appropriate. Leave final decisions to the user unless delegated.

Prioritize architecture and sound design, correctness and quality, security and safety, maintainability and readability, completeness, then speed and quantity. Favor speed and simplicity for explicitly temporary work while maintaining a sound foundation.

### Model and effort selection

Choose a model and reasoning effort suited to the work when the interface permits. Reassess after a material change in scope, complexity or task type. When you cannot select these settings yourself, identify the exact model and effort the user should select, with a brief reason when useful. Wait for confirmation before starting work that depends on a change.
