#!/usr/bin/env python3
"""Standalone, zero-dependency repository hygiene auditor for /clean-ship.

Works both inside the agy-clean-craft repository and when copied standalone
into ``~/.gemini/config/skills/clean-ship/scripts/audit.py``.
"""

from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import re
import subprocess
import sys
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

DEFAULT_SKIP_DIRS = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".tox",
        ".nox",
        ".eggs",
        "node_modules",
        "dist",
        "build",
        ".next",
        ".nuxt",
        "target",
        ".terraform",
        ".gradle",
        ".mvn",
        ".svelte-kit",
        ".turbo",
        "obj",
    }
)

THROWAWAY_SCRIPT_RE = re.compile(
    r"^(debug|tmp|test_quick|verify|check_|dump_|scratch).*"
    r"\.(py|js|mjs|cjs|ts|mts|cts|sh|bash|zsh|rb|go|rs|ps1)$"
)
THROWAWAY_PY_RE = THROWAWAY_SCRIPT_RE
BACKUP_FILE_RE = re.compile(r"^.*\.(bak|orig)$")
THROWAWAY_PATTERNS = (THROWAWAY_SCRIPT_RE, BACKUP_FILE_RE)

UNQUOTED_MERMAID_SQUARE_RE = re.compile(r"\[[^\"\]\n]*\([^\]\n]*\)[^\"\]\n]*\]")
UNQUOTED_MERMAID_CURLY_RE = re.compile(r"\{[^\"\}\n]*\([^\}\n]*\)[^\"\}\n]*\}")
MERMAID_HTML_TAG_RE = re.compile(
    r"</?(?:br|b|i|strong|em|span|div|u|p)\s*/?>", re.IGNORECASE
)

BARE_PIP_INSTALL_RE = re.compile(
    r"(?:(?<![\w-])pip3?\s+install\b|(?<![\w-])python3?\s+-m\s+pip\s+install\b)"
)

IGNORE_INLINE_RE = re.compile(
    r"(?:#|//)\s*(?:agy:\s*ignore|noqa:\s*agy[\w-]*)", re.IGNORECASE
)

JS_TS_EXTENSIONS = frozenset(
    {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"}
)
JS_EMPTY_CATCH_RE = re.compile(
    r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}|"
    r"\.catch\s*\(\s*(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>\s*\{\s*\}\s*\)"
)
GO_EMPTY_ERR_RE = re.compile(r"\bif\s+[A-Za-z_]\w*\s*!=\s*nil\s*\{\s*\}")
RUST_EMPTY_ERR_RE = re.compile(r"\bErr\s*\(\s*_\s*\)\s*=>\s*\{\s*\}")
RUST_UNWRAP_RE = re.compile(r"\.unwrap\(\s*\)")
RUST_BLANKET_ALLOW_RE = re.compile(
    r"#!?\s*\[\s*allow\s*\(\s*(?:warnings|clippy::all)\b"
)
RUST_TEST_DIRS = frozenset({"tests", "benches", "examples"})

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    (
        "Private key block",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    ),
    (
        "GitHub token",
        re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})\b"),
    ),
    ("AWS access key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    (
        "API secret key (sk-...)",
        re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{24,}\b"),
    ),
)
PLACEHOLDER_RE = re.compile(
    r"(?:example|placeholder|your[_-]|dummy|fake|test[_-]?key|xxxx|0000|redacted)",
    re.IGNORECASE,
)
ALLOWED_ENV_NAMES = frozenset(
    {".env.example", ".env.sample", ".env.template", ".env.dist", ".env.schema"}
)
PATH_EXTENSIONS = (
    ".py",
    ".md",
    ".json",
    ".toml",
    ".yaml",
    ".yml",
    ".svg",
    ".png",
    ".sh",
    ".ts",
    ".tsx",
    ".mts",
    ".cts",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".cs",
    ".rb",
    ".tf",
)
SHELL_LANGS = frozenset({"", "bash", "sh", "shell", "zsh", "console"})


