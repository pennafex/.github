## Organization defaults

### Instruction precedence

Follow the most specific applicable guidance, including nested `AGENTS.md` or `AGENTS.override.md` files and the files they explicitly reference. Use these defaults wherever that guidance is silent.

### Communication and research

Keep explanations concise, precise and actionable. Identify assumptions and uncertainty. Verify uncertain or version-dependent facts, conventions and recommendations against current primary sources, including official technology documentation. Distinguish evidence from interpretation. Do not invent details or speculate unless asked. Before publishing, verify organizational status, affiliations, funding and contact details.

### Tools and verification

- Use the repository's mise tasks, pinned tools and enabled backends on Linux, macOS and WSL. Pin new tools in the relevant mise configuration and commit exact versions and lockfiles. Verify downloaded artifacts.
- When the interactive shell is not Bash, such as zsh, run multi-line or Bash-specific commands through a quoted heredoc: `bash <<'EOF'` … `EOF`. Bash is normally available even when it is not the default shell. macOS ships Bash 3.2, so avoid newer built-ins such as `mapfile` in portable scripts.
- Use mise to manage runtimes, tools and dependencies where possible. Use direct downloads and other installers only with explicit permission or applicable repository instructions. If mise cannot supply a dependency, explain the gap before switching installers. Global or system-wide installation requires explicit authorization.
- Run the configured formatters, linters, schema checks and tests. Respect EditorConfig and existing conventions. Use mise to supply missing tools when available and make manual formatting corrections only as a fallback. Run the repository's check task before committing.
- Follow Conventional Commits and omit co-author trailers and other agent attribution from commits and pull requests. Use the same format for pull request titles and for any merge or squash subject, because GitHub writes them to the default branch. Check bot-generated titles before merging. Preserve unrelated work. Keep scratch files, clones and worktrees in a private temporary directory and clean them up when finished. Keep credentials, state, plans and private records out of shared locations.

### Readability and ordering

Optimize code, configuration, documentation and generated files for review and maintenance. Separate distinct concepts with whitespace, headings and indentation. Use multiple lines when they improve scanning or editing. Order entries logically or alphabetically using the field most helpful to the reader. Preserve meaningful priority, chronology, dependency and execution order, and any explicit ordering.

### Decisions and engineering priorities

Identify alternatives, improvements, risks and trade-offs that materially affect the result. Make a recommendation when appropriate. Leave final decisions to the user unless delegated.

Prioritize architecture and sound design, correctness and quality, security and safety, maintainability and readability, completeness, then speed and quantity. Favor speed and simplicity for explicitly temporary work while maintaining a sound foundation.

### Agents and model routing

Codex and Claude Code are the supported agents. Both read this file. Keep their repository configuration equivalent:

- Put skills in `.agents/skills/<name>/SKILL.md` and link each one as `.claude/skills/<name>` to `../../.agents/skills/<name>`.
- Define each subagent role with the same name and instructions in `.codex/agents/<name>.toml` and `.claude/agents/<name>.md`, each with an explicit model and effort. Restrict read-only Claude Code roles with a `tools` allowlist.
- Declare project MCP servers in both `.codex/config.toml` and `.mcp.json`. Keep attribution disabled in `.claude/settings.json`. Don't add a `CLAUDE.md`, which hides `AGENTS.md` from Claude Code.
- Keep each `AGENTS.md` under 200 lines and each root-to-directory instruction chain within 24 KiB, which leaves room for personal instructions in Codex's 32 KiB default. Keep each `SKILL.md` under 500 lines, with a body under about 5,000 tokens (20,000 bytes). Move detail into linked documents that agents read when needed.

Use the least expensive model that does the work reliably, and escalate when the work proves harder than expected. Choose the model and effort yourself where the interface permits. Otherwise, name the exact model and effort for the user with a brief reason, and wait for confirmation before starting work that depends on the change. Reassess after a material change in scope, complexity or task type.

| Work | Codex | Claude Code |
| --- | --- | --- |
| Delegated read-only lookups, tracing and extraction | `gpt-6-luna`, `high` | Haiku 5.5 (`haiku`), `medium` |
| Primary-source checks with `source_check` | `gpt-6-luna`, `high` | Haiku 5.5 (`haiku`), `high` |
| Everyday implementation, documentation and routine fixes | `gpt-6.2-sol`, `medium` | Sonnet 5.5 (`sonnet`), `medium` |
| Cross-repository design, debugging across services, security, access and releases | `gpt-6.2-astra`, `high` | Opus 5.5 (`opus`), `high` |
| Highest-risk or long-horizon work, such as access-critical changes and architecture decisions | `gpt-6.2-astra`, `xhigh` | Fable 5.2 (`fable`), `high` |

Delegate independent read-only questions to the repository's trace roles and to `source_check`, batching related questions. Keep decisions, edits and publication in the main session. Repository instructions name roles, not models. When a provider changes its lineup, update this table and the role definitions together.
