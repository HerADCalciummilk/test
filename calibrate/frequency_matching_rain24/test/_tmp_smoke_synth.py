# -*- coding: utf-8 -*-
"""临时冒烟：自建小场，验证 rain24 插件与 CLI 可调用（非全业务回归）。

运行（测试仓库 venv）::

    D:\\workspace\\test\\.venv\\Scripts\\python.exe \\
      calibrate/frequency_matching_rain24/test/_tmp_smoke_synth.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
CAT = ROOT.parent
for p in (str(CAT), str(REPO / "ancillary"), str(REPO / "standardize"), str(REPO / "diagnose_nowcast")):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np
import pandas as pd
import meteva.base as meb

from calibrate.frequency_matching_rain24.src.cal_optical_flow import Lagrangian, OpticalFlow
from calibrate.frequency_matching_rain24.src.frequency_matching_rain24_plugin import FrequencyMatch
from calibrate.frequency_matching_rain24.src.interpolation import bilinear_interp, mesh_val
from calibrate.frequency_matching_rain24.src.utils.data_proc import creat_M3_grd
from standardize.interpolation_station_grid.src.interp_sg_plugin import InterpSg  # noqa: E402


def _grid(values, slon=100.0, slat=30.0, res=1.0):
    arr = np.asarray(values, dtype=float)
    nlat, nlon = arr.shape
    grid = meb.grid(
        [slon, slon + res * (nlon - 1), res],
        [slat, slat + res * (nlat - 1), res],
    )
    return meb.grid_data(grid, arr.reshape(1, 1, 1, 1, nlat, nlon))


def check_frequency_match():
    fact = [
        _grid([[0.0, 1.0], [2.0, 5.0]]),
        _grid([[0.5, 1.5], [2.5, 6.0]]),
    ]
    model = [
        _grid([[0.2, 1.2], [2.2, 4.5]]),
        _grid([[0.4, 1.4], [2.4, 5.5]]),
    ]
    levels = [0.1, 1.0, 5.0, 10.0]
    fm = FrequencyMatch(model, fact, levels)
    tp = fm.get_used_model_level_and_extend("grd")
    out = FrequencyMatch.correct_model_grid(model[0], tp)
    assert out is not None and np.isfinite(np.asarray(out.data)).all()
    print("[PASS] FrequencyMatch.get_used_model_level + correct_model_grid")


def check_optical_flow_lagrangian():
    res = 0.25
    lon = np.arange(100.0, 108.0 + 1e-6, res)
    lat = np.arange(30.0, 38.0 + 1e-6, res)
    xx, yy = np.meshgrid(lon, lat)
    values = 40.0 * np.exp(-((xx - 103.5) ** 2 + (yy - 33.5) ** 2) / 4.0)
    after_arr = 40.0 * np.exp(-((xx - 104.5) ** 2 + (yy - 34.0) ** 2) / 4.0)
    before = _grid(values, slon=100.0, slat=30.0, res=res)
    after = _grid(after_arr, slon=100.0, slat=30.0, res=res)
    flow = [before * 0, before * 0]
    OpticalFlow.get_optical_flow(
        [before], [after], [[5.0, 5.0]], flow, rain_limit=25, num_limit=50
    )
    rain = np.asarray(
        Lagrangian.simple_semi_lagrangian_in_angle(
            flow[0], flow[1], before, 1.0
        ).values
    ).squeeze()
    assert rain.shape == values.shape
    assert np.isfinite(rain).all()
    print("[PASS] OpticalFlow.get_optical_flow + Lagrangian.simple_semi_lagrangian_in_angle")


def check_interp_plugins():
    values = np.arange(16, dtype=float).reshape(4, 4)
    grd = _grid(values)
    out = np.asarray(mesh_val(grd, [100, 103, 30, 33, 1.0]).values).squeeze()
    assert out.shape == values.shape
    sta = pd.DataFrame(
        {"id": [1, 2], "lon": [100.5, 101.5], "lat": [30.5, 31.5], "data0": [0.0, 0.0]}
    )
    bi = bilinear_interp(grd, sta, dbUndef=0.0)["data0"].to_numpy()
    assert bi.shape == (2,)
    sta_c = creat_M3_grd([101.0], [31.0], [8.0])
    cg = InterpSg(
        method="cressman",
        r_list=[1.5, 1.0],
        reprocess=True,
        degree_blend=1.0,
        rain_limit=0.01,
    ).process(sta_c, background=grd)
    assert cg is not None
    print("[PASS] mesh_val / bilinear_interp / InterpSg(cressman)")


def check_cli_callable():
    import calibrate.frequency_matching_rain24.cli.frequency_matching_rain24_cli as cli

    assert callable(cli.process)
    # 绕过 @merge_params 读 ini，直接测裸 process 参数校验
    fn = cli.process
    while hasattr(fn, "__wrapped__"):
        fn = fn.__wrapped__
    try:
        fn(plugin=None, rpt_times=["2025072700"], match_mode="aligned")
        raise AssertionError("process 缺 plugin 时应抛错")
    except ValueError as exc:
        assert "plugin" in str(exc).lower() or "缺少" in str(exc)
    print("[PASS] CLI process 可导入，缺参时正确报错")


def main():
    check_frequency_match()
    check_optical_flow_lagrangian()
    check_interp_plugins()
    check_cli_callable()
    print("ALL PASS: frequency_matching_rain24 smoke")


if __name__ == "__main__":
    main()
