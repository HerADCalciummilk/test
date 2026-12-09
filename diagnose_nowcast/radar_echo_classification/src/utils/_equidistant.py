#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Copyright (c) 2019 NMC Developers.
# Distributed under the terms of the GPL V3 License.
"""大范围经纬网格的等距重采样。

Steiner、特征识别、小波分类三个算法要求输入是等距的米制直角网格
（原 Py-ART 的 ``Grid`` 由雷达数据经方位等距投影网格化得到）。

真实经纬网格范围较小时，用局地近似即可把经纬度换算成米；
范围较大时，纬向距离随纬度变化，局地近似的偏差变大。此时本模块把经纬网格
重采样到以网格中心为原点的方位等距（aeqd）平面网格，算法在平面网格上运行，
结果再最近邻映射回原经纬网格：

1. 平面网格每个点反投影为经纬度，在原网格上做三次样条插值（缺测先用最近有效值填充，再按双线性有效权重 >=0.5 判定有效性）。
2. 算法在平面网格上运行（lon/lat 轴带 ``units="m"``，直接按米使用）。
3. 原经纬网格每个点投影到平面，取最近的平面像元（分类结果不能平均）。
"""

from __future__ import annotations

from warnings import warn

import numpy as np
import xarray as xr
from scipy.ndimage import distance_transform_edt, map_coordinates

from diagnose_nowcast.radar_echo_classification.src.utils._grid_utils import (
    _APPROX_COS_TOL,
    EARTH_METRES_PER_DEGREE,
    _build_griddata_like,
    _check_lonlat_range,
    _cos_deviation,
    _unit_scale_to_meters,
    _warn_if_nonuniform_spacing,
)

# 方位等距投影使用的球半径，与 EARTH_METRES_PER_DEGREE(111195 m/度) 对应。
_EARTH_RADIUS_M = 6371000.0
# 平面网格像元总数上限，防止误用导致内存耗尽。
_MAX_PLANE_CELLS = 100_000_000


