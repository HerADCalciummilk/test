# -*- coding: utf-8 -*-
"""测试数据路径：统一放在 ``test_data/qpe``（不入库，见 ``resource/README.md``）。"""
from __future__ import annotations

from pathlib import Path

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
TEST_DATA_DIR = PACKAGE_ROOT / "test_data" / "qpe"
CLI_INPUT_DIR = TEST_DATA_DIR / "cli_input"  # QPE CLI 示例/测试的网格输入

# Z9010 双偏振基数据（2025-07-24 19:24 体扫）。
RADAR_FILE = TEST_DATA_DIR / "Z_RADR_I_Z9010_20250724192400_O_DOR_SAD_CAP_FMT.bin.bz2"
# 1 km 中国 DEM（meteva 高度网格，米），波束遮挡测试用。
DEM_FILE = TEST_DATA_DIR / "HGT_M_1KM_CHINA.nc"

needs_radar = pytest.mark.skipif(
    not RADAR_FILE.is_file(), reason=f"radar volume missing: {RADAR_FILE}"
)
needs_radar_and_dem = pytest.mark.skipif(
    not (RADAR_FILE.is_file() and DEM_FILE.is_file()),
    reason=f"radar volume or DEM missing under {TEST_DATA_DIR}",
)
