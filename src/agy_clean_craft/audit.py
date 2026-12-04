"""Re-exports the standalone auditor bundled in skills/clean-ship/scripts/audit.py.

Keeping a single implementation inside ``skills/clean-ship/scripts/audit.py``
ensures the skill script works with zero dependencies even when copied outside
this repository (e.g. via ``agy-sync install`` or ``npx skills add``).
"""

from __future__ import annotations

import importlib.util
import sys
from types import ModuleType

from agy_clean_craft import get_bundle_root


def _load_standalone_audit() -> ModuleType:
    module_name = "agy_clean_craft._standalone_audit"
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    script_path = get_bundle_root() / "skills" / "clean-ship" / "scripts" / "audit.py"
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load standalone auditor at {script_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


_mod = _load_standalone_audit()

AuditConfig = _mod.AuditConfig
BARE_PIP_INSTALL_RE = _mod.BARE_PIP_INSTALL_RE
DEFAULT_SKIP_DIRS = _mod.DEFAULT_SKIP_DIRS
Finding = _mod.Finding
THROWAWAY_PATTERNS = _mod.THROWAWAY_PATTERNS
audit_repository = _mod.audit_repository
audit_repository_detailed = _mod.audit_repository_detailed
check_python_ast_slop = _mod.check_python_ast_slop
check_readme_pillars = _mod.check_readme_pillars
check_throwaway_files = _mod.check_throwaway_files
detect_stacks = _mod.detect_stacks
format_report = _mod.format_report
load_config = _mod.load_config

__all__ = [
    "AuditConfig",
    "BARE_PIP_INSTALL_RE",
    "DEFAULT_SKIP_DIRS",
    "Finding",
    "THROWAWAY_PATTERNS",
    "audit_repository",
    "audit_repository_detailed",
    "check_python_ast_slop",
    "check_readme_pillars",
    "check_throwaway_files",
    "detect_stacks",
    "format_report",
    "load_config",
]