class EquidistantMapper:
    """经纬网格 <-> 以网格中心为原点的方位等距平面网格。

    属性
    ----
    dx, dy : float
        平面网格的水平分辨率，单位米。
    """

    def __init__(
        self, grid: xr.DataArray, dx=None, dy=None, order: int = 3, isotropic: bool = False
    ) -> None:
        from pyproj import Proj
        self.order = int(order)

        self._lat = np.asarray(grid.lat.values, dtype=np.float64)
        self._lon = np.asarray(grid.lon.values, dtype=np.float64)
        nlat, nlon = self._lat.size, self._lon.size
        self._dlat = (self._lat[-1] - self._lat[0]) / (nlat - 1)
        self._dlon = (self._lon[-1] - self._lon[0]) / (nlon - 1)

        lat_c = 0.5 * (float(self._lat.min()) + float(self._lat.max()))
        lon_c = 0.5 * (float(self._lon.min()) + float(self._lon.max()))
        self._proj = Proj(proj="aeqd", lat_0=lat_c, lon_0=lon_c, R=_EARTH_RADIUS_M)

        # 平面分辨率：未显式给定时取网格中心处一个经/纬度步长对应的距离。
        # 经度步长在中心纬度处的距离约为纬度步长的 cos(lat) 倍，两者通常不等。
        auto_spacing = dx is None and dy is None
        if dx is None:
            x, y = self._proj(lon_c + self._dlon, lat_c)
            dx = float(np.hypot(x, y))
        if dy is None:
            x, y = self._proj(lon_c, lat_c + self._dlat)
            dy = float(np.hypot(x, y))
        if isotropic and auto_spacing:
            # 各向同性：两个方向取同一分辨率（几何平均，避免偏向任一方向）。
            dx = dy = float(np.sqrt(dx * dy))
        self.dx = float(dx)
        self.dy = float(dy)

        # 用原网格四条边的投影范围确定平面网格范围。
        edge_lon = np.concatenate([self._lon, self._lon, np.full(nlat, self._lon[0]), np.full(nlat, self._lon[-1])])
        edge_lat = np.concatenate([np.full(nlon, self._lat[0]), np.full(nlon, self._lat[-1]), self._lat, self._lat])
        ex, ey = self._proj(edge_lon, edge_lat)
        self._x0 = float(np.min(ex))
        self._y0 = float(np.min(ey))
        nx = int(np.ceil((float(np.max(ex)) - self._x0) / self.dx)) + 1
        ny = int(np.ceil((float(np.max(ey)) - self._y0) / self.dy)) + 1
        if nx * ny > _MAX_PLANE_CELLS:
            raise ValueError(
                f"等距平面网格过大 ({ny}x{nx})，请先裁剪输入网格或增大 dx/dy。"
                "若 lon/lat 轴放的是投影直角坐标而非经纬度，请给两个轴写上 units='m' 或 'km'。"
            )
        self._x = self._x0 + self.dx * np.arange(nx)
        self._y = self._y0 + self.dy * np.arange(ny)

        self._plane_index = None  # 平面点 -> 原网格分数下标（延迟计算）
        self._source_index = None  # 原网格点 -> 平面最近像元下标（延迟计算）

    # ------------------------------------------------------------------
    # 经纬网格 -> 平面网格
    # ------------------------------------------------------------------
    def _get_plane_index(self):
        if self._plane_index is None:
            xx, yy = np.meshgrid(self._x, self._y)
            lon_p, lat_p = self._proj(xx, yy, inverse=True)
            ilat = (lat_p - self._lat[0]) / self._dlat
            ilon = (lon_p - self._lon[0]) / self._dlon
            # 允许超出原网格边缘不超过半个像元（插值时按边缘值外推），
            # 否则原网格边缘一圈会因平面像元中心略偏出原网格而变成缺测。
            inside = (
                (ilat >= -0.5)
                & (ilat <= self._lat.size - 0.5)
                & (ilon >= -0.5)
                & (ilon <= self._lon.size - 0.5)
            )
            self._plane_index = (np.stack([ilat, ilon]), inside)
        return self._plane_index

    def resample(self, grid: xr.DataArray) -> xr.DataArray:
        """把同一经纬网格上的六维数据重采样到平面网格（lon/lat 轴单位为 m）。"""
        coords_idx, inside = self._get_plane_index()
        values = np.asarray(grid.values, dtype=np.float32)
        nlev = values.shape[1]
        plane = np.full((1, nlev, 1, 1, self._y.size, self._x.size), np.nan, dtype=np.float32)
        for k in range(nlev):
            field = values[0, k, 0, 0]
            valid = np.isfinite(field)
            if not valid.any():
                continue
            if valid.all():
                filled = field.astype(np.float32, copy=False)
            else:
                # 缺测点用最近的有效值填充，避免样条插值在有效/缺测边界产生振铃。
                nearest = distance_transform_edt(~valid, return_distances=False, return_indices=True)
                filled = field[tuple(nearest)].astype(np.float32, copy=False)
            interp = map_coordinates(filled, coords_idx, order=self.order, mode="nearest")
            # 有效性用双线性插值的权重判定：权重 >= 0.5 的平面点视为有效。
            weight = map_coordinates(valid.astype(np.float32), coords_idx, order=1, mode="nearest")
            plane[0, k, 0, 0] = np.where(inside & (weight >= 0.5), interp, np.nan)

        result = xr.DataArray(
            plane,
            dims=("member", "level", "time", "dtime", "lat", "lon"),
            coords={
                "member": grid.member.values,
                "level": grid.level.values,
                "time": grid.time.values,
                "dtime": grid.dtime.values,
                "lat": self._y,
                "lon": self._x,
            },
            name=grid.name,
            attrs=dict(grid.attrs),
        )
        result["lat"].attrs["units"] = "m"
        result["lon"].attrs["units"] = "m"
        return result

    # ------------------------------------------------------------------
    # 平面网格 -> 经纬网格
    # ------------------------------------------------------------------
    def _get_source_index(self):
        if self._source_index is None:
            lon_m, lat_m = np.meshgrid(self._lon, self._lat)
            xs, ys = self._proj(lon_m, lat_m)
            ix = np.rint((xs - self._x0) / self.dx).astype(np.int64)
            iy = np.rint((ys - self._y0) / self.dy).astype(np.int64)
            inside = (ix >= 0) & (ix < self._x.size) & (iy >= 0) & (iy < self._y.size)
            self._source_index = (
                np.clip(iy, 0, self._y.size - 1),
                np.clip(ix, 0, self._x.size - 1),
                inside,
            )
        return self._source_index

    def restore(self, result: xr.DataArray, orig_grid: xr.DataArray) -> xr.DataArray:
        """把平面网格上的单层分类结果最近邻映射回原经纬网格。"""
        iy, ix, inside = self._get_source_index()
        plane = np.asarray(result.values[0, 0, 0, 0], dtype=np.float32)
        out = np.where(inside, plane[iy, ix], np.nan).astype(np.float32)

        level_index = int(np.argmin(np.abs(orig_grid.level.values - result.level.values[0])))
        template = orig_grid.isel(member=[0], level=[level_index], time=[0], dtime=[0])
        restored = _build_griddata_like(template, out[None, None, None, None, :, :])
        restored.name = result.name
        restored.attrs = dict(result.attrs)
        return restored

    def restore_any(self, result, orig_grid: xr.DataArray):
        """``restore`` 的便捷封装：支持单个 DataArray 或字典。"""
        if isinstance(result, dict):
            return {key: self.restore(value, orig_grid) for key, value in result.items()}
        return self.restore(result, orig_grid)


