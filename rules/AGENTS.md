# Global Engineering & Workflow Rules

Keep every change minimal, verified, and clean across all stacks.

- **Minimal Diffs**: Change only what is needed for the request. Do not refactor unrelated code, add speculative abstractions, or duplicate existing repo helpers.
- **Stack-Native Tooling**: Follow the repository's existing toolchain. For **Python**, default to **`uv`** (`uv run`, `uvx`, `uv add`, `uv sync`) — never bare `pip install`.
- **No Throwaway Scripts in Repo**: Never leave ad-hoc `.py` scripts (`debug*.py`, `tmp*.py`, `test_quick*.py`, `verify*.py`, `check_*.py`) inside the repo. Use one-liners (`uv run python -c "..."`), real tests, `/tmp/`, or the session `scratch/` directory.
- **Honest Errors & Tests**: Never silently swallow broad exceptions (`except Exception: pass`) and never weaken assertions, add skips, or append `|| true` just to turn a failing check green.
- **Verify After Final Edit**: Run the repo's relevant lint/test/build checks *after* your last edit before claiming completion. Never commit `.env` files, secrets, or unresolved merge markers (`<<<<<<<`).
- **Skills**: Use **`readme-craft`** when creating or updating `README.md`, and **`clean-ship`** before committing, pushing, or opening a PR. Stage files explicitly (never blind `git add .`).
