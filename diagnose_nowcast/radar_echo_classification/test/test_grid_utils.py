#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Copyright (c) 2019 NMC Developers.
# Distributed under the terms of the GPL V3 License.
"""网格坐标换算（get_xy_in_meters / _get_dx_dy）测试。"""

from __future__ import annotations

import warnings

import numpy as np
import pytest
import xarray as xr

from diagnose_nowcast.radar_echo_classification.src.echo_class import steiner_conv_strat
from diagnose_nowcast.radar_echo_classification.src.utils._grid_utils import (
    EARTH_METRES_PER_DEGREE,
    _get_dx_dy,
    get_xy_in_meters,
)


def _make_grid(lat, lon, lat_units=None, lon_units=None):
    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)
    data = np.full((1, 1, 1, 1, lat.size, lon.size), 20.0, dtype=np.float32)
    grid = xr.DataArray(
        data,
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


def test_real_lonlat_uses_local_approximation():
    grid = _make_grid(np.arange(30.0, 30.5, 0.1), np.arange(100.0, 100.5, 0.1))
    x, y = get_xy_in_meters(grid)
    cos_mean = np.cos(np.deg2rad(np.mean(grid.lat.values)))
    assert np.isclose(x[1] - x[0], 0.1 * EARTH_METRES_PER_DEGREE * cos_mean)
    assert np.isclose(y[1] - y[0], 0.1 * EARTH_METRES_PER_DEGREE)


def test_degree_units_are_treated_as_lonlat():
    grid = _make_grid(
        np.arange(30.0, 30.5, 0.1),
        np.arange(100.0, 100.5, 0.1),
        lat_units="degrees_north",
        lon_units="degrees_east",
    )
    x, y = get_xy_in_meters(grid)
    assert np.isclose(y[1] - y[0], 0.1 * EARTH_METRES_PER_DEGREE)
    assert x.size == 5


def test_projected_axes_with_length_units_are_converted():
    grid = _make_grid(np.arange(0.0, 10.0), np.arange(0.0, 10.0), "km", "km")
    x, y = get_xy_in_meters(grid)
    assert np.allclose(np.diff(x), 1000.0)
    assert np.allclose(np.diff(y), 1000.0)


def test_mixed_units_raise():
    grid = _make_grid(np.arange(0.0, 10.0), np.arange(0.0, 10.0), "degrees_north", "km")
    with pytest.raises(ValueError, match="单位不一致"):
        get_xy_in_meters(grid)


def test_out_of_range_coordinates_without_units_raise():
    # 方位角 0~359 放在 lat 轴上：不是经纬度。
    grid = _make_grid(np.arange(0.0, 360.0), np.arange(1.0, 20.0))
    with pytest.raises(ValueError, match="超出经纬度范围"):
        get_xy_in_meters(grid)


def test_large_latitude_span_warns():
    grid = _make_grid(np.arange(20.0, 50.0, 1.0), np.arange(100.0, 110.0, 1.0))
    with pytest.warns(UserWarning, match="纬度跨度较大"):
        get_xy_in_meters(grid)


def test_small_latitude_span_does_not_warn():
    grid = _make_grid(np.arange(30.0, 32.0, 0.1), np.arange(100.0, 102.0, 0.1))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        get_xy_in_meters(grid)


def test_dx_dy_consistency_modes():
    grid = _make_grid(np.arange(0.0, 10.0), np.arange(0.0, 10.0), "km", "km")
    # 一致：不报错。
    assert _get_dx_dy(grid, dx=1000.0, dy=1000.0, consistency="raise") == (1000.0, 1000.0)
    # 不一致：raise / warn / ignore。
    with pytest.raises(ValueError, match="显式 dx=500"):
        _get_dx_dy(grid, dx=500.0, dy=1000.0, consistency="raise")
    with pytest.warns(UserWarning, match="显式 dx=500"):
        _get_dx_dy(grid, dx=500.0, dy=1000.0, consistency="warn")
    assert _get_dx_dy(grid, dx=500.0, dy=1000.0, consistency="ignore") == (500.0, 1000.0)


def test_steiner_rejects_inconsistent_explicit_dx():
    grid = _make_grid(np.arange(0.0, 20.0), np.arange(0.0, 20.0), "km", "km")
    with pytest.raises(ValueError, match="显式 dx"):
        steiner_conv_strat(grid, dx=500.0, dy=1000.0, work_level=0.0)
