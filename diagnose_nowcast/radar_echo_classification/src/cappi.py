#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Copyright (c) 2019 NMC Developers.
# Distributed under the terms of the GPL V3 License.
"""仰角体扫经纬网格转等高面（CAPPI）体扫网格。

回波分类算法（``steiner_conv_strat``、``feature_detection``、``conv_strat_raut``）
沿用 Py-ART 的约定：输入是带高度轴的三维 Grid，``work_level``、``level_m`` 为高度（米），
``cappi_level`` 为该高度轴上的层索引。而雷达基数据网格化得到的体扫（如 ``radar_qpe_retrieval``）
的 ``level`` 是仰角（度）。本模块把后者转换成前者：对每个像元计算各仰角的波束高度，
在高度方向上对相邻两个仰角层做线性插值，得到 ``level`` 为高度（米）的网格。

核心计算逻辑都收在 :class:`ElevationToCAPPIPlugin` 内部；命令行入口见
``cli/elevation_to_cappi_cli.py``。
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional
from warnings import warn

import numpy as np
import xarray as xr

from diagnose_nowcast.radar_echo_classification.src.utils._grid_utils import (
    _check_lonlat_range,
    _check_single_context,
    _unit_scale_to_meters,
)
from diagnose_nowcast.radar_echo_classification.utils.base_plugin import BasePlugin


class ElevationToCAPPIPlugin(BasePlugin):
    """仰角体扫经纬网格 → 等高面（CAPPI）体扫网格。

    输入的 ``level`` 是仰角（度）、水平为经纬网格；输出的 ``level`` 为高度（米），
    可直接作为 ``SteinerConvStratPlugin``、``FeatureDetectionPlugin``、
    ``ConvStratRautPlugin`` 的输入。

    流程
    ----
    1. 从 ``attrs`` 取站点经纬度、站点海拔和各层仰角（``_check_grid``、``_get_elevations``、``_site_info``）。
    2. 逐像元由到站点的大圆距离 ``s`` 和仰角 ``θ``，按 ``earth_radius_factor``
       倍的等效地球半径计算各层波束高度（``_ground_distance``、``_beam_height``）。
    3. 对每个目标高度，在每个像元上找到波束高度包住它的相邻两个仰角层，
       按高度线性插值（直接对输入值插值，dBZ 即在 dBZ 上线性插值）；
       目标高度低于最低层波束、高于最高层波束，或相邻两层任一缺测时，输出 NaN
       （``_interpolate``）。
    4. 组装六维结果网格并写入层坐标与属性（``_build_result``）。

    说明
    ----
    垂直插值作用于已网格化的各仰角层，波束高度按像元中心到站点的距离计算，与每个像元实际
    取到的雷达库相比，距离相差不超过一个像元，对应的高度差在十几米以内。
    """

    #: 地球半径（米）。
    EARTH_RADIUS_M = 6371000.0
    #: 默认输出高度（米）：500～10000 m、间隔 500 m。
    DEFAULT_HEIGHTS = tuple(float(h) for h in range(500, 10001, 500))
    #: 转换后不再成立的仰角体扫属性。
    ELEVATION_ONLY_ATTRS = ("elevation_deg", "height_m", "height_reference", "level_coordinate", "level_type")

    def __init__(
        self,
        heights: Optional[Sequence[float]] = None,
        earth_radius_factor: float = 4.0 / 3.0,
        reference: str = "msl",
    ) -> None:
        """初始化。

        参数
        ----
        heights : sequence of float, optional
            输出的目标高度（米），为空时取 ``DEFAULT_HEIGHTS``（500～10000 m、间隔 500 m）。
        earth_radius_factor : float, optional
            等效地球半径与地球半径之比，默认 4/3（标准大气折射）。
        reference : {"msl", "site"}, optional
            ``heights`` 的参考面：``"msl"`` 为海拔（站点海拔取自 ``attrs['site_alt_m']``），
            ``"site"`` 为高于雷达站。
        """
        heights = np.asarray(list(self.DEFAULT_HEIGHTS if heights is None else heights), dtype=np.float64).ravel()
        if heights.size == 0 or not np.all(np.isfinite(heights)):
            raise ValueError("heights 必须是非空的有限数值序列")
        if np.unique(heights).size != heights.size:
            raise ValueError("heights 不能有重复值")
        if earth_radius_factor <= 0:
            raise ValueError("earth_radius_factor 必须为正")
        if reference not in ("msl", "site"):
            raise ValueError("reference 只能是 'msl' 或 'site'")
        self.heights = np.sort(heights)
        self.earth_radius_factor = float(earth_radius_factor)
        self.reference = reference

    # ------------------------------------------------------------------ 输入检查与属性读取

    @staticmethod
    def _check_grid(volume: xr.DataArray) -> xr.DataArray:
        """检查并规整输入体扫：单一 member/time/dtime，且 ``lat/lon`` 必须是经纬度。

        参数
        ----
        volume : xr.DataArray
            六维 ``meteva_base`` 体扫网格。

        返回
        ----
        xr.DataArray
            通过检查的网格（维度顺序不变）。
        """
        grid = _check_single_context(volume, valid_val=(-1000.0, 1000.0, np.nan))
        for axis in ("lat", "lon"):
            if _unit_scale_to_meters(getattr(grid[axis], "attrs", {}).get("units")) is not None:
                raise ValueError("lon/lat 轴带长度单位，不是经纬度；本转换需要经纬度网格。")
        _check_lonlat_range(np.asarray(grid.lat.values, dtype=np.float64), np.asarray(grid.lon.values, dtype=np.float64))
        return grid

    @staticmethod
    def _get_elevations(volume: xr.DataArray) -> np.ndarray:
        """取各层仰角（度）：优先 ``attrs['elevation_deg']``，否则要求 ``level`` 本身是仰角。"""
        nlev = int(volume.sizes["level"])
        attr = volume.attrs.get("elevation_deg")
        if attr is not None:
            elev = np.asarray(attr, dtype=np.float64).ravel()
            if elev.size != nlev:
                raise ValueError(f"attrs['elevation_deg'] 长度 {elev.size} 与 level 数 {nlev} 不一致")
            return elev
        level_attrs = getattr(volume.level, "attrs", {})
        if str(level_attrs.get("standard_name", "")).lower() == "elevation_angle" or str(
            level_attrs.get("units", "")
        ).lower() in ("degree", "degrees", "deg"):
            return np.asarray(volume.level.values, dtype=np.float64)
        raise ValueError(
            "无法确定各层仰角：需要 attrs['elevation_deg']，或 level 坐标带 "
            "standard_name='elevation_angle' / units='degrees'。若 level 已是高度（米），不需要本转换。"
        )

    def _site_info(self, volume: xr.DataArray):
        """读取站点纬度、经度（度）和海拔（米）；``reference="msl"`` 缺海拔时按 0 m 并告警。"""
        attrs = volume.attrs
        for key in ("site_latitude", "site_longitude"):
            if key not in attrs:
                raise ValueError(f"体扫网格缺少 attrs['{key}']，无法计算波束高度。")
        lat0 = float(np.asarray(attrs["site_latitude"]).squeeze())
        lon0 = float(np.asarray(attrs["site_longitude"]).squeeze())
        if "site_alt_m" in attrs:
            alt = float(np.asarray(attrs["site_alt_m"]).squeeze())
        else:
            alt = 0.0
            if self.reference == "msl":
                warn("体扫网格缺少 attrs['site_alt_m']，按站点海拔 0 m 处理。", UserWarning, stacklevel=4)
        return lat0, lon0, alt

    # ------------------------------------------------------------------ 几何与插值

    @classmethod
    def _ground_distance(cls, lat, lon, lat0, lon0) -> np.ndarray:
        """网格各点到站点的大圆距离（米），形状 ``(nlat, nlon)``（haversine 公式）。"""
        p1 = np.deg2rad(lat0)
        p2 = np.deg2rad(np.asarray(lat, dtype=np.float64))[:, None]
        dl = np.deg2rad(np.asarray(lon, dtype=np.float64) - lon0)[None, :]
        h = np.sin((p2 - p1) / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
        return 2.0 * cls.EARTH_RADIUS_M * np.arcsin(np.sqrt(np.clip(h, 0.0, 1.0)))

    @staticmethod
    def _beam_height(s, theta_deg, effective_radius) -> np.ndarray:
        """波束中心高于雷达（米）：``Rm / (cos φ − sin φ · tan θ) − Rm``，``φ = s / Rm``。

        参数
        ----
        s : array_like
            到站点的大圆距离（米）。
        theta_deg : float
            仰角（度）。
        effective_radius : float
            等效地球半径 ``Rm``（米）。
        """
        phi = s / effective_radius
        denom = np.cos(phi) - np.sin(phi) * np.tan(np.deg2rad(theta_deg))
        with np.errstate(divide="ignore", invalid="ignore"):
            h = effective_radius / denom - effective_radius
        return np.where(denom > 1e-6, h, np.nan)

    def _interpolate(self, data: np.ndarray, beam_h: np.ndarray) -> np.ndarray:
        """在每个像元上把各仰角层按波束高度线性插值到 ``self.heights``。

        参数
        ----
        data : np.ndarray
            按仰角升序排列的各层数据，形状 ``(nlev, nlat, nlon)``。
        beam_h : np.ndarray
            各层波束高度（米，与 ``heights`` 同一参考面），形状同 ``data``。

        返回
        ----
        np.ndarray
            ``float32``，形状 ``(len(heights), nlat, nlon)``；无法插值处为 NaN。
        """
        nlev, nlat, nlon = data.shape
        out = np.full((self.heights.size, nlat, nlon), np.nan, dtype=np.float32)
        rows = np.arange(nlat)[:, None]
        cols = np.arange(nlon)[None, :]
        for j, target in enumerate(self.heights):
            # 波束高度随仰角递增：cnt 为不高于目标高度的层数。
            with np.errstate(invalid="ignore"):
                cnt = np.sum(beam_h <= target, axis=0)
            valid = (cnt >= 1) & (cnt <= nlev - 1)
            low = np.clip(cnt - 1, 0, nlev - 2)
            h_low = beam_h[low, rows, cols]
            h_high = beam_h[low + 1, rows, cols]
            d_low = data[low, rows, cols]
            d_high = data[low + 1, rows, cols]
            span = h_high - h_low
            valid &= np.isfinite(span) & (span > 0)
            with np.errstate(invalid="ignore", divide="ignore"):
                w = (target - h_low) / span
                val = (1.0 - w) * d_low + w * d_high
            out[j] = np.where(valid, val, np.nan)
        return out

    def _build_result(self, grid: xr.DataArray, out: np.ndarray, elev: np.ndarray) -> xr.DataArray:
        """把插值结果组装成六维网格，写入层坐标与等高面属性。

        参数
        ----
        grid : xr.DataArray
            输入体扫（提供 member/time/dtime/lat/lon 坐标和 attrs）。
        out : np.ndarray
            插值结果，形状 ``(len(heights), nlat, nlon)``。
        elev : np.ndarray
            升序排列的各层仰角（度），记入 ``source_elevation_deg``。
        """
        coords = {
            "member": grid.member.values,
            "level": self.heights.astype(np.float32),
            "time": grid.time.values,
            "dtime": grid.dtime.values,
            "lat": grid.lat.values,
            "lon": grid.lon.values,
        }
        result = xr.DataArray(
            out[None, :, None, None],
            dims=("member", "level", "time", "dtime", "lat", "lon"),
            coords=coords,
            name=grid.name,
        )
        for axis in ("lat", "lon"):
            result[axis].attrs = dict(grid[axis].attrs)
        attrs = {k: v for k, v in grid.attrs.items() if k not in self.ELEVATION_ONLY_ATTRS}
        attrs.update(
            {
                "level_type": "height",
                "level_coordinate": "height_m",
                "height_reference": "msl" if self.reference == "msl" else "above_site",
                "cappi_interpolation": "linear_in_height",
                "earth_radius_factor": self.earth_radius_factor,
                "source_elevation_deg": [float(v) for v in elev],
            }
        )
        result.attrs = attrs
        result["level"].attrs = {"units": "m", "long_name": "height", "standard_name": "height"}
        return result

    # ------------------------------------------------------------------ 主入口

    def process(self, volume: xr.DataArray) -> xr.DataArray:
        """把仰角体扫转换成等高面体扫。

        参数
        ----
        volume : xr.DataArray
            六维 ``meteva_base`` 体扫网格，``level`` 为仰角（度），``lat/lon`` 为经纬度；
            ``attrs`` 需含 ``site_latitude``、``site_longitude``，以及 ``elevation_deg``
            （或 ``level`` 带仰角标记）；``reference="msl"`` 时还应含 ``site_alt_m``。

        返回
        ----
        xr.DataArray
            六维网格，``level`` 为 ``heights``（米，升序），其余维度与输入一致。
        """
        grid = self._check_grid(volume)

        # 各层仰角升序排列，数据同步重排
        elev = self._get_elevations(grid)
        order = np.argsort(elev)
        elev = elev[order]
        if np.unique(elev).size != elev.size:
            raise ValueError("各层仰角有重复值，无法在高度方向插值")
        lat0, lon0, alt = self._site_info(grid)

        data = np.asarray(grid.transpose("member", "level", "time", "dtime", "lat", "lon").values, dtype=np.float32)
        data = data[0, :, 0, 0][order]  # (nlev, nlat, nlon)
        if data.shape[0] < 2:
            raise ValueError("至少需要 2 个仰角层才能在高度方向插值")

        # 各层波束高度（统一到 heights 的参考面）
        s = self._ground_distance(grid.lat.values, grid.lon.values, lat0, lon0)
        rm = self.EARTH_RADIUS_M * self.earth_radius_factor
        offset = alt if self.reference == "msl" else 0.0
        beam_h = np.stack([self._beam_height(s, e, rm) + offset for e in elev]).astype(np.float32)

        out = self._interpolate(data, beam_h)
        return self._build_result(grid, out, elev)


__all__ = ["ElevationToCAPPIPlugin"]
