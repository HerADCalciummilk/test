# -*- coding: utf-8 -*-
"""临时冒烟：自建小场，验证 mait24 插件与 CLI 可调用（非全业务回归）。

运行（测试仓库 venv）::

    D:\\workspace\\test\\.venv\\Scripts\\python.exe \\
      multi_blend/multi_rain_mait24_blending/test/_tmp_smoke_synth.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
CAT = ROOT.parent
for p in (str(CAT), str(REPO / "ancillary"), str(REPO / "standardize")):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np

from multi_blend.multi_rain_mait24_blending.src.mait_24_plugin import (
    DataFlgProcess,
    StationDataInterp2GridDataProcess,
)
from multi_blend.multi_rain_mait24_blending.src.utils.util_new import StationDataArray


def _fake_grid(n=8, res=1.0, slon=100.0, slat=30.0, fill=1.0):
    lon = slon + np.arange(n) * res
    lat = slat + np.arange(n) * res
    # GridData.data 约定 (经度, 纬度)
    data = np.full((n, n), fill, dtype=float)

    class _G:
        def __init__(self):
            self._data = data.copy()
            self.lon = lon
            self.lat = lat
            self.lon_interval = res
            self.lat_interval = res
            self.xn = n
            self.yn = n

        @property
        def data(self):
            return self._data

    return _G()


def check_cressman_plugin():
    grd = _fake_grid(n=10, fill=0.5)
    sta = StationDataArray(
        id_list=np.array([1, 2, 3]),
        lon_list=np.array([102.0, 103.0, 104.0]),
        lat_list=np.array([32.0, 33.0, 34.0]),
        data_list=np.array([5.0, 8.0, 3.0]),
    )
    out = StationDataInterp2GridDataProcess._cressman_interp_sg(
        sta,
        grd,
        distance_limits=[3.0, 2.0],
        num_limit=1.0,
        rain_limit=0.01,
    )
    assert out is not None
    arr = np.asarray(out.data if hasattr(out, "data") else out._data, dtype=float)
    assert arr.shape == (10, 10)
    assert np.isfinite(arr).all()
    print("[PASS] StationDataInterp2GridDataProcess._cressman_interp_sg")


def check_data_flg_plugin():
    # 最小构造：确认类可实例化（完整 process 依赖业务上下文，这里只测导入与构造）
    assert callable(DataFlgProcess)
    print("[PASS] DataFlgProcess 类可导入")


def check_cli_callable():
    import multi_blend.multi_rain_mait24_blending.cli.multi_rain_mait24_blending_cli as cli

    assert callable(cli.process)
    fn = cli.process
    while hasattr(fn, "__wrapped__"):
        fn = fn.__wrapped__
    try:
        fn(time_inputs=None, pro_count=1)
        raise AssertionError("process 缺 time_inputs 时应抛错")
    except ValueError as exc:
        assert "time_inputs" in str(exc) or "缺少" in str(exc)
    print("[PASS] CLI process 可导入，缺参时正确报错")


def check_cli_plugins_exported():
    import multi_blend.multi_rain_mait24_blending.cli.multi_rain_mait24_blending_cli as cli

    assert hasattr(cli, "AnalysisTsWeightProcess")
    assert hasattr(cli, "StationDataInterp2GridDataProcess")
    print("[PASS] CLI 模块导出 AnalysisTsWeightProcess / StationDataInterp2GridDataProcess")


def main():
    check_cressman_plugin()
    check_data_flg_plugin()
    check_cli_callable()
    check_cli_plugins_exported()
    print("ALL PASS: multi_rain_mait24_blending smoke")


if __name__ == "__main__":
    main()
