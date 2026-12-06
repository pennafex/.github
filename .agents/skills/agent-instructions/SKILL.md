---
name: agent-instructions
description: Change this repository's agent setup for Codex and Claude Code. Use when editing AGENTS.md or .harness/repository.md, adding or changing skills, subagents, MCP servers or agent settings, or choosing the model a role uses.
---

# Maintain agent instructions

1. `AGENTS.md` is generated from the organization, project and repository layers. Edit repository rules in `.harness/repository.md`, with links relative to the repository root, then run `mise run harness:render`. Change shared layers and shared tools in the organization or project harness, then adopt the new release.
2. Keep repository rules short and specific to this repository. Don't repeat organization or project rules. Refer to subagent roles and skills by name, and keep model choices in their definitions. Agents may not read instructions past their limits: keep each `AGENTS.md` under 200 lines and the chain within 24 KiB, and each `SKILL.md` under 500 lines with a body under 20,000 bytes. Move detail into linked documents.
3. Add a skill as `.agents/skills/<name>/SKILL.md`, with a `name` that matches the folder and a `description` that says when to use it. Link it for Claude Code with `ln -s ../../.agents/skills/<name> .claude/skills/<name>`. Use front matter fields that both agents understand.
4. Define each subagent role twice, with the same snake_case name and instructions:
   - `.codex/agents/<name>.toml` with `name`, `description`, `model`, `model_reasoning_effort` and `developer_instructions`.
   - `.claude/agents/<name>.md` with `name`, `description`, `model` and `effort` in front matter and the instructions as the body.

   Choose the model and effort from the routing table in `AGENTS.md`. Give a read-only Claude Code role a `tools` allowlist, such as `Read, Grep, Glob`. Codex relies on the instructions for read-only roles.
5. Declare each project MCP server under the same name in `.codex/config.toml` and `.mcp.json`. Pass credentials through named environment variables, never as values.
6. Keep attribution disabled in `.claude/settings.json`. Don't add a `CLAUDE.md`, because Claude Code then ignores `AGENTS.md`.
7. Run `mise run agents:check` and `mise run harness:check`, then the repository's check task.
