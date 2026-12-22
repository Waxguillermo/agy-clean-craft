"""Antigravity PreToolUse lifecycle hook handlers for agy-clean-craft."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

from agy_clean_craft.audit import THROWAWAY_PATTERNS

# Matches optional leading env assignments / wrappers before a bare pip invocation
_SHELL_CMD_PREFIX = r"^(?:(?:sudo|env)\s+|[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*"
SHELL_BARE_PIP_INSTALL_RE = re.compile(
    _SHELL_CMD_PREFIX
    + r"(?:(?:\S*/)?pip3?\s+install\b|"
    + r"(?:\S*/)?python3?(?:\.\d+)?\s+-m\s+pip\s+install\b)"
)

# Matches JS/TS package manager install/add commands at segment start
JS_PM_INSTALL_RE = re.compile(
    _SHELL_CMD_PREFIX + r"(npm|pnpm|yarn|bun)\s+(?:install|i|add)\b"
)
JS_LOCKFILE_MAP: tuple[tuple[str, str], ...] = (
    ("pnpm-lock.yaml", "pnpm"),
    ("bun.lock", "bun"),
    ("bun.lockb", "bun"),
    ("yarn.lock", "yarn"),
    ("package-lock.json", "npm"),
)

# Matches git with optional global flags (e.g. `git -C repo add .`)
_GIT_PREFIX = (
    r"^git(?:\s+(?:-[Cc]\s+\S+|"
    r"--(?:git-dir|work-tree)(?:=|\s+)\S+|--no-pager))*\s+"
)

BLIND_GIT_ADD_RE = re.compile(
    _GIT_PREFIX + r"add\b(?:\s+(?:-[a-zA-Z]+|--))*\s+(?:\./?|-A|--all|\*)(?:\s|$)"
)
ENV_GIT_ADD_RE = re.compile(
    _GIT_PREFIX
    + r"add\b.*(?:^|\s)(?:\S*/)?\.env"
    + r"(?:\.(?!example\b|sample\b|template\b|dist\b|schema\b)[\w-]+)?(?:\s|$)"
)
GIT_NO_VERIFY_RE = re.compile(
    _GIT_PREFIX + r"(?:commit\b.*(?:\s--no-verify\b|\s-n\b)|push\b.*\s--no-verify\b)"
)
GIT_FORCE_PUSH_RE = re.compile(
    _GIT_PREFIX + r"push\b.*(?:\s--force\b|\s-f\b)"
)
CMD_SPLIT_RE = re.compile(r"\s*(?:&&|\|\||;|\||\n)\s*")
WRITE_TOOL_NAMES = frozenset({"write_file", "write_to_file"})


def _split_segments(cmd: str) -> list[str]:
    """Split a compound shell command into trimmed simple segments."""
    return [seg.strip() for seg in CMD_SPLIT_RE.split(cmd) if seg.strip()]


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _is_temp_or_artifact_path(path: Path, payload: dict[str, Any]) -> bool:
    """Return True only when ``path`` lives in a real temp or artifact dir.

    Workspace paths (even if a repo itself is cloned under a folder named
    ``scratch/`` or ``var/``) take precedence and are NOT treated as temp.
    """
    norm = Path(os.path.normpath(str(path)))

    for ws in payload.get("workspacePaths") or []:
        if isinstance(ws, str) and ws:
            ws_path = Path(os.path.normpath(ws))
            if _is_relative_to(norm, ws_path):
                return False

    artifact_dir = payload.get("artifactDirectoryPath")
    if isinstance(artifact_dir, str) and artifact_dir:
        if _is_relative_to(norm, Path(os.path.normpath(artifact_dir))):
            return True

    temp_roots = [
        Path("/tmp"),
        Path("/private/tmp"),
        Path("/var/folders"),
        Path("/private/var/folders"),
        Path(os.path.normpath(tempfile.gettempdir())),
    ]
    return any(_is_relative_to(norm, root) for root in temp_roots)


def _detect_js_package_manager(payload: dict[str, Any]) -> tuple[str, str] | None:
    """Return ``(manager, lockfile)`` when the active repo has a single JS lockfile."""
    candidates: list[str] = []
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd:
        candidates.append(cwd)
    for ws in payload.get("workspacePaths") or []:
        if isinstance(ws, str) and ws and ws not in candidates:
            candidates.append(ws)

    for raw_dir in candidates:
        root = Path(raw_dir)
        if not root.is_dir():
            continue
        found = [
            (mgr, lock)
            for lock, mgr in JS_LOCKFILE_MAP
            if (root / lock).is_file()
        ]
        managers = {mgr for mgr, _ in found}
        if len(managers) == 1:
            return found[0]
        if found:
            return None
    return None


def _evaluate_command_segment(
    seg: str, payload: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    if SHELL_BARE_PIP_INSTALL_RE.search(seg):
        return {
            "decision": "deny",
            "reason": (
                "Blocked by agy-clean-craft: Never use bare 'pip install'. "
                "Use 'uv add <pkg>', 'uv sync', or 'uv run' instead."
            ),
        }
    pm_match = JS_PM_INSTALL_RE.search(seg)
    if pm_match and payload is not None:
        used_pm = pm_match.group(1)
        expected = _detect_js_package_manager(payload)
        if expected is not None and expected[0] != used_pm:
            exp_pm, lockfile = expected
            return {
                "decision": "deny",
                "reason": (
                    f"Blocked by agy-clean-craft: This repository uses '{exp_pm}' "
                    f"({lockfile}). Use '{exp_pm}' instead of '{used_pm}' "
                    "to avoid lockfile drift."
                ),
            }
    if BLIND_GIT_ADD_RE.search(seg):
        return {
            "decision": "deny",
            "reason": (
                "Blocked by agy-clean-craft: Stage files explicitly "
                "('git add <file1> <file2>') instead of blind 'git add .'."
            ),
        }
    if ENV_GIT_ADD_RE.search(seg):
        return {
            "decision": "deny",
            "reason": (
                "Blocked by agy-clean-craft: Do not stage '.env' files "
                "(commit only '.env.example' templates)."
            ),
        }
    if GIT_NO_VERIFY_RE.search(seg):
        return {
            "decision": "ask",
            "reason": (
                "agy-clean-craft: Skipping git hooks with '--no-verify' "
                "requires explicit confirmation."
            ),
        }
    if GIT_FORCE_PUSH_RE.search(seg) and "--force-with-lease" not in seg:
        return {
            "decision": "ask",
            "reason": (
                "agy-clean-craft: Force pushing without '--force-with-lease' "
                "requires explicit confirmation."
            ),
        }
    return None


def evaluate_pre_tool_use(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate a PreToolUse event payload and return an allow/ask/deny decision."""
    tool_call = payload.get("toolCall") or {}
    tool_name = tool_call.get("name", "")
    args = tool_call.get("args") or {}

    if tool_name in WRITE_TOOL_NAMES:
        raw_path = str(args.get("Path") or args.get("TargetFile") or "")
        if raw_path:
            path = Path(raw_path)
            is_throwaway = any(
                pattern.match(path.name) for pattern in THROWAWAY_PATTERNS
            )
            if is_throwaway and not _is_temp_or_artifact_path(path, payload):
                return {
                    "decision": "deny",
                    "reason": (
                        f"Blocked by agy-clean-craft: Do not create throwaway script "
                        f"'{path.name}' in the project. Run the real test suite, "
                        "use an inline one-liner, or write temporary files to /tmp "
                        "or your session scratch directory."
                    ),
                }

    if tool_name == "run_command":
        cmd = str(args.get("CommandLine") or args.get("command") or "")
        pending_ask: dict[str, Any] | None = None
        for seg in _split_segments(cmd):
            verdict = _evaluate_command_segment(seg, payload)
            if verdict is None:
                continue
            if verdict["decision"] == "deny":
                return verdict
            pending_ask = verdict
        if pending_ask is not None:
            return pending_ask

    return {"decision": "allow"}


def main() -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        print(json.dumps({"decision": "allow"}))
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        print(json.dumps({"decision": "allow"}))
        return 0

    result = evaluate_pre_tool_use(payload)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
