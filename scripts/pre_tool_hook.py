#!/usr/bin/env python3
"""Cross-platform PreToolUse hook entrypoint for hooks.json.

Avoids POSIX-only ``PYTHONPATH=src`` inline syntax so hooks execute cleanly
on macOS, Linux (``sh -c``), and Windows (``cmd /c``).
"""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if SRC_DIR.is_dir():
    sys.path.insert(0, str(SRC_DIR))

from agy_clean_craft.hooks import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
