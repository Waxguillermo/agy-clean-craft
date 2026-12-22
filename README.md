# agy-clean-craft

Polyglot Google Antigravity plugin, lifecycle hooks, read-only diff auditor, and stack-aware skills that keep agentic engineering minimal, verified, secret-free, and well-documented across **JS/TS, Python, Go, Rust, Java/Kotlin, and .NET**.

## Workflow & Architecture

```mermaid
flowchart LR
    subgraph Guardrails["Always-On Rule & PreToolUse Hooks"]
        R["rules/AGENTS.md (Minimal Diffs + Stack-Native)"]
        H["hooks.json (Lockfiles, git add ., .env, --no-verify)"]
    end

    subgraph OnDemand["On-Demand Slash Skills"]
        S1["/readme-craft (Human + Agent README)"]
        S2["/clean-ship (5-Step Polyglot Hygiene)"]
    end

    subgraph Audit["Standalone Script & Subagent"]
        A["scripts/audit.py (Silent Errors, Secrets, Conflicts)"]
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

Audit any repository (JS/TS, Python, Go, Rust, Java, .NET) for root/untracked throwaway scripts (`debug.*`, `tmp.*`, `verify.*`), silent error handlers (`except Exception: pass`, empty `catch {}`, empty `if err != nil {}`), leftover merge conflict markers (`<<<<<<<`), unignored `.env` files / leaked secrets, and 3-pillar README compliance:

```bash
$ python3 skills/clean-ship/scripts/audit.py --repo .
[LGTM] .: zero throwaway scripts, silent errors, conflicts, secrets, or README issues.

$ agy-sync audit --format json
# Or GitHub Actions PR annotations:
$ agy-sync audit --format github

$ agy-sync status
[OK] /home/user/.gemini/config/AGENTS.md
[OK] /home/user/.gemini/config/agents/code-janitor.md
[OK] /home/user/.gemini/config/skills/clean-ship/SKILL.md
[OK] /home/user/.gemini/config/skills/readme-craft/SKILL.md
```

Optional per-repository configuration in `.agy-clean-craft.json` (also reads `[tool.agy-clean-craft]` in `pyproject.toml` or `"agy-clean-craft"` in `package.json`):

```json
{
  "ignore_paths": ["scripts/check_legacy.sh", "fixtures/**"],
  "ignore_checks": ["readme-visual"],
  "skip_dirs": ["vendor"]
}
```

Inside Antigravity, trigger skills automatically or explicitly:
- `/readme-craft` — Draft or upgrade `README.md` for both human newcomers and coding agents.
- `/clean-ship` — Run the 5-step stack-aware audit, tests/lint, diff minimalism check, `code-janitor` review, and explicit staging.

## Newcomer Map

| Path | Purpose |
| :--- | :--- |
| `plugin.json` | Antigravity plugin manifest (`displayName`, `category`, `keywords`, `author`, `repository`, `suggestedPrompts`) |
| `hooks.json` | Cross-platform `PreToolUse` hooks calling `scripts/pre_tool_hook.py` |
| `scripts/pre_tool_hook.py` | OS-agnostic hook wrapper (works on macOS, Linux, and Windows) |
| `rules/AGENTS.md` | Compact always-on invariants: minimal diffs, stack-native tooling, honest errors & tests |
| `agents/code-janitor.md` | Read-only subagent (`model: flash`, sandboxed) reviewing diffs for scope creep and weakened tests |
| `skills/readme-craft/SKILL.md` | 3-pillar human + agent README guide with Mermaid safety rules |
| `skills/clean-ship/SKILL.md` | 5-step polyglot pre-push workflow and multi-agent worktree hygiene |
| `skills/clean-ship/scripts/audit.py` | Self-contained, zero-dependency polyglot auditor (`text`, `json`, `github` formats) |
| `src/agy_clean_craft/audit.py` | Thin re-export of the standalone auditor (single source of truth) |
| `src/agy_clean_craft/hooks.py` | `PreToolUse` evaluator (throwaway scripts, JS/TS lockfile drift, bare `pip`, blind `git add`, `.env`, `--no-verify` / `--force`) |
| `src/agy_clean_craft/cli.py` | Non-destructive `agy-sync` CLI (`install`, `status`, `uninstall`, `audit`) |

## Development

```bash
uv run pytest
uvx ruff check . && uvx ruff format --check .
uv run agy-sync audit
```

## License

[MIT](LICENSE) © Waxguillermo
