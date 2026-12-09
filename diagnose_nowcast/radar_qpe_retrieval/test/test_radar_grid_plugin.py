# -*- coding: utf-8 -*-
"""无质控网格化插件 ``RadarGridPlugin`` 测试。"""
from __future__ import annotations

import numpy as np

from diagnose_nowcast.radar_qpe_retrieval.src.radar_grid import RadarGridPlugin, RadarGridResult
from diagnose_nowcast.radar_qpe_retrieval.test._data import RADAR_FILE as DATA, needs_radar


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
    # 变量名为产品名，全称写在 standard_name，单位写全
    ref, kdp = result.volumes["REF"], result.volumes["KDP"]
    assert (ref.name, ref.attrs["standard_name"], ref.attrs["units"]) == ("REF", "reflectivity", "dBZ")
    assert (kdp.name, kdp.attrs["standard_name"], kdp.attrs["units"]) == (
        "KDP", "specific_differential_phase", "deg/km"
    )
    assert result.levels["REF"].name == "REF"


@needs_data
def test_grid_plugin_does_not_quality_control():
    """无质控：REF 不会因 ρhv / 阈值被剔除，有效格点数应不少于质控路径。"""
    from diagnose_nowcast.radar_qpe_retrieval.src.radar_qc import PolarRadarQCPlugin

    kw = dict(resolution=(150, 150), drange=80, sweep=0)
    raw = RadarGridPlugin(fields=("REF",), **kw).process(DATA).levels["REF"]
    qc = PolarRadarQCPlugin(grid_fields=("REF",), **kw).process(DATA).levels["REF"]
    n_raw = int(np.isfinite(np.asarray(raw.values, dtype=np.float64)).sum())
    n_qc = int(np.isfinite(np.asarray(qc.values, dtype=np.float64)).sum())
    assert n_raw > n_qc > 0
