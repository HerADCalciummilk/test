# -*- coding: utf-8 -*-
"""共享 fixture：QPE CLI 所需的 Z9010 体扫网格输入（存放在 ``test_data/qpe/cli_input``）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_TEMP = Path(__file__).resolve().parents[2]
if str(_TEMP) not in sys.path:
    sys.path.insert(0, str(_TEMP))

from radar_qpe_retrieval.test._data import CLI_INPUT_DIR, RADAR_FILE  # noqa: E402

Z9010_REFL_VOLUME = CLI_INPUT_DIR / "Z9010_20250724192400_refl_volume.nc"
Z9010_KDP_VOLUME = CLI_INPUT_DIR / "Z9010_20250724192400_kdp_volume.nc"


@pytest.fixture(scope="session")
def z9010_inputs():
    """Z9010 全体扫六维 refl / kdp 网格，返回 ``{"refl_volume": Path, "kdp_volume": Path}``。

    文件存放在 ``test_data/qpe/cli_input``；已存在则直接使用，缺失时用当前质控
    （``PolarRadarQCPlugin``）从 ``test_data/qpe`` 下的基数据生成并写入该目录。
    要重新生成（例如质控算法变更后），删掉这两个文件再跑测试即可。
    """
    paths = {"refl_volume": Z9010_REFL_VOLUME, "kdp_volume": Z9010_KDP_VOLUME}
    if all(p.is_file() for p in paths.values()):
        return paths
    if not RADAR_FILE.is_file():
        pytest.skip(f"radar volume missing: {RADAR_FILE}")

    from radar_qpe_retrieval.src.radar_qc import PolarRadarQCPlugin
    from radar_qpe_retrieval.utils.grid_io import save_meteva_grid_to_netcdf

    result = PolarRadarQCPlugin(drange=300, resolution=(1000, 1000), sweep=0).process(
        RADAR_FILE
    )
    CLI_INPUT_DIR.mkdir(parents=True, exist_ok=True)
    for key, field in (
        ("refl_volume", "reflectivity"),
        ("kdp_volume", "specific_differential_phase"),
    ):
        save_meteva_grid_to_netcdf(result.volumes[field], str(paths[key]))
    return paths