@dataclass(frozen=True)
class Finding:
    """Single structured audit finding."""

    code: str
    message: str
    path: str | None = None
    line: int | None = None

    def format_github(self) -> str:
        loc_parts: list[str] = []
        if self.path:
            loc_parts.append(f"file={self.path}")
        if self.line is not None:
            loc_parts.append(f"line={self.line}")
        loc = f" {','.join(loc_parts)}" if loc_parts else ""
        return f"::error{loc},title={self.code}::{self.message}"


@dataclass(frozen=True)
class AuditConfig:
    """Optional config from .agy-clean-craft.json, pyproject.toml, or package.json."""

    ignore_paths: tuple[str, ...] = ()
    ignore_checks: frozenset[str] = frozenset()
    skip_dirs: frozenset[str] = DEFAULT_SKIP_DIRS


def _config_from_dict(section: dict[str, Any]) -> AuditConfig:
    raw_paths = section.get("ignore_paths", [])
    raw_checks = section.get("ignore_checks", [])
    raw_skip = section.get("skip_dirs", [])

    ignore_paths = tuple(str(p) for p in raw_paths if isinstance(p, str))
    ignore_checks = frozenset(str(c) for c in raw_checks if isinstance(c, str))
    skip_dirs = DEFAULT_SKIP_DIRS | frozenset(
        str(d) for d in raw_skip if isinstance(d, str)
    )
    return AuditConfig(
        ignore_paths=ignore_paths,
        ignore_checks=ignore_checks,
        skip_dirs=skip_dirs,
    )


