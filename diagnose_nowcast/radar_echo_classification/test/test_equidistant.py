#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Copyright (c) 2019 NMC Developers.
# Distributed under the terms of the GPL V3 License.
"""大范围经纬网格等距重采样（EquidistantMapper / maybe_equidistant）测试。"""

from __future__ import annotations

import numpy as np
import pytest
import xarray as xr

from diagnose_nowcast.radar_echo_classification.src.echo_class import (
    ConvStratRautPlugin,
    FeatureDetectionPlugin,
    SteinerConvStratPlugin,
)
from diagnose_nowcast.radar_echo_classification.src.utils._equidistant import (
    EquidistantMapper,
    maybe_equidistant,
)


def _make_grid(lat, lon, field_fn=None, lat_units=None, lon_units=None):
    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)
    lon_m, lat_m = np.meshgrid(lon, lat)
    if field_fn is None:
        data2d = np.full(lon_m.shape, 25.0, dtype=np.float32)
    else:
        data2d = field_fn(lon_m, lat_m).astype(np.float32)
    grid = xr.DataArray(
        data2d[None, None, None, None],
        dims=("member", "level", "time", "dtime", "lat", "lon"),
        coords={
            "member": ["m0"],
            "level": [0.0],
            "time": [np.datetime64("2024-01-01T00:00:00")],
            "dtime": [0],
            "lat": lat,
            "lon": lon,
        },
        name="reflectivity",
    )
    if lat_units:
        grid["lat"].attrs["units"] = lat_units
    if lon_units:
        grid["lon"].attrs["units"] = lon_units
    return grid


def _smooth_field(lon, lat):
    # 两个平滑回波中心，随经纬度变化缓慢。
    f = 25.0 + 30.0 * np.exp(-(((lon - 108.0) / 0.8) ** 2 + ((lat - 28.0) / 0.8) ** 2))
    f += 25.0 * np.exp(-(((lon - 111.0) / 0.8) ** 2 + ((lat - 36.0) / 0.8) ** 2))
    return f


def _wide_grid(step=0.1):
    # 纬度 24~42：cos(lat) 偏差远大于 5% 阈值。
    return _make_grid(np.arange(24.0, 42.0001, step), np.arange(105.0, 113.0001, step), _smooth_field)


def test_small_range_does_not_resample():
    grid = _make_grid(np.arange(30.0, 32.0, 0.1), np.arange(100.0, 102.0, 0.1))
    assert maybe_equidistant(grid) is None


def test_projected_axes_do_not_resample():
    grid = _make_grid(np.arange(0.0, 400.0), np.arange(0.0, 400.0), None, "km", "km")
    assert maybe_equidistant(grid) is None


def test_wide_range_resamples():
    assert isinstance(maybe_equidistant(_wide_grid()), EquidistantMapper)


def test_resample_plane_grid_is_equidistant_metres():
    grid = _wide_grid()
    mapper = maybe_equidistant(grid)
    plane = mapper.resample(grid)
    assert plane.lat.attrs["units"] == "m"
    assert plane.lon.attrs["units"] == "m"
    assert np.allclose(np.diff(plane.lon.values), mapper.dx)
    assert np.allclose(np.diff(plane.lat.values), mapper.dy)
    # 平面分辨率取网格中心一个经纬度步长对应的距离：0.1 度约 11.1 km（纬向再乘 cos）。
    assert mapper.dy == pytest.approx(11119.5, rel=0.01)
    assert 8500.0 < mapper.dx < 10500.0


def test_resample_constant_field_stays_constant():
    grid = _make_grid(np.arange(24.0, 42.0001, 0.1), np.arange(105.0, 113.0001, 0.1))
    mapper = maybe_equidistant(grid)
    plane = mapper.resample(grid)
    finite = np.isfinite(plane.values)
    assert finite.any()
    assert np.allclose(plane.values[finite], 25.0, atol=1e-3)


def test_resample_then_restore_recovers_field():
    grid = _wide_grid()
    mapper = maybe_equidistant(grid)
    plane = mapper.resample(grid)
    restored = mapper.restore(plane, grid)
    orig = grid.values.squeeze()
    back = restored.values.squeeze()
    ok = np.isfinite(back)
    assert ok.mean() > 0.99
    # 往返插值只会引入小的数值误差（场平滑，像元分辨率相近）。
    assert np.nanmax(np.abs(back[ok] - orig[ok])) < 3.0
    assert np.nanmean(np.abs(back[ok] - orig[ok])) < 0.5


def test_missing_values_are_not_smeared():
    grid = _wide_grid()
    grid.values[0, 0, 0, 0, 40:60, 30:50] = np.nan
    mapper = maybe_equidistant(grid)
    plane = mapper.resample(grid)
    restored = mapper.restore(plane, grid).values.squeeze()
    # 缺测区域中心仍为缺测，区域外不应被缺测污染。
    assert np.isnan(restored[50, 40])
    assert np.isfinite(restored[10, 10])


@pytest.mark.parametrize("plugin_cls, kwargs", [
    (SteinerConvStratPlugin, {"work_level": 0.0}),
    (FeatureDetectionPlugin, {"level_m": 0.0, "estimate_flag": False}),
    (ConvStratRautPlugin, {"cappi_level": 0}),
])
def test_plugins_return_original_grid_for_wide_range(plugin_cls, kwargs):
    # 步长 0.04 度（约 4.4 km）：feature_detection 要求背景半径不小于 2 倍像元尺寸。
    grid = _wide_grid(0.04)
    result = plugin_cls(**kwargs)(grid)
    if isinstance(result, dict):
        result = result["feature_detection"]
    assert result.shape[-2:] == grid.shape[-2:]
    assert np.allclose(result.lat.values, grid.lat.values)
    assert np.allclose(result.lon.values, grid.lon.values)
    assert np.isfinite(result.values).any()



def test_force_resamples_small_range_isotropic():
    grid = _make_grid(np.arange(30.0, 32.0, 0.02), np.arange(100.0, 102.0, 0.02), _smooth_field)
    mapper = maybe_equidistant(grid, force=True, isotropic=True)
    assert isinstance(mapper, EquidistantMapper)
    assert mapper.dx == pytest.approx(mapper.dy)


def test_force_does_not_touch_projected_axes():
    grid = _make_grid(np.arange(0.0, 400.0), np.arange(0.0, 400.0), None, "km", "km")
    assert maybe_equidistant(grid, force=True, isotropic=True) is None


def test_raut_small_range_has_no_dx_dy_warning():
    import warnings

    grid = _make_grid(np.arange(30.0, 32.0, 0.02), np.arange(100.0, 102.0, 0.02), _smooth_field)
    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("always")
        result = ConvStratRautPlugin(cappi_level=0)(grid)
    assert not [w for w in record if "dx and dy" in str(w.message)]
    assert np.allclose(result.lat.values, grid.lat.values)
    assert np.allclose(result.lon.values, grid.lon.values)


def test_raut_near_isotropic_real_grid_is_not_resampled():
    import warnings

    # 赤道附近 0.02 度网格：dx/dy 约 1.0002，不应重采样，也不应警告。
    grid = _make_grid(np.arange(0.0, 2.0, 0.02), np.arange(100.0, 102.0, 0.02), _smooth_field)
    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("always")
        result = ConvStratRautPlugin(cappi_level=0)(grid)
    assert not [w for w in record if "dx and dy" in str(w.message)]
    assert np.allclose(result.lat.values, grid.lat.values)
    assert maybe_equidistant(grid, isotropic=True, force=False) is None
