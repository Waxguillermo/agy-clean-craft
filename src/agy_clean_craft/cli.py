"""CLI to install, check, audit, and uninstall Antigravity rules, agents, and skills."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from agy_clean_craft import get_bundle_root
from agy_clean_craft.audit import audit_repository_detailed, format_report

REPO_ROOT = get_bundle_root()
DEFAULT_TARGET = Path.home() / ".gemini" / "config"
BEGIN_MARKER = "<!-- BEGIN agy-clean-craft -->"
END_MARKER = "<!-- END agy-clean-craft -->"


def _merge_managed_block(existing_text: str, managed_content: str) -> str:
    """Insert or update the managed rule block without overwriting user rules."""
    clean_managed = managed_content.strip()
    block = f"{BEGIN_MARKER}\n{clean_managed}\n{END_MARKER}\n"

    if not existing_text.strip() or existing_text.strip() == clean_managed:
        return block

    if BEGIN_MARKER in existing_text and END_MARKER in existing_text:
        before, _, remainder = existing_text.partition(BEGIN_MARKER)
        _, _, after = remainder.partition(END_MARKER)
        prefix = before.rstrip()
        suffix = after.lstrip()
        parts = [p for p in (prefix, block.strip(), suffix) if p]
        return "\n\n".join(parts) + "\n"

    return existing_text.rstrip() + "\n\n" + block


def _remove_managed_block(existing_text: str) -> tuple[str, bool]:
    """Remove the agy-clean-craft rule block, returning ``(remaining, changed)``."""
    if BEGIN_MARKER not in existing_text or END_MARKER not in existing_text:
        return existing_text, False
    before, _, remainder = existing_text.partition(BEGIN_MARKER)
    _, _, after = remainder.partition(END_MARKER)
    parts = [p for p in (before.strip(), after.strip()) if p]
    return (("\n\n".join(parts) + "\n") if parts else ""), True


def _link_or_copy(src: Path, dst: Path, relative_target: str) -> None:
    """Symlink ``dst`` to ``relative_target``, falling back to copy on OSError."""
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    try:
        dst.symlink_to(relative_target)
    except OSError:
        shutil.copy2(src, dst)


def sync_customizations(
    target_dir: Path,
    source_root: Path | None = None,
    *,
    skills_only: bool = False,
) -> list[Path]:
    """Merge AGENTS.md and copy skills/agents into the target Antigravity config dir."""
    root = source_root if source_root is not None else get_bundle_root()
    installed: list[Path] = []

    if not skills_only:
        rules_src = root / "rules" / "AGENTS.md"
        rules_dir = target_dir / "rules"
        rules_dir.mkdir(parents=True, exist_ok=True)

        root_rule = target_dir / "AGENTS.md"
        existing_text = (
            root_rule.read_text(encoding="utf-8") if root_rule.is_file() else ""
        )
        merged_text = _merge_managed_block(
            existing_text, rules_src.read_text(encoding="utf-8")
        )
        root_rule.write_text(merged_text, encoding="utf-8")
        installed.append(root_rule)

        nested_rule = rules_dir / "AGENTS.md"
        _link_or_copy(root_rule, nested_rule, "../AGENTS.md")
        installed.append(nested_rule)

        agents_src = root / "agents"
        if agents_src.is_dir():
            agents_dst = target_dir / "agents"
            agents_dst.mkdir(parents=True, exist_ok=True)
            for agent_file in sorted(agents_src.glob("*.md")):
                dest_agent = agents_dst / agent_file.name
                shutil.copy2(agent_file, dest_agent)
                installed.append(dest_agent)

    skills_src = root / "skills"
    for skill_file in sorted(skills_src.glob("*/SKILL.md")):
        skill_dir = skill_file.parent
        dest_dir = target_dir / "skills" / skill_dir.name
        if dest_dir.is_symlink():
            dest_dir.unlink()
        shutil.copytree(
            skill_dir,
            dest_dir,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        installed.append(dest_dir / "SKILL.md")

    return installed


def uninstall_customizations(
    target_dir: Path, source_root: Path | None = None
) -> list[Path]:
    """Remove agy-clean-craft rules, agents, and skills while keeping user rules."""
    root = source_root if source_root is not None else get_bundle_root()
    removed: list[Path] = []

    root_rule = target_dir / "AGENTS.md"
    nested_rule = target_dir / "rules" / "AGENTS.md"
    if root_rule.is_file():
        remaining, changed = _remove_managed_block(
            root_rule.read_text(encoding="utf-8")
        )
        if changed:
            if remaining:
                root_rule.write_text(remaining, encoding="utf-8")
                if nested_rule.is_file() and not nested_rule.is_symlink():
                    shutil.copy2(root_rule, nested_rule)
            else:
                root_rule.unlink()
                if nested_rule.is_symlink() or nested_rule.is_file():
                    nested_rule.unlink()
            removed.append(root_rule)

    agents_src = root / "agents"
    if agents_src.is_dir():
        for agent_file in sorted(agents_src.glob("*.md")):
            dest_agent = target_dir / "agents" / agent_file.name
            if dest_agent.is_file() or dest_agent.is_symlink():
                dest_agent.unlink()
                removed.append(dest_agent)

    skills_src = root / "skills"
    for skill_file in sorted(skills_src.glob("*/SKILL.md")):
        dest_dir = target_dir / "skills" / skill_file.parent.name
        if dest_dir.is_symlink():
            dest_dir.unlink()
            removed.append(dest_dir)
        elif dest_dir.is_dir():
            shutil.rmtree(dest_dir)
            removed.append(dest_dir)

    return removed


def check_status(
    target_dir: Path,
    source_root: Path | None = None,
    *,
    skills_only: bool = False,
) -> dict[str, bool]:
    """Return installation status for each rule, agent, and skill in target_dir."""
    root = source_root if source_root is not None else get_bundle_root()
    status: dict[str, bool] = {}

    if not skills_only:
        root_rule = target_dir / "AGENTS.md"
        rule_ok = False
        if root_rule.is_file():
            content = root_rule.read_text(encoding="utf-8")
            rule_ok = BEGIN_MARKER in content
        status["rules/AGENTS.md"] = rule_ok

        agents_src = root / "agents"
        if agents_src.is_dir():
            for agent_file in sorted(agents_src.glob("*.md")):
                rel = f"agents/{agent_file.name}"
                status[rel] = (target_dir / rel).is_file()

    for skill_file in sorted((root / "skills").glob("*/SKILL.md")):
        rel = f"skills/{skill_file.parent.name}/SKILL.md"
        status[rel] = (target_dir / rel).is_file()
    return status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agy-sync",
        description="Sync Antigravity rules, agents, and skills or audit a repo.",
    )
    parser.add_argument(
        "action",
        choices=["install", "status", "uninstall", "audit"],
        nargs="?",
        default="install",
        help="Action to run (default: install).",
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=DEFAULT_TARGET,
        help="Target config directory (default: ~/.gemini/config).",
    )
    parser.add_argument(
        "--skills-only",
        action="store_true",
        help="Only install or check skills (leave AGENTS.md and agents untouched).",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=Path.cwd(),
        help="Repository root to inspect for 'audit' (default: current directory).",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json", "github"],
        default="text",
        help="Output format for 'audit' (default: text).",
    )
    args = parser.parse_args(argv)

    if args.action == "audit":
        findings = audit_repository_detailed(args.repo.resolve())
        report = format_report(args.repo, findings, args.format)
        if report:
            print(report)
        return 0 if not findings else 1

    if args.action == "status":
        status = check_status(args.target, skills_only=args.skills_only)
        for item, ok in status.items():
            mark = "OK" if ok else "MISSING"
            print(f"[{mark}] {args.target / item}")
        return 0 if all(status.values()) else 1

    if args.action == "uninstall":
        removed = uninstall_customizations(args.target)
        print(f"Removed {len(removed)} agy-clean-craft entries from {args.target}.")
        return 0

    installed = sync_customizations(args.target, skills_only=args.skills_only)
    print(f"Synced {len(installed)} files to {args.target}:")
    for path in installed:
        print(f"  - {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
