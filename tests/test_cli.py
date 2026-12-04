from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from agy_clean_craft.audit import (
    audit_repository,
    audit_repository_detailed,
    detect_stacks,
    format_report,
)
from agy_clean_craft.cli import (
    BEGIN_MARKER,
    END_MARKER,
    REPO_ROOT,
    check_status,
    main,
    sync_customizations,
    uninstall_customizations,
)
from agy_clean_craft.hooks import evaluate_pre_tool_use


def test_sync_and_status(tmp_path: Path) -> None:
    status_before = check_status(tmp_path)
    assert not any(status_before.values())

    installed = sync_customizations(tmp_path)
    assert len(installed) == 5
    assert (tmp_path / "AGENTS.md").is_file()
    assert (tmp_path / "rules" / "AGENTS.md").exists()
    assert (tmp_path / "agents" / "code-janitor.md").is_file()
    assert (tmp_path / "skills" / "readme-craft" / "SKILL.md").is_file()
    assert (tmp_path / "skills" / "clean-ship" / "SKILL.md").is_file()
    assert (tmp_path / "skills" / "clean-ship" / "scripts" / "audit.py").is_file()

    content = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert BEGIN_MARKER in content
    assert END_MARKER in content

    status_after = check_status(tmp_path)
    assert all(status_after.values())


def test_sync_skills_only_leaves_rules_and_agents_untouched(tmp_path: Path) -> None:
    installed = sync_customizations(tmp_path, skills_only=True)
    assert len(installed) == 2
    assert not (tmp_path / "AGENTS.md").exists()
    assert not (tmp_path / "agents" / "code-janitor.md").exists()
    assert all(check_status(tmp_path, skills_only=True).values())
    assert not all(check_status(tmp_path, skills_only=False).values())


def test_sync_preserves_existing_user_rules_and_is_idempotent(tmp_path: Path) -> None:
    user_rule = "# My Custom Rules\n- Always use strict typing.\n"
    root_rule = tmp_path / "AGENTS.md"
    root_rule.write_text(user_rule, encoding="utf-8")

    # Uninstall without managed block should be a no-op and report nothing removed.
    assert uninstall_customizations(tmp_path) == []
    assert root_rule.read_text(encoding="utf-8") == user_rule

    sync_customizations(tmp_path)
    first_pass = root_rule.read_text(encoding="utf-8")
    assert "# My Custom Rules" in first_pass
    assert BEGIN_MARKER in first_pass
    assert first_pass.count(BEGIN_MARKER) == 1

    sync_customizations(tmp_path)
    second_pass = root_rule.read_text(encoding="utf-8")
    assert second_pass == first_pass
    assert second_pass.count(BEGIN_MARKER) == 1

    removed = uninstall_customizations(tmp_path)
    assert root_rule in removed
    after_uninstall = root_rule.read_text(encoding="utf-8")
    assert "# My Custom Rules" in after_uninstall
    assert BEGIN_MARKER not in after_uninstall
    assert not (tmp_path / "agents" / "code-janitor.md").exists()
    assert not (tmp_path / "skills" / "clean-ship").exists()


def test_cli_entrypoints(tmp_path: Path) -> None:
    assert main(["status", "--target", str(tmp_path)]) == 1
    assert main(["install", "--target", str(tmp_path)]) == 0
    assert main(["status", "--target", str(tmp_path)]) == 0
    assert main(["uninstall", "--target", str(tmp_path)]) == 0
    assert main(["status", "--target", str(tmp_path)]) == 1
    assert main(["audit", "--repo", str(REPO_ROOT)]) == 0
    assert main(["audit", "--repo", str(REPO_ROOT), "--format", "json"]) == 0
    assert main(["audit", "--repo", str(REPO_ROOT), "--format", "github"]) == 0


