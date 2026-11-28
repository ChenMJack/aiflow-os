#!/usr/bin/env python3
"""Thin CLI wrapper for aiflow portable runtime bundling（P4-4）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aiflow.tools.portable_runtime import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())