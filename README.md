# agy-clean-craft

Portable Google Antigravity plugin, lifecycle hooks, read-only diff auditor, and stack-aware skills that keep agentic engineering minimal, verified, secret-free, and well-documented across machines.

## Workflow & Architecture

```mermaid
flowchart LR
    subgraph Guardrails["Always-On Rule & PreToolUse Hooks"]
        R["rules/AGENTS.md (Minimal Diffs + uv)"]
        H["hooks.json (pip, git add ., .env, --no-verify)"]
    end

    subgraph OnDemand["On-Demand Slash Skills"]
        S1["/readme-craft (Human + Agent README)"]
        S2["/clean-ship (5-Step Stack-Aware Hygiene)"]
    end

    subgraph Audit["Standalone Script & Subagent"]
        A["scripts/audit.py (AST, Secrets, Conflicts)"]
        J["agents/code-janitor.md (Read-Only Diff Gate)"]
    end

    R & H -->|"Coding"| Dev["Minimal Verified Code"]
    Dev -->|"Docs"| S1
    Dev -->|"Commit / Push"| S2
    S2 -->|"Runs"| A
    S2 -->|"Spawns"| J
    J -->|"LGTM"| Git["Clean git push"]
```

## Quickstart & Installation

### Option 1: Native Antigravity Plugin (Recommended)
Install the full bundle (`plugin.json`, `hooks.json`, `rules/AGENTS.md`, `agents/code-janitor.md`, `/clean-ship`, and `/readme-craft`):

```bash
agy plugin install https://github.com/Waxguillermo/agy-clean-craft
```

Or clone directly into your global Antigravity plugins directory:

```bash
git clone https://github.com/Waxguillermo/agy-clean-craft.git ~/.gemini/config/plugins/agy-clean-craft
```

### Option 2: Zero-Clone Global Sync via `uvx` (or `skills.sh`)
Bundle assets are packaged inside the wheel, so `uvx` works without cloning:

```bash
# Full sync (merges AGENTS.md non-destructively + installs code-janitor + skills)
uvx --from git+https://github.com/Waxguillermo/agy-clean-craft agy-sync install

# Skills only (leaves your global AGENTS.md and agents untouched)
uvx --from git+https://github.com/Waxguillermo/agy-clean-craft agy-sync install --skills-only

# Or via skills.sh CLI (scripts/audit.py is self-contained)
npx skills add Waxguillermo/agy-clean-craft
```

## Usage Example

Audit any repository for root/untracked throwaway scripts, silent broad `except` handlers, leftover merge conflict markers (`<<<<<<<`), unignored `.env` files / leaked secrets, and 3-pillar README compliance:

```bash
$ uv run agy-sync audit
[LGTM] .: zero throwaway scripts, AST slop, conflicts, secrets, or README issues.

$ uv run agy-sync audit --format json
# Or GitHub Actions PR annotations:
$ uv run agy-sync audit --format github

$ uv run agy-sync status
[OK] /home/user/.gemini/config/rules/AGENTS.md
[OK] /home/user/.gemini/config/agents/code-janitor.md
[OK] /home/user/.gemini/config/skills/clean-ship/SKILL.md
[OK] /home/user/.gemini/config/skills/readme-craft/SKILL.md
```

Optional per-repository configuration in `pyproject.toml`:

```toml
[tool.agy-clean-craft]
ignore_paths = ["scripts/check_legacy.py", "fixtures/**"]
ignore_checks = ["readme-visual"]
skip_dirs = ["vendor"]
```

Inside Antigravity, trigger skills automatically or explicitly:
- `/readme-craft` — Draft or upgrade `README.md` for both human newcomers and coding agents.
- `/clean-ship` — Run the 5-step stack-aware audit, tests/lint, diff minimalism check, `code-janitor` review, and explicit staging.

## Newcomer Map

| Path | Purpose |
| :--- | :--- |
| `plugin.json` | Antigravity plugin manifest (`displayName`, `author`, `repository`, `suggestedPrompts`) |
| `hooks.json` | Cross-platform `PreToolUse` hooks calling `scripts/pre_tool_hook.py` |
| `scripts/pre_tool_hook.py` | OS-agnostic hook wrapper (works on macOS, Linux, and Windows) |
| `rules/AGENTS.md` | Compact always-on invariants: minimal diffs, `uv` for Python, honest tests, zero slop |
| `agents/code-janitor.md` | Read-only subagent (`model: flash`) reviewing diffs for scope creep and weakened tests |
| `skills/readme-craft/SKILL.md` | 3-pillar human + agent README guide with Mermaid safety rules |
| `skills/clean-ship/SKILL.md` | 5-step stack-aware pre-push workflow and multi-agent worktree hygiene |
| `skills/clean-ship/scripts/audit.py` | Self-contained, zero-dependency auditor (`text`, `json`, `github` formats) |
| `src/agy_clean_craft/audit.py` | Thin re-export of the standalone auditor (single source of truth) |
| `src/agy_clean_craft/hooks.py` | `PreToolUse` evaluator (`deny` bare `pip`, blind `git add`, `.env`; `ask` `--no-verify` / `--force`) |
| `src/agy_clean_craft/cli.py` | Non-destructive `agy-sync` CLI (`install`, `status`, `uninstall`, `audit`) |

## Development

```bash
uv run pytest
uvx ruff check . && uvx ruff format --check .
uv run agy-sync audit
```

## License

[MIT](LICENSE) © Waxguillermo
