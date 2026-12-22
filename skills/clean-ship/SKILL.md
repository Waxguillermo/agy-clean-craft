---
name: clean-ship
description: >-
  Stack-aware 5-step pre-commit and pre-push hygiene workflow catching
  throwaway scripts, AI code slop, weakened tests, scope creep, leaked secrets,
  merge conflict markers, and outdated READMEs. Activate whenever finishing a
  coding task, preparing a commit, pushing to git, opening a pull request, or
  when the user says "commit", "push", "ship it", "clean up the repo", or
  "/clean-ship". Don't use for read-only git inspection (git log, git blame,
  or checking branch history).
---

# Clean & Ship Workflow (`/clean-ship`)

Run this checklist **after your final edit** and before committing, pushing, or opening a PR.

## Decision Tree

```mermaid
flowchart LR
    Start["Ready to ship"] --> Kind{"What changed?"}
    Kind -->|"Code / Config / Infra"| Full["Steps 1 to 5 (Audit -> Checks -> Diff & Docs -> Janitor -> Stage)"]
    Kind -->|"Docs / README only"| Docs["Steps 1, 3, and 5 (Audit -> README Check -> Explicit Stage)"]
```

---

## Step 1: Deterministic Black-Box Audit
Run the standalone auditor shipped alongside **this** `SKILL.md` (`scripts/audit.py` inside this skill's directory — **not** relative to the target repo) together with `git status --short`:

```bash
python3 <this-skill-dir>/scripts/audit.py --repo .
```

*(If `agy-sync` is installed in the environment, `agy-sync audit` runs the same checks; add `--format json` for machine-readable output or `--format github` in CI.)*

Resolve every flagged issue:
- Untracked or root-level throwaway scripts (`debug.*`, `tmp.*`, `test_quick.*`, `verify.*`, `check_*`, `*.bak`, `*.orig` across `.py`, `.js/.ts`, `.sh`, `.go`, `.rs`, `.rb`).
- Silent error handlers (`except Exception: pass` in Python, empty `catch {}` / `.catch(() => {})` in JS/TS, empty `if err != nil {}` in Go, empty `Err(_) => {}` in Rust) and unchecked Rust `.unwrap()` in production code or blanket `#[allow(warnings|clippy::all)]` — add `# agy: ignore` or `// agy: ignore` only when intentionally documented.
- Unresolved merge conflict markers (`<<<<<<<` / `>>>>>>>`), common after parallel agent runs or `/swarm` worktree merges.
- Unignored `.env` files or high-confidence secret leaks (API keys, private keys, tokens).
- Broken `README.md` checks. *(Project-specific exceptions belong in `.agy-clean-craft.json` — or `[tool.agy-clean-craft]` in `pyproject.toml` / `"agy-clean-craft"` in `package.json`: `ignore_paths`, `ignore_checks`, `skip_dirs`.)*

---

## Step 2: Stack-Aware Lint, Typecheck & Test
Detect the stack from repository manifests and run the **existing** project checks (never force one stack's tools onto another):

| Manifest / Stack | Format & Lint | Test / Build |
| :--- | :--- | :--- |
| **JS / TS (`package.json`)** | Match lockfile (`pnpm` / `bun` / `yarn` / `npm run lint`) | `test` / `typecheck` / `build` scripts |
| **Python (`pyproject.toml` / `uv.lock`)** | `uvx ruff check --fix . && uvx ruff format .` *(+ `mypy`/`pyright` if configured)* | `uv run pytest` |
| **Go (`go.mod`)** | `gofmt -w . && go vet ./...` | `go test ./...` |
| **Rust (`Cargo.toml`)** | `cargo fmt && cargo clippy --all-targets` | `cargo test` |
| **Java / Kotlin (`pom.xml` / `build.gradle*`)** | `./gradlew check` or `mvn verify` | `./gradlew test` or `mvn test` |
| **.NET (`*.csproj` / `*.sln`)** | `dotnet format --verify-no-changes` | `dotnet test` |

**Rules:**
- If you edit code to fix a check, **re-run the affected check after the last edit** — never rely on stale output.
- **Never cheat a failing check**: do not loosen test assertions, add `@skip`/`xfail`, mock out the logic under test, or append `|| true`.

---

## Step 3: Diff Minimalism, Multi-Agent Hygiene & Doc Drift
1. Inspect `git diff --stat` and `git diff`:
   - Revert unrequested refactors in unrelated files, dead code, speculative wrappers, or hardcoded local paths (`/Users/...`, `/home/...`).
   - If working with parallel agents or Git worktrees, verify no orphaned temporary worktrees (`git worktree list`) or overlapping edits slipped in.
2. Verify **`.gitignore`** covers local artifacts (`.venv/`, `node_modules/`, `__pycache__/`, cache dirs, `.env`).
3. If public APIs, CLI flags, architecture, or env vars changed, activate **`readme-craft`** to update `README.md` (and update `AGENTS.md` if present). Re-run `audit.py` to verify `Newcomer Map` paths and Mermaid syntax.

---

## Step 4: Independent Subagent Review (`code-janitor`)
Skip only for trivial typos or single-line doc edits. For any non-trivial change, spawn the read-only **`code-janitor`** subagent via `invoke_subagent` (fast tier / `flash` is ideal) to catch what linters miss:
- **If `code-janitor` is registered** (plugin or `agy-sync install`), invoke it directly.
- **If running this skill standalone**, run a read-only subagent with this brief: *"Inspect `git status --short` and `git diff`. Report only blockers/bugs with `path:line`: scope creep, weakened/skipped tests, silent error swallowing, stale/hallucinated APIs, leaked secrets, hardcoded local paths, or README/AGENTS.md drift. Ignore formatter nits. Reply `LGTM` if clean."*
- Fix every `[blocker]` finding before committing.

---

## Step 5: Explicit Stage, Commit & Push
1. Stage only intentional files explicitly (never `git add .`, `git add -A`, `git add *`, or `.env`):
   ```bash
   git add <file1> <file2>
   ```
2. Double-check staged files with `git diff --staged --stat`.
3. Commit with a concise Conventional Commit message (`type(scope): why/what`).
4. Never pass `--no-verify` or raw `--force` (prefer `--force-with-lease`) unless the user explicitly approves.
