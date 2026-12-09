#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Minimal server-style runner for the EC_12P5KM 5km grid sample."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from src.fast_refine_interp_plugin import FastRefineInterpPlugin


CONFIG = {
    "debug": 1,
    "update": 1,
    "operation": "i",
    "begin_date": "2026032213",
    "resolution": "5km",
    "para_file": "Fast_refine_interp_5km.ini",
    "model_region": "EC_12P5KM",
    "s3_method": "g_interp",
    "work_dir": str(PROJECT_ROOT / "resource"),
    "root_path": str(PROJECT_ROOT),
    "site_name": "Station1",
}


def main() -> None:
    plugin = FastRefineInterpPlugin(**CONFIG)
    plugin.process()
    print("\nAll done.")


if __name__ == "__main__":
    main()