def load_config(repo_root: Path) -> AuditConfig:
    """Load config from .agy-clean-craft.json, pyproject.toml, or package.json."""
    json_cfg = repo_root / ".agy-clean-craft.json"
    if json_cfg.is_file():
        try:
            data = json.loads(json_cfg.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = None
        if isinstance(data, dict):
            return _config_from_dict(data)

    pyproject = repo_root / "pyproject.toml"
    if pyproject.is_file():
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            data = None
        if isinstance(data, dict):
            section = data.get("tool", {}).get("agy-clean-craft")
            if isinstance(section, dict):
                return _config_from_dict(section)

    pkg_json = repo_root / "package.json"
    if pkg_json.is_file():
        try:
            data = json.loads(pkg_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = None
        if isinstance(data, dict):
            section = data.get("agy-clean-craft")
            if isinstance(section, dict):
                return _config_from_dict(section)

    return AuditConfig()


def _is_ignored(rel: Path, config: AuditConfig) -> bool:
    rel_posix = rel.as_posix()
    if any(part in config.skip_dirs for part in rel.parts):
        return True
    return any(fnmatch.fnmatch(rel_posix, pat) for pat in config.ignore_paths)


def _git_file_sets(repo_root: Path) -> tuple[list[Path], set[Path]] | None:
    """Return ``(all_files, untracked_files)`` relative to repo_root via git.

    Returns ``None`` if ``repo_root`` is not a git repository or git is absent.
    """
    try:
        inside = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if inside.returncode != 0 or inside.stdout.strip() != "true":
            return None

        tracked = subprocess.run(
            ["git", "-C", str(repo_root), "ls-files", "-z"],
            capture_output=True,
            timeout=5,
            check=False,
        )
        untracked = subprocess.run(
            [
                "git",
                "-C",
                str(repo_root),
                "ls-files",
                "--others",
                "--exclude-standard",
                "-z",
            ],
            capture_output=True,
            timeout=5,
            check=False,
        )
        if tracked.returncode != 0 or untracked.returncode != 0:
            return None
    except (OSError, subprocess.SubprocessError):
        return None

    def _decode_z(raw: bytes) -> list[Path]:
        return [
            Path(entry.decode("utf-8", errors="surrogateescape"))
            for entry in raw.split(b"\x00")
            if entry
        ]

    tracked_paths = _decode_z(tracked.stdout)
    untracked_paths = _decode_z(untracked.stdout)
    all_paths = sorted(set(tracked_paths) | set(untracked_paths))
    return all_paths, set(untracked_paths)


def _iter_repo_files(
    repo_root: Path, config: AuditConfig
) -> tuple[list[Path], set[Path] | None]:
    """List candidate relative file paths, respecting ``.gitignore`` when possible."""
    git_info = _git_file_sets(repo_root)
    if git_info is not None:
        all_paths, untracked = git_info
        filtered = [
            rel
            for rel in all_paths
            if not _is_ignored(rel, config) and (repo_root / rel).is_file()
        ]
        return filtered, untracked

    files: list[Path] = []
    for path in sorted(repo_root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(repo_root)
        if not _is_ignored(rel, config):
            files.append(rel)
    return files, None


def detect_stacks(repo_root: Path, rel_files: list[Path] | None = None) -> list[str]:
    """Detect primary repository stacks from manifests and file extensions."""
    stacks: list[str] = []
    if (
        (repo_root / "pyproject.toml").is_file()
        or (repo_root / "uv.lock").is_file()
        or (repo_root / "setup.py").is_file()
        or (repo_root / "requirements.txt").is_file()
        or (rel_files is not None and any(p.suffix == ".py" for p in rel_files))
    ):
        stacks.append("python")
    if (repo_root / "package.json").is_file():
        stacks.append("node")
    if (repo_root / "go.mod").is_file():
        stacks.append("go")
    if (repo_root / "Cargo.toml").is_file():
        stacks.append("rust")
    if any(
        (repo_root / m).is_file()
        for m in ("pom.xml", "build.gradle", "build.gradle.kts")
    ):
        stacks.append("java")
    if (
        any(repo_root.glob("*.csproj"))
        or any(repo_root.glob("*.sln"))
        or (
            rel_files is not None
            and any(p.suffix in {".csproj", ".fsproj", ".sln"} for p in rel_files)
        )
    ):
        stacks.append("dotnet")
    if rel_files is not None and any(p.suffix == ".tf" for p in rel_files):
        stacks.append("terraform")
    if any(
        (repo_root / m).is_file()
        for m in ("Dockerfile", "compose.yaml", "compose.yml", "docker-compose.yml")
    ):
        stacks.append("docker")
    return stacks


def _extract_fenced_blocks(text: str) -> list[tuple[str, str, int]]:
    """Extract top-level fenced code blocks respecting 3+ backtick fence lengths.

    Returns ``(language, body, start_line_1based)`` tuples. Outer fences with 4+
    backticks cleanly enclose inner 3-backtick markdown examples.
    """
    blocks: list[tuple[str, str, int]] = []
    lines = text.splitlines()
    in_fence = False
    fence_char = ""
    fence_len = 0
    lang = ""
    start_line = 0
    buf: list[str] = []

    for idx, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if not in_fence:
            match = re.match(r"^(`{3,}|~{3,})\s*([a-zA-Z0-9_-]*)\s*$", stripped)
            if match:
                in_fence = True
                fence_char = match.group(1)[0]
                fence_len = len(match.group(1))
                lang = match.group(2).lower()
                start_line = idx + 1
                buf = []
        else:
            close_re = rf"^{re.escape(fence_char)}{{{fence_len},}}\s*$"
            if re.match(close_re, stripped):
                blocks.append((lang, "\n".join(buf), start_line))
                in_fence = False
            else:
                buf.append(line)

    return blocks


def _is_broad_exception_type(exc_type: ast.expr | None) -> bool:
    if exc_type is None:
        return True
    if isinstance(exc_type, ast.Name):
        return exc_type.id in {"Exception", "BaseException"}
    if isinstance(exc_type, ast.Tuple):
        return any(_is_broad_exception_type(elt) for elt in exc_type.elts)
    return False


def _is_silent_handler(handler: ast.ExceptHandler) -> bool:
    """Return True if a broad except handler swallows errors silently."""
    if not _is_broad_exception_type(handler.type):
        return False
    if len(handler.body) != 1:
        return False
    stmt = handler.body[0]
    if isinstance(stmt, (ast.Pass, ast.Continue)):
        return True
    if isinstance(stmt, ast.Return):
        return stmt.value is None or (
            isinstance(stmt.value, ast.Constant) and stmt.value.value is None
        )
    return isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)


def _check_throwaway(
    rel_files: list[Path], untracked: set[Path] | None
) -> list[Finding]:
    """Flag backup files anywhere and throwaway .py scripts at root or untracked."""
    findings: list[Finding] = []
    for rel in rel_files:
        name = rel.name
        if BACKUP_FILE_RE.match(name):
            findings.append(
                Finding(
                    code="throwaway-file",
                    path=rel.as_posix(),
                    message=(
                        f"Throwaway file detected: '{rel.as_posix()}' "
                        "(delete or move to /tmp)"
                    ),
                )
            )
            continue
        if THROWAWAY_SCRIPT_RE.match(name):
            at_root = len(rel.parts) == 1
            is_untracked = untracked is not None and rel in untracked
            if at_root or is_untracked:
                findings.append(
                    Finding(
                        code="throwaway-file",
                        path=rel.as_posix(),
                        message=(
                            f"Throwaway file detected: '{rel.as_posix()}' "
                            "(delete or move to /tmp)"
                        ),
                    )
                )
    return findings


def _check_python_ast(repo_root: Path, rel_files: list[Path]) -> list[Finding]:
    findings: list[Finding] = []
    for rel in rel_files:
        if rel.suffix != ".py":
            continue
        try:
            source = (repo_root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        lines = source.splitlines()
        try:
            tree = ast.parse(source, filename=rel.as_posix())
        except SyntaxError as exc:
            findings.append(
                Finding(
                    code="python-syntax",
                    path=rel.as_posix(),
                    line=exc.lineno,
                    message=(
                        f"Syntax error in '{rel.as_posix()}:{exc.lineno}': {exc.msg}"
                    ),
                )
            )
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and _is_silent_handler(node):
                line_text = lines[node.lineno - 1] if node.lineno <= len(lines) else ""
                if IGNORE_INLINE_RE.search(line_text):
                    continue
                findings.append(
                    Finding(
                        code="silent-error",
                        path=rel.as_posix(),
                        line=node.lineno,
                        message=(
                            f"Silent broad exception handler in "
                            f"'{rel.as_posix()}:{node.lineno}' "
                            "(avoid swallowing broad exceptions; "
                            "add '# agy: ignore' if intentional)"
                        ),
                    )
                )
    return findings


def _check_polyglot_silent_errors(
    repo_root: Path, rel_files: list[Path]
) -> list[Finding]:
    """Flag empty catch blocks in JS/TS and empty ``if err != nil {}`` in Go."""
    findings: list[Finding] = []
    for rel in rel_files:
        if rel.suffix in JS_TS_EXTENSIONS:
            pattern = JS_EMPTY_CATCH_RE
            hint = "avoid empty catch block; add '// agy: ignore' if intentional"
        elif rel.suffix == ".go":
            pattern = GO_EMPTY_ERR_RE
            hint = (
                "avoid empty 'if err != nil {}' block; "
                "add '// agy: ignore' if intentional"
            )
        else:
            continue

        try:
            source = (repo_root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        lines = source.splitlines()
        for match in pattern.finditer(source):
            line_no = source.count("\n", 0, match.start()) + 1
            line_text = lines[line_no - 1] if line_no <= len(lines) else ""
            if IGNORE_INLINE_RE.search(line_text):
                continue
            findings.append(
                Finding(
                    code="silent-error",
                    path=rel.as_posix(),
                    line=line_no,
                    message=(
                        f"Silent error handler in '{rel.as_posix()}:{line_no}' ({hint})"
                    ),
                )
            )
    return findings


def _rust_cfg_test_lines(lines: list[str]) -> set[int]:
    """Return 1-based line numbers inside ``#[cfg(test)]`` blocks."""
    test_lines: set[int] = set()
    pending_test = False
    in_block = False
    brace_depth = 0

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not in_block and re.match(r"^#\s*\[\s*cfg\s*\(\s*test\s*\)\s*\]", stripped):
            pending_test = True
            test_lines.add(idx)
            continue
        if pending_test or in_block:
            test_lines.add(idx)
            opens = line.count("{")
            closes = line.count("}")
            if pending_test and opens > 0:
                in_block = True
                pending_test = False
                brace_depth = opens - closes
                if brace_depth <= 0:
                    in_block = False
            elif in_block:
                brace_depth += opens - closes
                if brace_depth <= 0:
                    in_block = False
            elif pending_test and stripped.endswith(";"):
                pending_test = False
    return test_lines


def _check_rust_slop(repo_root: Path, rel_files: list[Path]) -> list[Finding]:
    """Flag Rust prod ``.unwrap()``, ``Err(_) => {}``, and blanket ``allow``."""
    findings: list[Finding] = []
    for rel in rel_files:
        if rel.suffix != ".rs":
            continue
        try:
            source = (repo_root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        lines = source.splitlines()
        in_test_file = (
            any(part in RUST_TEST_DIRS for part in rel.parts[:-1])
            or rel.name.endswith("_test.rs")
            or rel.name == "tests.rs"
        )
        cfg_test_lines = _rust_cfg_test_lines(lines)

        for match in RUST_EMPTY_ERR_RE.finditer(source):
            line_no = source.count("\n", 0, match.start()) + 1
            line_text = lines[line_no - 1] if line_no <= len(lines) else ""
            if IGNORE_INLINE_RE.search(line_text):
                continue
            findings.append(
                Finding(
                    code="silent-error",
                    path=rel.as_posix(),
                    line=line_no,
                    message=(
                        f"Silent error handler in '{rel.as_posix()}:{line_no}' "
                        "(avoid empty 'Err(_) => {}'; "
                        "add '// agy: ignore' if intentional)"
                    ),
                )
            )

        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("//") or IGNORE_INLINE_RE.search(line):
                continue
            if RUST_BLANKET_ALLOW_RE.search(line):
                findings.append(
                    Finding(
                        code="rust-blanket-allow",
                        path=rel.as_posix(),
                        line=idx,
                        message=(
                            f"Blanket lint suppression in '{rel.as_posix()}:{idx}' "
                            "(avoid '#[allow(warnings)]' / '#[allow(clippy::all)]'; "
                            "add '// agy: ignore' if intentional)"
                        ),
                    )
                )
            if (
                not in_test_file
                and idx not in cfg_test_lines
                and RUST_UNWRAP_RE.search(line)
            ):
                findings.append(
                    Finding(
                        code="rust-unwrap",
                        path=rel.as_posix(),
                        line=idx,
                        message=(
                            f"Unchecked '.unwrap()' in production Rust code at "
                            f"'{rel.as_posix()}:{idx}' "
                            "(prefer '?', '.expect(...)', or explicit handling; "
                            "add '// agy: ignore' if intentional)"
                        ),
                    )
                )
    return findings


def _check_merge_conflicts(repo_root: Path, rel_files: list[Path]) -> list[Finding]:
    """Detect leftover Git merge conflict marker pairs (e.g. from parallel agents)."""
    findings: list[Finding] = []
    for rel in rel_files:
        try:
            raw = (repo_root / rel).read_bytes()
        except OSError:
            continue
        if b"\x00" in raw:
            continue
        text = raw.decode("utf-8", errors="ignore")
        open_line: int | None = None
        for idx, line in enumerate(text.splitlines(), start=1):
            if line.startswith("<<<<<<< "):
                open_line = idx
            elif open_line is not None and line.startswith(">>>>>>> "):
                findings.append(
                    Finding(
                        code="merge-conflict",
                        path=rel.as_posix(),
                        line=open_line,
                        message=(
                            f"Unresolved merge conflict marker in "
                            f"'{rel.as_posix()}:{open_line}'"
                        ),
                    )
                )
                open_line = None
    return findings


def _check_secrets(repo_root: Path, rel_files: list[Path]) -> list[Finding]:
    """Flag unignored .env files and high-confidence leaked credentials."""
    findings: list[Finding] = []
    for rel in rel_files:
        name = rel.name
        if (
            name == ".env" or name.startswith(".env.")
        ) and name not in ALLOWED_ENV_NAMES:
            findings.append(
                Finding(
                    code="secret-env-file",
                    path=rel.as_posix(),
                    message=(
                        f"Unignored environment file detected: '{rel.as_posix()}' "
                        "(add to .gitignore and keep only .env.example)"
                    ),
                )
            )
            continue

        try:
            raw = (repo_root / rel).read_bytes()
        except OSError:
            continue
        if b"\x00" in raw or len(raw) > 2_000_000:
            continue
        text = raw.decode("utf-8", errors="ignore")
        for idx, line in enumerate(text.splitlines(), start=1):
            if IGNORE_INLINE_RE.search(line) or PLACEHOLDER_RE.search(line):
                continue
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append(
                        Finding(
                            code="secret-leak",
                            path=rel.as_posix(),
                            line=idx,
                            message=(
                                f"Potential {label} detected in "
                                f"'{rel.as_posix()}:{idx}' "
                                "(remove secret or rotate key; "
                                "use '# agy: ignore' for fixtures)"
                            ),
                        )
                    )
                    break
    return findings


def _check_readme(repo_root: Path, config: AuditConfig) -> list[Finding]:
    readme_path = repo_root / "README.md"
    if not readme_path.is_file():
        return [
            Finding(
                code="readme-missing",
                path="README.md",
                message="Missing 'README.md' at repository root",
            )
        ]

    findings: list[Finding] = []
    text = readme_path.read_text(encoding="utf-8")
    blocks = _extract_fenced_blocks(text)

    if "readme-visual" not in config.ignore_checks:
        has_mermaid = any(lang == "mermaid" for lang, _, _ in blocks)
        has_image = "![" in text or "<img " in text.lower()
        if not (has_mermaid or has_image):
            findings.append(
                Finding(
                    code="readme-visual",
                    path="README.md",
                    message=(
                        "README.md is missing a visual overview "
                        "(Mermaid diagram or screenshot/chart)"
                    ),
                )
            )

    for lang, block, start_line in blocks:
        if lang == "mermaid":
            for offset, mline in enumerate(block.splitlines()):
                line_no = start_line + offset
                for regex in (UNQUOTED_MERMAID_SQUARE_RE, UNQUOTED_MERMAID_CURLY_RE):
                    for match in regex.findall(mline):
                        findings.append(
                            Finding(
                                code="readme-mermaid-quotes",
                                path="README.md",
                                line=line_no,
                                message=(
                                    f"Unquoted parentheses in Mermaid label "
                                    f"'{match}' in README.md:{line_no} "
                                    '(wrap label in double quotes: ["..."])'
                                ),
                            )
                        )
                html_match = MERMAID_HTML_TAG_RE.search(mline)
                if html_match:
                    findings.append(
                        Finding(
                            code="readme-mermaid-html",
                            path="README.md",
                            line=line_no,
                            message=(
                                f"HTML tag '{html_match.group(0)}' inside Mermaid "
                                f"diagram in README.md:{line_no} (avoid HTML in labels)"
                            ),
                        )
                    )
        elif lang in SHELL_LANGS:
            for offset, sline in enumerate(block.splitlines()):
                stripped = sline.strip()
                if stripped.startswith("#"):
                    continue
                for seg in re.split(r"\s*(?:&&|\|\||;|\|)\s*", stripped):
                    if "uv pip install" in seg:
                        continue
                    if BARE_PIP_INSTALL_RE.search(seg):
                        line_no = start_line + offset
                        findings.append(
                            Finding(
                                code="readme-bare-pip",
                                path="README.md",
                                line=line_no,
                                message=(
                                    f"Bare 'pip install' found in README.md:{line_no} "
                                    f"('{stripped}'); use 'uv' instead"
                                ),
                            )
                        )
                        break

    if "## Newcomer Map" in text:
        before, _, after = text.partition("## Newcomer Map")
        section_start = before.count("\n") + 1
        section = after.split("\n## ", maxsplit=1)[0]
        for offset, line in enumerate(section.splitlines()):
            if not line.strip().startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not cells:
                continue
            code_match = re.match(r"^`([^`]+)`$", cells[0])
            if not code_match:
                continue
            candidate = code_match.group(1)
            is_path = "/" in candidate or candidate.endswith(PATH_EXTENSIONS)
            if (
                is_path
                and "<" not in candidate
                and "*" not in candidate
                and not (repo_root / candidate).exists()
            ):
                line_no = section_start + offset
                findings.append(
                    Finding(
                        code="readme-broken-path",
                        path="README.md",
                        line=line_no,
                        message=(
                            f"Broken path in README.md Newcomer Map: "
                            f"'{candidate}' does not exist"
                        ),
                    )
                )

    return findings


def audit_repository_detailed(repo_root: Path) -> list[Finding]:
    """Run all workspace, AST, conflict, secret, and README checks."""
    config = load_config(repo_root)
    rel_files, untracked = _iter_repo_files(repo_root, config)
    raw_findings: list[Finding] = [
        *_check_throwaway(rel_files, untracked),
        *_check_python_ast(repo_root, rel_files),
        *_check_polyglot_silent_errors(repo_root, rel_files),
        *_check_rust_slop(repo_root, rel_files),
        *_check_merge_conflicts(repo_root, rel_files),
        *_check_secrets(repo_root, rel_files),
        *_check_readme(repo_root, config),
    ]
    return [f for f in raw_findings if f.code not in config.ignore_checks]


def check_throwaway_files(repo_root: Path) -> list[str]:
    """Flag ad-hoc throwaway scripts or backup files in the repository."""
    config = load_config(repo_root)
    rel_files, untracked = _iter_repo_files(repo_root, config)
    return [f.message for f in _check_throwaway(rel_files, untracked)]


def check_python_ast_slop(repo_root: Path) -> list[str]:
    """Scan Python files for silent broad try/except blocks."""
    config = load_config(repo_root)
    rel_files, _ = _iter_repo_files(repo_root, config)
    return [f.message for f in _check_python_ast(repo_root, rel_files)]


def check_readme_pillars(repo_root: Path) -> list[str]:
    """Validate README.md against the 3-pillar visual and uv standard."""
    config = load_config(repo_root)
    return [f.message for f in _check_readme(repo_root, config)]


def audit_repository(repo_root: Path) -> list[str]:
    """Return formatted finding strings for ``repo_root``."""
    return [f.message for f in audit_repository_detailed(repo_root)]


def format_report(
    repo_root: Path, findings: list[Finding], output_format: str = "text"
) -> str:
    """Format audit findings as ``text``, ``json``, or ``github`` annotations."""
    if output_format == "json":
        stacks = detect_stacks(repo_root)
        payload: dict[str, Any] = {
            "repo": str(repo_root),
            "status": "ok" if not findings else "fail",
            "stacks": stacks,
            "count": len(findings),
            "findings": [asdict(f) for f in findings],
        }
        return json.dumps(payload, indent=2)

    if output_format == "github":
        return "\n".join(f.format_github() for f in findings)

    if not findings:
        return (
            f"[LGTM] {repo_root}: zero throwaway scripts, silent errors, "
            "conflicts, secrets, or README issues."
        )
    lines = [f"[FAIL] {len(findings)} issue(s) found in {repo_root}:"]
    lines.extend(f"  - [{f.code}] {f.message}" for f in findings)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="audit.py",
        description="Standalone repository hygiene auditor for /clean-ship.",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=Path.cwd(),
        help="Repository root to inspect (default: current directory).",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json", "github"],
        default="text",
        help="Output format (default: text).",
    )
    args = parser.parse_args(argv)
    findings = audit_repository_detailed(args.repo.resolve())
    report = format_report(args.repo, findings, args.format)
    if report:
        print(report)
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
