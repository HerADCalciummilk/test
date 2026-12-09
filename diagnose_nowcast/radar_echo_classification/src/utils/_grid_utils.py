#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Copyright (c) 2019 NMC Developers.
# Distributed under the terms of the GPL V3 License.
"""echo_class 通用网格辅助函数。"""

from __future__ import annotations

from typing import Any, Mapping
from warnings import warn

import cf_units
import meteva_base as meb
import numpy as np
import xarray as xr

# meb 标准默认属性键；由 set_griddata_attrs 补齐，不从雷达输入整表拷贝。
_MEB_DEFAULT_ATTR_KEYS = frozenset(
    {
        "units",
        "model_var",
        "dtime_units",
        "level_type",
        "time_type",
        "time_bounds",
    }
)

# 分类产品可继承的观测溯源属性（不含 frequency 等雷达矩量固有属性）。
_PROVENANCE_ATTR_KEYS = (
    "site_code",
    "site_name",
    "site_longitude",
    "site_latitude",
    "site_alt_m",
    "scan_time",
    "data_name",
)


def _build_griddata_like(template: xr.DataArray, data: np.ndarray) -> xr.DataArray:
    """按模板网格元信息组装同形 meteva_base 网格。"""
    return meb.grid_data(
        grid=meb.get_grid_of_data(template),
        data=np.asarray(data, dtype=np.float32),
    )


def _finalize_classification_attrs(
    result: xr.DataArray,
    template: xr.DataArray,
    *,
    name: str,
    long_name: str,
    units: str = "",
    extra_attrs: Mapping[str, Any] | None = None,
) -> xr.DataArray:
    """写入 meb 默认属性、provenance 与分类产品属性；不继承 frequency。"""
    inherited: dict[str, Any] = {}
    for key in _PROVENANCE_ATTR_KEYS:
        if key in template.attrs and key not in _MEB_DEFAULT_ATTR_KEYS:
            inherited[key] = template.attrs[key]
    result.attrs = inherited

    meb.set_griddata_attrs(
        result,
        units=units,
        model_var=None,
        dtime_units=None,
        level_type=None,
        time_type=None,
        time_bounds=None,
        is_default=True,
    )
    result.name = name
    result.attrs["long_name"] = long_name
    if extra_attrs:
        for key, value in extra_attrs.items():
            if value is None:
                continue
            # netCDF 不接受 Python bool；先转成 0/1。
            if isinstance(value, (bool, np.bool_)):
                value = int(value)
            result.attrs[key] = value
    return result

EARTH_METRES_PER_DEGREE = 111195.0


def _unit_scale_to_meters(unit_value: str | None):
    """根据单位字符串返回到米的缩放系数。"""
    if unit_value is None:
        return None

    try:
        src_unit = cf_units.Unit(str(unit_value).strip())
        dst_unit = cf_units.Unit("m")
        return float(src_unit.convert(1.0, dst_unit))
    except Exception:
        return None


# 局地近似下，纬向尺度（cos(lat)）相对中心纬度的最大偏差超过该值时给出提示。
_APPROX_COS_TOL = 0.05
# 显式 dx/dy 与坐标推算间距的最大相对偏差。
_SPACING_REL_TOL = 0.05


def _check_lonlat_range(lat: np.ndarray, lon: np.ndarray) -> None:
    """lat/lon 取值超出经纬度范围时抛出 ValueError。"""
    lat_abs_max = float(np.nanmax(np.abs(lat)))
    lon_abs_max = float(np.nanmax(np.abs(lon)))
    if lat_abs_max > 90.0 or lon_abs_max > 360.0:
        raise ValueError(
            "lat/lon 坐标超出经纬度范围 "
            f"(|lat|max={lat_abs_max:g}, |lon|max={lon_abs_max:g})，"
            "不能按经纬度处理。若坐标是投影直角坐标，请给 lon/lat 两个轴写上 "
            "units='m' 或 'km'；极坐标数据不适用于该算法。"
        )


def _cos_deviation(lat: np.ndarray) -> float:
    """局地近似中 cos(lat) 在网格边缘相对中心纬度的最大相对偏差。"""
    cos_mean = float(np.cos(np.deg2rad(float(np.nanmean(lat)))))
    if cos_mean <= 0.0:
        return float("inf")
    cos_edges = np.cos(np.deg2rad(np.array([np.nanmin(lat), np.nanmax(lat)])))
    return float(np.max(np.abs(cos_edges / cos_mean - 1.0)))


