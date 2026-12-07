# -*- coding: utf-8 -*-
"""插值方法对输入点数的最低要求：不足时抛出带明确提示的 ValueError，不吞成一句 scipy 报错。"""
from __future__ import annotations

import meteva_base as meb
import numpy as np
import pytest

from time_split_linear.src.time_split_linear_plugin import TimeSplitLinearPlugin


def _lead_field(dtimes):
    """dtime 轴合成场：值等于时效，空间 3x3。"""
    grid = meb.grid([100, 101, 0.5], [30, 31, 0.5], gtime=["2026072700", "2026072700", "3h"],
                    dtime_list=list(dtimes))
    da = meb.grid_data(grid, data=None)
    for i, dt in enumerate(dtimes):
        da.values[..., i, :, :] = float(dt)
    return da


def _issue_field(n):
    """time 轴合成场：n 个逐小时起报时间，值等于序号。"""
    end = f"20260727{n - 1:02d}"
    grid = meb.grid([100, 101, 0.5], [30, 31, 0.5], gtime=["2026072700", end, "1h"], dtime_list=[0])
    da = meb.grid_data(grid, data=None)
    for i in range(n):
        da.values[..., i, :, :, :] = float(i)
    return da


def test_cubic_dtime_too_few_points_raises() -> None:
    # 0/3/6 共 3 个点（已含时效 0），cubic 至少 4 个
    plugin = TimeSplitLinearPlugin(output_fh_list=[0, 6, 1], interp_method="cubic")
    # 抛 ValueError：nimm_cli 会把它当参数错误（stderr + 退出码 1）
    with pytest.raises(ValueError, match="cubic 至少需要 4 个输入时效点，当前 3 个"):
        plugin.process(_lead_field([0, 3, 6]))


def test_invalid_index_returns_none() -> None:
    plugin = TimeSplitLinearPlugin(output_fh_list=[0, 6, 1], index="bad")
    assert plugin.process(_lead_field([0, 3, 6])) == (None, None)


def test_cubic_dtime_enough_points_works() -> None:
    fine, _ = TimeSplitLinearPlugin(output_fh_list=[0, 9, 1], interp_method="cubic").process(
        _lead_field([0, 3, 6, 9]))
    assert fine is not None
    assert fine.dtime.values.tolist() == list(range(10))


def test_missing_lead0_is_counted_after_padding() -> None:
    # 输入 3/6/9 缺时效 0，补入后共 4 个点，cubic 可用
    fine, coarse = TimeSplitLinearPlugin(output_fh_list=[0, 9, 1], interp_method="cubic").process(
        _lead_field([3, 6, 9]))
    assert fine is not None and coarse.dtime.size == 4


def test_cubic_time_axis_too_few_points_raises() -> None:
    plugin = TimeSplitLinearPlugin(output_fh_list=[0, 2, 1], interp_method="cubic", index="time")
    with pytest.raises(ValueError, match="至少需要 4 个输入起报时间点"):
        plugin.process(_issue_field(3))


def test_slinear_still_works_with_three_points() -> None:
    fine, _ = TimeSplitLinearPlugin(output_fh_list=[0, 6, 1]).process(_lead_field([0, 3, 6]))
    assert fine is not None
    assert np.allclose(np.asarray(fine.values).reshape(7, -1)[:, 0], np.arange(7))


def test_other_interp_errors_still_return_none() -> None:
    # 不在点数表内的非法方法名：由 DataArray.interp 报错，保持原有约定：打印后返回 (None, None)
    plugin = TimeSplitLinearPlugin(output_fh_list=[0, 6, 1], interp_method="not_a_method")
    assert plugin.process(_lead_field([0, 3, 6])) == (None, None)