def test_standalone_audit_script_runs_when_copied_outside_repo(tmp_path: Path) -> None:
    isolated_dir = tmp_path / "standalone_skill" / "scripts"
    isolated_dir.mkdir(parents=True)
    copied = isolated_dir / "audit.py"
    shutil.copy2(REPO_ROOT / "skills" / "clean-ship" / "scripts" / "audit.py", copied)

    result = subprocess.run(
        [sys.executable, str(copied), "--repo", str(REPO_ROOT), "--format", "json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["status"] == "ok"
    assert data["count"] == 0
    assert "python" in data["stacks"]


def test_audit_detects_throwaway_slop_conflicts_secrets_and_readme_issues(
    tmp_path: Path,
) -> None:
    (tmp_path / "debug_quick.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / ".env").write_text("TOKEN=secret\n", encoding="utf-8")
    (tmp_path / ".env.example").write_text("TOKEN=changeme\n", encoding="utf-8")
    fake_key = "AIza" + "B" * 35
    (tmp_path / "config.py").write_text(f'KEY = "{fake_key}"\n', encoding="utf-8")
    conflict_text = "<<<<<<< " + "HEAD\na = 1\n=======\na = 2\n>>>>>>> " + "branch\n"
    (tmp_path / "conflict.txt").write_text(conflict_text, encoding="utf-8")
    (tmp_path / "app.py").write_text(
        "def f(items):\n"
        "    try:\n"
        "        1 / 0\n"
        "    except Exception:\n"
        "        pass\n"
        "    for x in items:\n"
        "        try:\n"
        "            int(x)\n"
        "        except (ValueError, Exception):\n"
        "            continue\n"
        "    try:\n"
        "        return 1\n"
        "    except Exception:  # agy: ignore\n"
        "        return None\n",
        encoding="utf-8",
    )
    (tmp_path / "README.md").write_text(
        "# Demo\n\n"
        "```mermaid\n"
        "flowchart LR\n"
        "    A[Parser (uv)] --> B{Valid (y/n)?}\n"
        '    B --> C["Line 1<br/>Line 2"]\n'
        "```\n\n"
        "```bash\n"
        "uv pip install foo && pip install requests\n"
        "```\n\n"
        "````markdown\n"
        "```bash\n"
        "pip install ignored-inside-4-backticks\n"
        "```\n"
        "````\n\n"
        "## Newcomer Map\n\n"
        "| Path | Purpose |\n"
        "| :--- | :--- |\n"
        "| `missing.py` | Gone |\n",
        encoding="utf-8",
    )

    findings = audit_repository_detailed(tmp_path)
    codes = {f.code for f in findings}
    assert "throwaway-file" in codes
    assert "secret-env-file" in codes
    assert "secret-leak" in codes
    assert "merge-conflict" in codes
    assert "silent-except" in codes
    assert "readme-mermaid-quotes" in codes
    assert "readme-mermaid-html" in codes
    assert "readme-bare-pip" in codes
    assert "readme-broken-path" in codes

    # Only 2 silent-except findings (the `# agy: ignore` handler is skipped).
    silent = [f for f in findings if f.code == "silent-except"]
    assert len(silent) == 2

    # `.env.example` must not be flagged.
    assert not any(f.path == ".env.example" for f in findings)

    # 4-backtick outer markdown block must not trigger bare-pip check.
    assert not any("ignored-inside-4-backticks" in f.message for f in findings)

    # GitHub format emits ::error annotations.
    gh_out = format_report(tmp_path, findings, "github")
    assert "::error " in gh_out


def test_audit_respects_tracked_submodules_and_pyproject_config(tmp_path: Path) -> None:
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "user.email", "t@example.com"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "user.name", "Test"],
        check=True,
        capture_output=True,
    )

    pkg = tmp_path / "src" / "pkg"
    pkg.mkdir(parents=True)
    (pkg / "verify.py").write_text("def verify() -> bool:\n    return True\n")
    (tmp_path / "README.md").write_text("# No Visual Needed\n")
    (tmp_path / "pyproject.toml").write_text(
        '[tool.agy-clean-craft]\nignore_checks = ["readme-visual"]\n'
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "add",
            "src/pkg/verify.py",
            "README.md",
            "pyproject.toml",
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "commit", "-m", "init"],
        check=True,
        capture_output=True,
    )

    # Tracked src/pkg/verify.py is legitimate and must pass.
    assert audit_repository(tmp_path) == []

    # Untracked src/pkg/debug_temp.py must be caught.
    (pkg / "debug_temp.py").write_text("x = 1\n")
    findings = audit_repository(tmp_path)
    assert any("debug_temp.py" in f for f in findings)


