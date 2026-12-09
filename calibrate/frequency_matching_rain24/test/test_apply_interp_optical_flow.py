# -*- coding: utf-8 -*-
"""现用插值与光流的冒烟检查：不启动整段订正。

    python test/test_apply_interp_optical_flow.py
"""
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_REPO = _ROOT.parent.parent
if str(_REPO / "ancillary") not in sys.path:
    sys.path.append(str(_REPO / "ancillary"))
for _p in (str(_ROOT), str(_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import numpy as np
import pandas as pd
import meteva.base as meb

from calibrate.frequency_matching_rain24.src.cal_optical_flow import Lagrangian, OpticalFlow
from calibrate.frequency_matching_rain24.src.interpolation import bilinear_interp, mesh_val
from calibrate.frequency_matching_rain24.src.utils.data_proc import creat_M3_grd
from standardize.interpolation_station_grid.src.interp_sg_plugin import InterpSg


def _grid(values, slon, slat, res):
    arr = np.asarray(values, dtype=float)
    nlat, nlon = arr.shape
    grid = meb.grid([slon, slon + res * (nlon - 1), res], [slat, slat + res * (nlat - 1), res])
    return meb.grid_data(grid, arr.reshape(1, 1, 1, 1, nlat, nlon))


def _show(title, arr):
    print()
    print(title)
    text = np.array2string(np.asarray(arr, dtype=float).squeeze(), precision=1, suppress_small=True)
    print(text)


def test_mesh_val():
    values = np.array(
        [
            [0, 2, 4, 6],
            [1, 3, 5, 7],
            [2, 4, 6, 8],
            [3, 5, 7, 9],
        ],
        dtype=float,
    )
    grd = _grid(values, slon=100, slat=30, res=1.0)
    out = np.asarray(mesh_val(grd, [100, 103, 30, 33, 1.0]).values).squeeze()
    print("\n【线性插值，格点到格点】")
    _show("输入", values)
    _show("输出", out)
    assert out.shape == values.shape
    assert np.isfinite(out).all()


def test_bilinear_interp():
    values = np.array([[10, 20], [30, 40]], dtype=float)
    grd = _grid(values, slon=100, slat=30, res=1.0)
    sta = pd.DataFrame({"id": [1, 2], "lon": [100.5, 120.0], "lat": [30.5, 50.0], "data0": [0.0, 0.0]})
    out = bilinear_interp(grd, sta, dbUndef=0.0)["data0"].to_numpy()
    print("\n【线性插值，格点到站点】网格内 25，网格外 0")
    _show("输入", values)
    _show("输出", out)
    assert np.allclose(out, [25.0, 0.0])


def test_cressman():
    values = np.ones((5, 5))
    grd = _grid(values, slon=100, slat=30, res=1.0)
    sta = creat_M3_grd([102.0], [32.0], [10.0])
    out = np.asarray(
        mesh_val(
            InterpSg(
                method="cressman",
                r_list=[1.0, 0.8, 0.6, 0.4],
                reprocess=True,
                rain_limit=0.01,
                degree_blend=1.0,
            ).process(sta, background=grd),
            [100.0, 104.0, 30.0, 34.0, 1.0],
        ).values
    ).squeeze()
    print("\n【Cressman，站点到格点】")
    _show("输入", values)
    _show("输出", out)
    assert out.shape == values.shape
    assert np.isfinite(out).all()


def test_optical_flow():
    res = 0.25
    lon = np.arange(100, 108 + 1e-6, res)
    lat = np.arange(30, 38 + 1e-6, res)
    xx, yy = np.meshgrid(lon, lat)
    values = 40.0 * np.exp(-((xx - 103.5) ** 2 + (yy - 33.5) ** 2) / 4.0)
    after_arr = 40.0 * np.exp(-((xx - 104.5) ** 2 + (yy - 34.0) ** 2) / 4.0)
    before = _grid(values, slon=100, slat=30, res=res)
    after = _grid(after_arr, slon=100, slat=30, res=res)
    flow = [before * 0, before * 0]
    OpticalFlow.get_optical_flow([before], [after], [[5.0, 5.0]], flow, rain_limit=25, num_limit=50)
    rain = np.asarray(
        Lagrangian.simple_semi_lagrangian_in_angle(flow[0], flow[1], before, 1.0).values
    ).squeeze()
    center = (slice(12, 17), slice(12, 17))
    print("\n【光流】降水中心 5 格")
    _show("输入", values[center])
    _show("外推", rain[center])
    assert rain.shape == values.shape
    assert np.isfinite(rain).all()
