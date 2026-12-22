# Global Engineering & Workflow Rules

Keep every change minimal, verified, and clean across all stacks.

- **Minimal Diffs**: Change only what is needed for the request. Do not refactor unrelated code, add speculative abstractions, or duplicate existing repo helpers.
- **Stack-Native Tooling**: Match the repository's existing toolchain and lockfile (e.g., `pnpm`/`bun`/`yarn`/`npm` for JS/TS, `uv` instead of bare `pip install` for Python, `go`, `cargo`, Maven/Gradle, `dotnet`).
- **No Throwaway Scripts in Repo**: Never leave ad-hoc scripts (`debug.*`, `tmp.*`, `test_quick.*`, `verify.*`, `check_*`) inside the repo. Use real tests, inline one-liners, `/tmp/`, or the session `scratch/` directory.
- **Honest Errors & Tests**: Never silently swallow errors (`except Exception: pass`, empty `catch {}`, empty `if err != nil {}`) and never weaken assertions, add skips, or append `|| true` just to turn a failing check green.
- **Verify After Final Edit**: Run the repo's relevant lint/test/build checks *after* your last edit before claiming completion. Never commit `.env` files, secrets, or unresolved merge markers (`<<<<<<<`).
- **Skills**: Use **`readme-craft`** when creating or updating `README.md`, and **`clean-ship`** before committing, pushing, or opening a PR. Stage files explicitly (never blind `git add .`).