def test_detect_stacks(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text("{}\n")
    (tmp_path / "go.mod").write_text("module demo\n")
    assert detect_stacks(tmp_path) == ["node", "go"]


def test_pre_tool_use_hooks() -> None:
    # Blocks throwaway write even when repo itself sits under a `scratch/` folder.
    deny_in_scratch_ws = evaluate_pre_tool_use(
        {
            "workspacePaths": ["/home/user/.gemini/jetski/scratch/my-repo"],
            "toolCall": {
                "name": "write_file",
                "args": {
                    "Path": "/home/user/.gemini/jetski/scratch/my-repo/debug_test.py"
                },
            },
        }
    )
    assert deny_in_scratch_ws["decision"] == "deny"

    # Also supports write_to_file + TargetFile.
    deny_write_to_file = evaluate_pre_tool_use(
        {
            "toolCall": {
                "name": "write_to_file",
                "args": {"TargetFile": "/repo/project/tmp_probe.py"},
            }
        }
    )
    assert deny_write_to_file["decision"] == "deny"

    # Allows /tmp and explicit session artifactDirectoryPath.
    assert (
        evaluate_pre_tool_use(
            {"toolCall": {"name": "write_file", "args": {"Path": "/tmp/debug_test.py"}}}
        )["decision"]
        == "allow"
    )
    assert (
        evaluate_pre_tool_use(
            {
                "artifactDirectoryPath": "/home/user/.gemini/brain/conv-1",
                "toolCall": {
                    "name": "write_file",
                    "args": {
                        "Path": "/home/user/.gemini/brain/conv-1/scratch/debug_test.py"
                    },
                },
            }
        )["decision"]
        == "allow"
    )

    # Compound command bypass `uv pip install foo && pip install bar` is blocked.
    assert (
        evaluate_pre_tool_use(
            {
                "toolCall": {
                    "name": "run_command",
                    "args": {"CommandLine": "uv pip install foo && pip install bar"},
                }
            }
        )["decision"]
        == "deny"
    )
    assert (
        evaluate_pre_tool_use(
            {
                "toolCall": {
                    "name": "run_command",
                    "args": {"CommandLine": "python3 -m pip install requests"},
                }
            }
        )["decision"]
        == "deny"
    )
    assert (
        evaluate_pre_tool_use(
            {
                "toolCall": {
                    "name": "run_command",
                    "args": {"CommandLine": "uv pip install requests"},
                }
            }
        )["decision"]
        == "allow"
    )

    # Git add variants + .env guard.
    for cmd in ("git add .", "git -C repo add -A", "git add --all", "git add *"):
        assert (
            evaluate_pre_tool_use(
                {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}}
            )["decision"]
            == "deny"
        ), cmd

    assert (
        evaluate_pre_tool_use(
            {
                "toolCall": {
                    "name": "run_command",
                    "args": {"CommandLine": "git add .env"},
                }
            }
        )["decision"]
        == "deny"
    )
    assert (
        evaluate_pre_tool_use(
            {
                "toolCall": {
                    "name": "run_command",
                    "args": {"CommandLine": "git add .env.example"},
                }
            }
        )["decision"]
        == "allow"
    )

    # Risky flags prompt with `ask` rather than hard deny.
    assert (
        evaluate_pre_tool_use(
            {
                "toolCall": {
                    "name": "run_command",
                    "args": {"CommandLine": "git commit -m 'x' --no-verify"},
                }
            }
        )["decision"]
        == "ask"
    )
    assert (
        evaluate_pre_tool_use(
            {
                "toolCall": {
                    "name": "run_command",
                    "args": {"CommandLine": "git push --force origin main"},
                }
            }
        )["decision"]
        == "ask"
    )
    assert (
        evaluate_pre_tool_use(
            {
                "toolCall": {
                    "name": "run_command",
                    "args": {"CommandLine": "git push --force-with-lease origin feat"},
                }
            }
        )["decision"]
        == "allow"
    )


def test_cross_platform_hook_wrapper_script() -> None:
    payload = json.dumps(
        {
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "pip install evil"},
            }
        }
    )
    result = subprocess.run(
        [sys.executable, "scripts/pre_tool_hook.py"],
        cwd=REPO_ROOT,
        input=payload,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["decision"] == "deny"


def test_wheel_bundle_layout_sync(tmp_path: Path) -> None:
    """Simulate a wheel install where rules/skills/agents live under _bundle/."""
    bundle = tmp_path / "_bundle"
    for folder in ("rules", "skills", "agents"):
        shutil.copytree(REPO_ROOT / folder, bundle / folder)
    target = tmp_path / "config"
    installed = sync_customizations(target, source_root=bundle)
    assert len(installed) == 5
    assert all(check_status(target, source_root=bundle).values())