def get_xy_in_meters(grid_data: xr.DataArray):
    """
    获取米制 x/y 坐标，约定如下：

    1. lon/lat 轴的 ``units`` 都能换算为米（如 ``m``、``km``）：
       视为投影直角坐标放在 lon/lat 轴上，直接换算成米。
    2. 两个轴只有一个能换算为米：单位不一致，抛出 ``ValueError``。
    3. 其余情况（``units`` 为度，或没有写 ``units``，经纬网格通常如此）：
       视为真实经纬网格，使用局地经纬度近似
       ``x=(lon-lon0)*111195*cos(lat_mean)``、``y=(lat-lat0)*111195``。
       该近似仅适用于较小范围；若 lat 超出 ±90 或 lon 超出 ±360，
       说明坐标并非经纬度，抛出 ``ValueError`` 并提示补写 ``units``。
    """
    lon = np.asarray(grid_data.lon.values, dtype=np.float64)
    lat = np.asarray(grid_data.lat.values, dtype=np.float64)

    lon_unit = getattr(grid_data.lon, "attrs", {}).get("units")
    lat_unit = getattr(grid_data.lat, "attrs", {}).get("units")
    lon_scale = _unit_scale_to_meters(lon_unit)
    lat_scale = _unit_scale_to_meters(lat_unit)
    if lon_scale is not None and lat_scale is not None:
        return lon * lon_scale, lat * lat_scale
    if (lon_scale is None) != (lat_scale is None):
        raise ValueError(
            "lon/lat 轴单位不一致：只有一个轴的 units 可换算为米 "
            f"(lon units={lon_unit!r}, lat units={lat_unit!r})。"
            "投影直角坐标请给两个轴都写上 units='m' 或 'km'。"
        )

    _check_lonlat_range(lat, lon)

    lat_mean = float(np.nanmean(lat))
    cos_mean = float(np.cos(np.deg2rad(lat_mean)))
    cos_dev = _cos_deviation(lat)
    if cos_dev > _APPROX_COS_TOL:
        warn(
            f"经纬网格纬度跨度较大，局地近似的纬向距离在边缘相对偏差约 {cos_dev:.1%}，"
            "结果可能受影响；建议裁剪到较小区域，或显式传入 dx/dy。",
            UserWarning,
            stacklevel=2,
        )

    x = (lon - lon[0]) * EARTH_METRES_PER_DEGREE * cos_mean
    y = (lat - lat[0]) * EARTH_METRES_PER_DEGREE
    return x, y


def _check_dx_dy_consistency(dx, dy, x_m, y_m, mode: str = "warn"):
    """检查显式 dx/dy 与坐标推算的间距是否一致。

    mode: ``"raise"`` 不一致时抛 ValueError；``"warn"`` 发出警告；``"ignore"`` 不检查。
    """
    if mode == "ignore":
        return
    for name, given, coord in (("dx", dx, x_m), ("dy", dy, y_m)):
        if given is None or coord.size < 2:
            continue
        derived = float(np.mean(np.abs(np.diff(coord))))
        if derived <= 0.0:
            continue
        rel = abs(float(given) - derived) / derived
        if rel > _SPACING_REL_TOL:
            msg = (
                f"显式 {name}={float(given):g} m 与坐标推算的间距 {derived:g} m "
                f"相差 {rel:.1%}。lon/lat 轴若是投影直角坐标，请写上 units='m' 或 'km'；"
                "否则请检查传入的 dx/dy。"
            )
            if mode == "raise":
                raise ValueError(msg)
            warn(msg, UserWarning, stacklevel=3)


def _get_dx_dy(
    grid_data: xr.DataArray,
    dx=None,
    dy=None,
    x_m=None,
    y_m=None,
    consistency: str = "warn",
):
    """获取水平分辨率，单位米。

    ``x_m``/``y_m`` 已算好时可直接传入，避免重复换算。显式给定 dx/dy 时，
    按 ``consistency`` 检查其与坐标推算间距是否一致。
    """
    if x_m is None or y_m is None:
        x_m, y_m = get_xy_in_meters(grid_data)
    _check_dx_dy_consistency(dx, dy, x_m, y_m, mode=consistency)

    if dx is None:
        if x_m.size < 2:
            raise ValueError("x/lon dimension must contain at least two points when dx is None")
        _warn_if_nonuniform_spacing(x_m, axis_name="x/lon")
        dx = np.mean(np.abs(np.diff(x_m)))

    if dy is None:
        if y_m.size < 2:
            raise ValueError("y/lat dimension must contain at least two points when dy is None")
        _warn_if_nonuniform_spacing(y_m, axis_name="y/lat")
        dy = np.mean(np.abs(np.diff(y_m)))

    return float(dx), float(dy)