def maybe_equidistant(grid: xr.DataArray, dx=None, dy=None, *, force: bool = False, isotropic: bool = False):
    """判断是否需要把经纬网格重采样为等距平面网格。

    默认仅当 lon/lat 是真实经纬网格（轴单位不是长度单位），且纬度跨度大到
    局地近似的纬向偏差超过 ``_APPROX_COS_TOL`` 时才重采样；
    投影直角坐标（轴带长度单位）和小范围经纬网格返回 ``None``，仍走原有路径。

    ``force=True`` 时真实经纬网格不论范围大小都重采样（投影直角坐标仍返回 ``None``）；
    ``isotropic=True`` 且未给定 ``dx/dy`` 时，平面两个方向分辨率取同一值。
    """
    lon_scale = _unit_scale_to_meters(getattr(grid.lon, "attrs", {}).get("units"))
    lat_scale = _unit_scale_to_meters(getattr(grid.lat, "attrs", {}).get("units"))
    if lon_scale is not None or lat_scale is not None:
        # 两个轴都是长度单位：已是投影直角坐标；只有一个：交给 get_xy_in_meters 报错。
        return None

    lat = np.asarray(grid.lat.values, dtype=np.float64)
    lon = np.asarray(grid.lon.values, dtype=np.float64)
    _check_lonlat_range(lat, lon)
    if lat.size < 2 or lon.size < 2:
        return None
    if not force and _cos_deviation(lat) <= _APPROX_COS_TOL:
        return None

    try:
        import pyproj  # noqa: F401
    except ImportError:
        warn(
            "未安装 pyproj，无法对大范围经纬网格做等距重采样，将使用局地近似。",
            UserWarning,
            stacklevel=2,
        )
        return None

    # 重采样按规则网格的下标插值，要求经纬度各自等距。
    _warn_if_nonuniform_spacing(lat, axis_name="lat")
    _warn_if_nonuniform_spacing(lon, axis_name="lon")
    return EquidistantMapper(grid, dx=dx, dy=dy, isotropic=isotropic)


__all__ = ["EquidistantMapper", "maybe_equidistant", "EARTH_METRES_PER_DEGREE"]



