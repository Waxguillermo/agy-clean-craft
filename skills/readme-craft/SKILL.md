---
name: readme-craft
description: >-
  Crafts and audits scannable, honest README.md files for both human newcomers
  and coding agents around 3 pillars: understandability (Mermaid, dataviz, or
  screenshots), zero-friction stack-native setup (pnpm/bun/npm, uv, go, cargo,
  Docker), and newcomer utility. Activate whenever creating, updating,
  refactoring, or reviewing a README.md, project overview, or onboarding doc,
  or when the user invokes "/readme-craft". Don't use for inline docstrings or
  API reference auto-generation.
---

# README Craft Skill (`/readme-craft`)

Optimize every `README.md` for **three pillars** — readable by **both humans and coding agents**:
1. **Understandability** — What the project does and how pieces connect in under 30 seconds.
2. **Easy Setup & Deployment** — Copy-pasteable, first-try commands matching the repository's native toolchain (`pnpm`/`bun`/`npm`, `uv` for Python, `go`, `cargo`, Docker, etc.).
3. **Newcomer Utility** — Key entrypoints, one real working example, and how to test/verify changes.

---

## `README.md` vs `AGENTS.md` (Don't Duplicate)
- **`README.md`** owns: pitch, architecture visual, quickstart/install, realistic usage example, compact file map, dev commands.
- **`AGENTS.md`** (if the repo has one) owns: agent-specific invariants, style constraints, hook rules, and repository gotchas. Link to it rather than repeating walls of rules in `README.md`.

## Anti-Slop & Honesty Rules
- **Verify, don't fabricate**: Run commands before pasting their output. Never invent benchmark tables, coverage badges, or fake screenshots. Mark unrun/placeholder values explicitly (e.g. `<your-api-key>`).
- **Cut AI filler**: No throat-clearing (*"In today's fast-paced world..."*, *"seamlessly empowers"*, *"cutting-edge"*), no decorative badge walls, no repetitive sections restating the same bullet points.
- **No giant `tree` dumps**: Replace directory trees with a compact **Newcomer Map** table listing only files a contributor actually opens.

---

## Visual Selection Guide
Skip visuals only for trivial single-file scripts (and configure `"ignore_checks": ["readme-visual"]` in `.agy-clean-craft.json`, `package.json`, or `pyproject.toml` if auditing).

| Project Type | Recommended Visual |
| :--- | :--- |
| **CLI / Library / Service / Pipeline** | `mermaid` diagram (`flowchart LR/TD`, `sequenceDiagram`, `stateDiagram-v2`, `classDiagram`, `erDiagram`) |
| **Data Science / ML / Benchmarks** | Verified before/after metrics table, `xychart-beta` chart, or committed plot (`docs/assets/*.png`) |
| **Web App / Desktop UI / TUI** | Real screenshot or short GIF of the live interface |

### Mermaid Syntax Safety
GitHub's Mermaid parser breaks on unquoted special characters or HTML tags:
- Always wrap labels containing `()`, `[]`, or punctuation in double quotes — across **all** node shapes (`[...]`, `{...}`, `(...)`):
  - **Broken**: `A[CLI (uv)] --> B{Valid (yes/no)?}`
  - **Safe**: `A["CLI (uv)"] --> B{"Valid (yes/no)?"}`
- Never embed HTML tags (`<br/>`, `<b>`, `<span>`) inside node labels.

---

## Standard Structure
Adapt to the project (omit irrelevant sections; keep total length tight). Use 4-backtick outer fences if documenting Markdown examples that contain code blocks.

### 1. Title & Crisp Pitch
````markdown
# <Project Name>

<1-2 concrete sentences: what it does, who it is for, and the problem it solves.>
````

### 2. Visual Overview
````markdown
## Architecture

```mermaid
flowchart LR
    A["Input Data"] --> B["Core Engine (uv)"]
    B --> C["Output / API"]
```
````

### 3. Stack-Native Quickstart
Pick the commands matching the repository's actual stack and lockfile:
- **JS / TS**: match the lockfile (`pnpm install && pnpm dev`, `bun install && bun run dev`, `yarn`, or `npm ci`).
- **Python (`uv`-first, never bare `pip install`):**
  ````markdown
  ## Quickstart

  ```bash
  uv sync
  cp .env.example .env   # only if env vars are needed
  uv run <command>
  ```
  ````
- **Go / Rust / Java / .NET / Docker**: `go run ./cmd/...`, `cargo run`, `./gradlew bootRun`, `dotnet run`, or `docker compose up`.

### 4. One Realistic Example (Input → Output)
Show a single runnable command, API call, or snippet alongside its **real** output so readers immediately grasp behavior.

### 5. Newcomer Map (Files & Env Vars)
Every path listed in backticks **must exist on disk**:

| Path / Variable | Purpose |
| :--- | :--- |
| `src/<pkg>/cli.py` | CLI entrypoint |
| `src/<pkg>/core.py` | Core domain logic |
| `API_KEY` | Required in `.env` for external API calls |

### 6. Development & Verification
Show the repository's real lint/typecheck/test commands (e.g. `pnpm test && pnpm lint`, `go test ./...`, `cargo test`, or `uv run pytest && uvx ruff check .`).

---

## Pre-Finish Checklist
- [ ] Architecture/flow understood in <30s (Mermaid, chart, or screenshot included)?
- [ ] All Mermaid node labels with parentheses quoted (`["..."]` / `{"..."}`) and zero HTML tags?
- [ ] Quickstart matches the repo's real stack and lockfile (zero bare `pip install` in Python repos)?
- [ ] Every file path in `Newcomer Map` exists on disk?
- [ ] No invented CLI outputs, fake benchmarks, or marketing fluff?
- [ ] Any nested Markdown code fences use 4 backticks (` ```` `)?
