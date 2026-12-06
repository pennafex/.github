#!/usr/bin/env python3
"""Check agent configuration for Codex and Claude Code, or validate a commit message.

`check [ROOT]` verifies instruction budgets, links, mise task references, skill and
subagent parity, MCP server parity and Claude Code attribution settings.
`commit-message FILE` validates a Conventional Commit message without co-author trailers.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

# Codex reads at most 32 KiB of combined AGENTS.md by default, personal ~/.codex/AGENTS.md included.
# Repository instructions leave 8 KiB of that for personal instructions.
MAX_AGENT_BYTES = 24 * 1024
# Claude Code recommends under 200 lines per instruction file and warns above it.
MAX_AGENT_LINES = 200
MAX_SKILL_BYTES = 32 * 1024
# The Agent Skills specification recommends a SKILL.md body under 5,000 tokens: about 20,000 bytes of English.
MAX_SKILL_BODY_BYTES = 20_000
MAX_SKILL_LINES = 499
MAX_SKILL_DESCRIPTION = 1024
MAX_SKILL_COMPATIBILITY = 500
INSTRUCTIONS = ("AGENTS.md", "AGENTS.override.md")
SHADOWING = ("claude.md", "claude.local.md")
EXCLUDED = {".git", ".vs", "__pycache__", "artifacts", "bin", "node_modules", "obj", "testresults"}

COMMIT_TYPES = ("build", "chore", "ci", "docs", "feat", "fix", "perf", "refactor", "revert", "style", "test")
HEADER = re.compile(rf"^(?:{'|'.join(COMMIT_TYPES)})(?:\((?P<scope>[^()\r\n]+)\))?!?: \S.*$", re.IGNORECASE)
SCISSORS = re.compile(r"^# -+ >8 -+$")
CO_AUTHOR = re.compile(r"^co-authored-by\s*:", re.IGNORECASE)

FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`]*`")
LINK = re.compile(r"\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HEADING = re.compile(r"^ {0,3}#{1,6}\s+(.*?)\s*#*\s*$")
HTML_ANCHOR = re.compile(r"<a\s+[^>]*(?:name|id)=\"([^\"]+)\"", re.IGNORECASE)
TASK_REFERENCE = re.compile(
    r"\bmise\s+(?:(?:-E|--env)\s+(?P<env>[\w.,-]+)\s+)?run\s+(?:-[\w-]+(?:=\S+)?\s+)*(?P<task>[A-Za-z0-9_][\w:.*-]*)"
)
TASK_DIRECTORIES = ("mise-tasks", ".mise-tasks", "mise/tasks", ".mise/tasks", ".config/mise/tasks")
SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
AGENT_NAME = re.compile(r"[a-z][a-z0-9_]*\Z")


def repository_files(root):
    """Return tracked and unignored files, or walk the tree outside Git."""
    try:
        listed = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            capture_output=True,
            check=True,
        ).stdout
        tracked = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z", "--cached"], capture_output=True, check=True
        ).stdout
    except OSError, subprocess.CalledProcessError:
        names = []
        for directory, children, files in root.walk():
            children[:] = sorted(c for c in children if c.casefold() not in EXCLUDED)
            names.extend((directory / name).relative_to(root).as_posix() for name in files)
        return sorted(names), set(names)
    names = sorted(
        name
        for name in split_paths(listed)
        if not any(part.casefold() in EXCLUDED for part in name.split("/"))
        and ((root / name).is_file() or (root / name).is_symlink())
    )
    return names, split_paths(tracked)


def split_paths(data):
    return {os.fsdecode(name) for name in data.split(b"\0") if name}


def read_text(path, label, errors):
    if path.is_symlink():
        errors.append(f"{label}: instruction files must be regular files, not symbolic links.")
        return None
    try:
        return path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        errors.append(f"{label}: instruction files must contain valid UTF-8.")
        return None


def frontmatter(text):
    """Parse the flat key-value YAML subset that skills and subagents use."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    data, key = {}, None
    for line in lines[1:]:
        if line.strip() == "---":
            return data
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in " \t-" and key:
            data[key] = f"{data[key]} {line.strip().lstrip('- ').strip()}".strip()
            continue
        match = re.match(r"([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            return None
        key, value = match.group(1), match.group(2).strip()
        if value in (">", ">-", "|", "|-"):
            value = ""
        elif len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        data[key] = value
    return None


def skill_body(text):
    """Return the Markdown after the front matter, which agents load when they use the skill."""
    lines = text.splitlines(keepends=True)
    if lines and lines[0].strip() == "---":
        for index, line in enumerate(lines[1:], 1):
            if line.strip() == "---":
                return "".join(lines[index + 1 :])
    return text


def slug(heading):
    heading = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    heading = re.sub(r"<[^>]+>", "", heading).strip().lower()
    return re.sub(r"[^\w\- ]", "", heading).replace(" ", "-")


def markdown_lines(text):
    """Yield lines outside front matter and fenced code blocks."""
    lines = text.replace("\r\n", "\n").split("\n")
    start = 0
    if lines and lines[0].strip() == "---":
        start = next((i + 1 for i, line in enumerate(lines[1:], 1) if line.strip() == "---"), 0)
    fenced = False
    for line in lines[start:]:
        if FENCE.match(line):
            fenced = not fenced
            continue
        if not fenced:
            yield line


def anchors(path, cache):
    if path not in cache:
        found, counts, previous = set(), {}, None
        try:
            text = path.read_text(encoding="utf-8-sig")
        except OSError, UnicodeDecodeError:
            cache[path] = None
            return None
        for line in markdown_lines(text):
            headings = []
            match = HEADING.match(line)
            if match:
                headings.append(match.group(1))
            elif previous and previous.strip() and re.fullmatch(r" {0,3}(=+|-+)\s*", line):
                headings.append(previous.strip())
            for heading in headings:
                base = slug(heading)
                count = counts.get(base, 0)
                counts[base] = count + 1
                found.add(base if count == 0 else f"{base}-{count}")
            found.update(HTML_ANCHOR.findall(line))
            previous = line
        cache[path] = found
    return cache[path]


def mise_tasks(root):
    """Map each task name to the mise environments that define it ('' is the base)."""
    tasks = {}
    configs = []
    for pattern in ("mise.toml", "mise.*.toml", ".mise.toml", ".mise.*.toml"):
        configs.extend(root.glob(pattern))
    configs.extend(
        root / name
        for name in (".config/mise.toml", ".config/mise/config.toml", "mise/config.toml", ".mise/config.toml")
        if (root / name).is_file()
    )
    directories = [root / name for name in TASK_DIRECTORIES]
    for config in configs:
        try:
            data = tomllib.loads(config.read_text(encoding="utf-8"))
        except OSError, UnicodeDecodeError, tomllib.TOMLDecodeError:
            continue
        match = re.fullmatch(r"\.?mise\.(.+)\.toml", config.name)
        env = match.group(1) if match and match.group(1) != "local" else ""
        for name in data.get("tasks", {}):
            tasks.setdefault(name, set()).add(env)
        for include in data.get("task_config", {}).get("includes", []):
            directories.append(config.parent / include)
    for directory in directories:
        if directory.is_dir():
            for path in directory.rglob("*"):
                if path.is_file() and not path.name.startswith("."):
                    relative = path.relative_to(directory)
                    for form in {relative, relative.with_suffix("")}:
                        tasks.setdefault(form.as_posix().replace("/", ":"), set()).add("")
    return tasks if configs or any(d.is_dir() for d in directories) else None


def check_references(root, label, text, tasks, cache, errors):
    base = (root / label).parent
    for line in markdown_lines(text):
        # Links inside code spans are examples. Task references are usually written as code.
        for target in LINK.findall(INLINE_CODE.sub("", line)):
            if re.match(r"[a-z][a-z0-9+.-]*:", target, re.IGNORECASE):
                continue
            path_part, _, fragment = target.partition("#")
            resolved = (base / path_part) if path_part else root / label
            if not os.path.lexists(resolved):
                errors.append(f"{label}: link target {target} does not exist.")
                continue
            if fragment and resolved.suffix.lower() == ".md" and resolved.is_file():
                found = anchors(resolved, cache)
                if found is not None and fragment.lower() not in found:
                    errors.append(f"{label}: link {target} names a missing heading anchor.")
        if tasks is None:
            continue
        for match in TASK_REFERENCE.finditer(line):
            name = match.group("task").rstrip(".:*")
            if not name or name.startswith("-"):
                continue
            envs = tasks.get(name)
            if envs is None and not any(task.startswith(name + ":") for task in tasks):
                errors.append(f"{label}: `mise run {name}` names a task this repository does not define.")
            elif envs is not None and match.group("env") is None and "" not in envs:
                files = ", ".join(f"mise.{env}.toml" for env in sorted(envs))
                errors.append(f"{label}: task {name} is only defined in {files}; reference it with `mise -E`.")


def check_instructions(root, files, errors):
    chains, maximum = {}, 0
    for name in files:
        path = root / name
        base = path.name.casefold()
        if base in ("agents.md", "agents.override.md"):
            canonical = INSTRUCTIONS[0] if base == "agents.md" else INSTRUCTIONS[1]
            if path.name != canonical:
                errors.append(f"{name}: use the canonical filename {canonical} for consistent discovery.")
            text = read_text(path, name, errors)
            if text is None:
                continue
            size = path.stat().st_size
            if size > MAX_AGENT_BYTES:
                errors.append(
                    f"{name}: {size} bytes exceeds the {MAX_AGENT_BYTES}-byte instruction budget, which leaves "
                    "room for personal instructions in Codex's 32 KiB default. Move detail into linked documents."
                )
            lines = len(text.splitlines())
            if lines > MAX_AGENT_LINES:
                errors.append(
                    f"{name}: {lines} lines exceeds the {MAX_AGENT_LINES}-line instruction budget that Claude Code "
                    "recommends. Move detail into linked documents."
                )
            folder = chains.setdefault(Path(name).parent.as_posix(), {})
            if canonical in folder:
                errors.append(f"{name}: duplicate instruction filename with different capitalization.")
            folder[canonical] = (name, size, not text.strip())
        elif base == "skill.md":
            if path.name != "SKILL.md":
                errors.append(f"{name}: use the canonical filename SKILL.md.")
            text = read_text(path, name, errors)
            if text is None:
                continue
            lines = len(text.splitlines())
            if lines > MAX_SKILL_LINES:
                errors.append(f"{name}: {lines} lines exceeds the skill budget of {MAX_SKILL_LINES}.")
            if path.stat().st_size > MAX_SKILL_BYTES:
                errors.append(f"{name}: exceeds the {MAX_SKILL_BYTES}-byte skill budget.")
            body = len(skill_body(text).encode())
            if body > MAX_SKILL_BODY_BYTES:
                errors.append(
                    f"{name}: its body is {body} bytes, over the {MAX_SKILL_BODY_BYTES}-byte budget of about "
                    "5,000 tokens. Move reference material into files the skill links to."
                )
        elif base in SHADOWING:
            errors.append(
                f"{name}: remove it. Claude Code reads CLAUDE.md instead of AGENTS.md when both apply; "
                "keep instructions in AGENTS.md or .harness/repository.md."
            )
    if "." not in chains or chains["."].get("AGENTS.md", (None, 0, True))[2]:
        errors.append("AGENTS.md: the repository needs a nonempty root AGENTS.md.")
    for folder in sorted(chains):
        parts = [] if folder == "." else folder.split("/")
        total, used = 0, []
        for depth in range(len(parts) + 1):
            candidates = chains.get("/".join(parts[:depth]) or ".", {})
            selected = candidates.get("AGENTS.override.md")
            if not selected or selected[2]:
                selected = candidates.get("AGENTS.md")
            if selected and not selected[2]:
                total += selected[1] + (2 if used else 0)
                used.append(selected[0])
        maximum = max(maximum, total)
        if total > MAX_AGENT_BYTES:
            errors.append(
                f"{used[-1]}: effective instruction chain is {total} bytes, exceeding "
                f"{MAX_AGENT_BYTES} bytes ({' -> '.join(used)})."
            )
    return sum(len(folder) for folder in chains.values()), maximum


def check_skills(root, errors):
    skills, links = root / ".agents/skills", root / ".claude/skills"
    names = (
        sorted(p.name for p in skills.iterdir() if p.is_dir() and not p.name.startswith(".")) if skills.is_dir() else []
    )
    for name in names:
        label = f".agents/skills/{name}/SKILL.md"
        path = root / label
        meta = frontmatter(path.read_text(encoding="utf-8-sig")) if path.is_file() else None
        if meta is None:
            errors.append(f"{label}: add a SKILL.md that starts with name and description front matter.")
        else:
            if meta.get("name") != name:
                errors.append(f"{label}: set name: {name} to match its folder.")
            if not SKILL_NAME.fullmatch(name) or len(name) > 64:
                errors.append(f"{label}: use a lowercase, hyphenated skill name of at most 64 characters.")
            description = meta.get("description", "")
            if not description or len(description) > MAX_SKILL_DESCRIPTION:
                errors.append(f"{label}: give a description of 1 to {MAX_SKILL_DESCRIPTION} characters.")
            compatibility = meta.get("compatibility")
            if compatibility is not None and not 1 <= len(compatibility) <= MAX_SKILL_COMPATIBILITY:
                errors.append(f"{label}: keep compatibility between 1 and {MAX_SKILL_COMPATIBILITY} characters.")
        link = links / name
        expected = f"../../.agents/skills/{name}"
        if not link.is_symlink() or os.readlink(link) != expected:
            errors.append(
                f".claude/skills/{name}: link the skill for Claude Code with `ln -s {expected} {link.relative_to(root)}`."
            )
    if links.is_dir() or links.is_symlink():
        for entry in sorted(links.iterdir()):
            if entry.name not in names:
                errors.append(
                    f".claude/skills/{entry.name}: move the skill to .agents/skills/{entry.name} "
                    "and link it so both agents load it."
                )
    return len(names)


def check_subagents(root, errors):
    codex, claude = {}, {}
    for path in sorted((root / ".codex/agents").glob("*.toml")):
        label = path.relative_to(root).as_posix()
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
            errors.append(f"{label}: invalid TOML ({error}).")
            continue
        codex[path.stem] = label
        for key in ("name", "description", "developer_instructions", "model", "model_reasoning_effort"):
            if not isinstance(data.get(key), str) or not data[key].strip():
                errors.append(f"{label}: set {key}.")
        if data.get("name") != path.stem or not AGENT_NAME.fullmatch(path.stem):
            errors.append(f"{label}: use a snake_case name that matches the filename.")
    for path in sorted((root / ".claude/agents").glob("*.md")):
        label = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8-sig")
        meta = frontmatter(text)
        claude[path.stem] = label
        if meta is None:
            errors.append(f"{label}: start with name, description, model and effort front matter.")
            continue
        for key in ("name", "description", "model", "effort"):
            if not meta.get(key):
                errors.append(f"{label}: set {key}.")
        if meta.get("name") != path.stem or not AGENT_NAME.fullmatch(path.stem):
            errors.append(f"{label}: use a snake_case name that matches the filename.")
        if not text.split("---", 2)[-1].strip():
            errors.append(f"{label}: add the subagent's instructions below the front matter.")
    for name in sorted(codex.keys() - claude.keys()):
        errors.append(f"{codex[name]}: add the matching Claude Code subagent .claude/agents/{name}.md.")
    for name in sorted(claude.keys() - codex.keys()):
        errors.append(f"{claude[name]}: add the matching Codex subagent .codex/agents/{name}.toml.")
    return len(codex.keys() | claude.keys())


def check_settings(root, tracked, errors):
    settings = root / ".claude/settings.json"
    try:
        data = json.loads(settings.read_text(encoding="utf-8"))
    except FileNotFoundError:
        data = None
        errors.append(".claude/settings.json: add it and disable Claude Code attribution.")
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        data = None
        errors.append(f".claude/settings.json: invalid JSON ({error}).")
    if data is not None:
        attribution = data.get("attribution") if isinstance(data, dict) else None
        disabled = attribution is False or (
            isinstance(attribution, dict)
            and attribution.get("commit") == ""
            and attribution.get("pr") == ""
            and attribution.get("sessionUrl") is False
        )
        if not disabled:
            errors.append(
                '.claude/settings.json: set "attribution" to {"commit": "", "pr": "", "sessionUrl": false} '
                "so commits and pull requests carry no agent attribution."
            )
    if ".claude/settings.local.json" in tracked:
        errors.append(".claude/settings.local.json: remove personal Claude Code settings from Git.")

    servers = {}
    for label, key in ((".mcp.json", "mcpServers"), (".codex/config.toml", "mcp_servers")):
        path = root / label
        if not path.is_file():
            servers[label] = set()
            continue
        try:
            text = path.read_text(encoding="utf-8")
            config = json.loads(text) if label.endswith(".json") else tomllib.loads(text)
        except (UnicodeDecodeError, json.JSONDecodeError, tomllib.TOMLDecodeError) as error:
            errors.append(f"{label}: invalid configuration ({error}).")
            servers[label] = None
            continue
        servers[label] = set(config.get(key, {}))
    if None not in servers.values():
        for name in sorted(servers[".mcp.json"] - servers[".codex/config.toml"]):
            errors.append(f".codex/config.toml: declare MCP server {name} for Codex as well.")
        for name in sorted(servers[".codex/config.toml"] - servers[".mcp.json"]):
            errors.append(f".mcp.json: declare MCP server {name} for Claude Code as well.")


def check(root):
    errors = []
    files, tracked = repository_files(root)
    instruction_count, chain = check_instructions(root, files, errors)
    skill_count = check_skills(root, errors)
    subagent_count = check_subagents(root, errors)
    check_settings(root, tracked, errors)
    tasks, cache = mise_tasks(root), {}
    documents = [
        name
        for name in files
        if Path(name).name in INSTRUCTIONS
        or re.fullmatch(r"\.agents/skills/[^/]+/SKILL\.md|\.claude/agents/[^/]+\.md", name)
    ]
    for name in documents:
        path = root / name
        if path.is_file() and not path.is_symlink():
            try:
                check_references(root, name, path.read_text(encoding="utf-8-sig"), tasks, cache, errors)
            except UnicodeDecodeError:
                pass
    for error in errors:
        print(error, file=sys.stderr)
    if errors:
        print(f"Agent checks found {len(errors)} problem(s).", file=sys.stderr)
        return 1
    print(
        f"Agent checks passed: {instruction_count} instruction file(s), {skill_count} skill(s), "
        f"{subagent_count} subagent role(s); longest instruction chain {chain:,}/{MAX_AGENT_BYTES:,} bytes."
    )
    return 0


def commit_problem(message):
    lines = []
    for line in message.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        # Git can keep comments in -m and -F messages, so they count as content.
        line = line.rstrip()
        if lines or line:
            lines.append(line)
    while lines and not lines[-1]:
        lines.pop()
    if not lines:
        return "Commit message is empty. Use a subject such as 'fix(ci): restore the pinned workload set'."
    match = HEADER.match(lines[0])
    if not match or (match.group("scope") is not None and not match.group("scope").strip()):
        return (
            "Use '<type>[optional scope][!]: <description>', for example "
            f"'fix(ci): restore the pinned workload set'. Allowed types: {', '.join(COMMIT_TYPES)}."
        )
    if len(lines) > 1 and lines[1]:
        return "Separate the commit subject from its body or footers with a blank line."
    for line in lines[1:]:
        if SCISSORS.match(line):
            # Git drops everything below the scissors line, such as `git commit -v` diffs.
            break
        if CO_AUTHOR.match(line):
            return "Remove the Co-authored-by trailer. Pennafex commits omit co-author and agent attribution."
    return None


def commit_message(path):
    try:
        message = Path(path).read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        print("The commit message file must contain valid UTF-8 text.", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"Cannot read the commit message file: {error}", file=sys.stderr)
        return 2
    problem = commit_problem(message)
    if problem:
        print(f"Invalid commit message: {problem}", file=sys.stderr)
        return 1
    print("Conventional Commit message passed.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    check_command = commands.add_parser("check", help="check agent configuration")
    check_command.add_argument("root", nargs="?", default=".", type=Path)
    message_command = commands.add_parser("commit-message", help="validate a commit message file")
    message_command.add_argument("file")
    args = parser.parse_args(argv)
    if args.command == "check":
        return check(args.root.resolve())
    return commit_message(args.file)


if __name__ == "__main__":
    sys.exit(main())
