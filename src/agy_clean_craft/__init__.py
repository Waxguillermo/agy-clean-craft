"""Antigravity global rules, hooks, agents, and skills sync package."""

from __future__ import annotations

from pathlib import Path


def get_bundle_root() -> Path:
    """Return the root directory containing bundled rules, skills, and agents.

    In built wheels (e.g. via ``uvx --from git+...``), hatchling places assets
    under ``agy_clean_craft/_bundle/``. In local checkouts, assets live at the
    repository root.
    """
    pkg_bundle = Path(__file__).resolve().parent / "_bundle"
    if (pkg_bundle / "skills").is_dir():
        return pkg_bundle
    return Path(__file__).resolve().parents[2]
