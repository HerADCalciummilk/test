# -*- coding: utf-8 -*-
"""无质控网格化插件 ``RadarGridPlugin`` 测试。"""
from __future__ import annotations

import numpy as np

from radar_qpe_retrieval.src.radar_grid import RadarGridPlugin, RadarGridResult
from radar_qpe_retrieval.test._data import RADAR_FILE as DATA, needs_radar


needs_data = needs_radar


@needs_data
def test_grid_plugin_levels_and_volumes():
    result = RadarGridPlugin(
        fields=("ref", "KDP", "NOPE"), resolution=(120, 120), drange=80, sweep=0
    ).process(DATA)
    assert isinstance(result, RadarGridResult)
    # 不存在的产品被跳过；产品名大小写不敏感
    assert set(result.levels) == {"REF", "KDP"} == set(result.volumes)
    for name, level in result.levels.items():
        assert level.ndim == 6 and int(level.sizes["level"]) == 1
        assert int(result.volumes[name].sizes["level"]) >= 1
    assert np.isfinite(np.asarray(result.levels["REF"].values, dtype=np.float64)).any()


@needs_data
def test_grid_plugin_does_not_quality_control():
    """无质控：REF 不会因 ρhv / 阈值被剔除，有效格点数应不少于质控路径。"""
    from radar_qpe_retrieval.src.radar_qc import PolarRadarQCPlugin

    kw = dict(resolution=(150, 150), drange=80, sweep=0)
    raw = RadarGridPlugin(fields=("REF",), **kw).process(DATA).levels["REF"]
    qc = PolarRadarQCPlugin(grid_fields=("reflectivity",), **kw).process(DATA).refl
    n_raw = int(np.isfinite(np.asarray(raw.values, dtype=np.float64)).sum())
    n_qc = int(np.isfinite(np.asarray(qc.values, dtype=np.float64)).sum())
    assert n_raw > n_qc > 0