def _warn_if_nonuniform_spacing(coord_1d: np.ndarray, axis_name: str, rel_tol: float = 0.05):
    """
    对一维坐标做等距性检查。
    原算法默认输入为近似等距笛卡尔网格，若明显不等距则给出告警。
    """
    diffs = np.abs(np.diff(np.asarray(coord_1d, dtype=np.float64)))
    diffs = diffs[np.isfinite(diffs)]
    if diffs.size == 0:
        return
    baseline = float(np.nanmedian(diffs))
    if baseline <= 0.0:
        return
    rel_spread = float(np.nanmax(np.abs(diffs - baseline)) / baseline)
    if rel_spread > rel_tol:
        raise ValueError(
            f"{axis_name} coordinate spacing is non-uniform "
            f"(max relative spread={rel_spread:.3f}); "
            "echo_class algorithms require approximately Cartesian/equidistant grid."
        )


def _check_single_context(grid_data: xr.DataArray, valid_val=(-1000.0, 1000.0, np.nan)) -> xr.DataArray:
    """检查输入网格是否只有一个 member/time/dtime。"""
    normalized = meb.checkout_griddata(
        grid_data,
        is_single=False,
        valid_val=valid_val,
    )

    if normalized.member.size != 1:
        raise ValueError("griddata member dimension must contain exactly one value")
    if normalized.time.size != 1:
        raise ValueError("griddata time dimension must contain exactly one value")
    if normalized.dtime.size != 1:
        raise ValueError("griddata dtime dimension must contain exactly one value")

    return normalized


def _build_level_result(
    template: xr.DataArray,
    data_2d: np.ndarray,
    name: str,
    standard_name: str,
    long_name: str,
    valid_min: int,
    valid_max: int,
    extra_attrs=None,
) -> xr.DataArray:
    """将二维分类结果封装为 meteva_base 网格数据。"""
    merged_attrs: dict[str, Any] = {
        "standard_name": standard_name,
        "valid_min": valid_min,
        "valid_max": valid_max,
    }
    if extra_attrs:
        merged_attrs.update(dict(extra_attrs))

    data_6d = np.asarray(data_2d, dtype=np.float32)[None, None, None, None, :, :]
    result = _build_griddata_like(template, data_6d)
    return _finalize_classification_attrs(
        result,
        template,
        name=name,
        long_name=long_name,
        units="",
        extra_attrs=merged_attrs,
    )


def _level_lat_lon(grid_data: xr.DataArray):
    """取出六维网格中的 ``(level, lat, lon)``。

    ``member``、``time``、``dtime`` 已由调用方限定为单值。
    返回值只保留仰角层和经纬格点，供逐格分类使用。
    """
    ordered = grid_data.transpose("member", "level", "time", "dtime", "lat", "lon")
    values = np.ma.masked_invalid(np.asarray(ordered.values, dtype=np.float32))
    return values[0, :, 0, 0, :, :]


def _build_full_result(
    template: xr.DataArray,
    data_scan,
    original_shape,
    name: str,
    long_name: str,
    extra_attrs=None,
):
    """将 ``(level, lat, lon)`` 上的计算结果恢复为完整六维网格。"""
    # 原算法可能返回 masked array，
    # 这里统一转回普通 ndarray + nan，
    # 再恢复为 meteva_base 使用的六维网格形状。
    if np.ma.isMaskedArray(data_scan):
        restored = np.ma.filled(data_scan, np.nan).reshape(original_shape)
    else:
        restored = np.asarray(data_scan).reshape(original_shape)

    result = _build_griddata_like(template, restored.astype(np.float32, copy=False))
    return _finalize_classification_attrs(
        result,
        template,
        name=name,
        long_name=long_name,
        units="",
        extra_attrs=extra_attrs,
    )
