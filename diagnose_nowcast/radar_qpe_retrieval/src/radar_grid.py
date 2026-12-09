# -*- coding: utf-8 -*-
"""雷达基数据网格化插件：解析后不做质控，直接输出六维经纬网格。

数据流（不依赖 cinrad / Py-ART）::

    基数据文件路径 → 内部解析（src.utils.standard_data.StandardDataLite）
        → 逐仰角取产品 → 极坐标转经纬网格（src.utils.polar_grid）→ 六维 meteva 网格

与 ``PolarRadarQCPlugin`` 的区别：本插件不做任何质控，库点原样网格化；
需要质控、衰减订正时用 ``src/radar_qc.py``。两者共用 ``src/utils/polar_grid.py``。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import xarray as xr

from diagnose_nowcast.radar_qpe_retrieval.src.utils.polar_grid import layers_to_meteva_volume, select_grid_level
from diagnose_nowcast.radar_qpe_retrieval.src.utils.standard_data import StandardDataLite
from diagnose_nowcast.radar_qpe_retrieval.utils.base_plugin import BasePlugin

# 标准格式产品名 → (全称，写入网格 attrs["standard_name"]，单位)
STANDARD_PRODUCT_META = {
    "REF": ("reflectivity", "dBZ"),
    "TREF": ("total_reflectivity", "dBZ"),
    "KDP": ("specific_differential_phase", "deg/km"),
    "ZDR": ("differential_reflectivity", "dB"),
    "RHO": ("cross_correlation_ratio", "1"),
    "PHI": ("differential_phase", "deg"),
    "VEL": ("velocity", "m/s"),
    "SW": ("spectrum_width", "m/s"),
}

DEFAULT_GRID_FIELDS = ("REF",)


@dataclass
class RadarGridResult:
    """解析 + 网格化结果。

    Attributes
    ----------
    levels :
        产品名 → 指定仰角的 meb 六维单层网格。
    volumes :
        产品名 → 全仰角 meb 六维体扫网格（``level`` = 各仰角）。
    """

    levels: dict
    volumes: dict


class RadarGridPlugin(BasePlugin):
    """基数据 → 六维经纬网格（无质控）。

    ``process(radar_path)`` 返回 ``RadarGridResult``。``radar_path`` 是雷达基数据
    文件路径（标准格式，自动识别 gzip/bz2），由插件内部解析；调用方无需了解解析器。
    基数据里没有的产品会被跳过。

    Parameters
    ----------
    fields :
        要网格化的产品名（``REF`` / ``KDP`` / ``ZDR`` / ``RHO`` / ``PHI`` 等）。
    resolution :
        输出网格 ``(NX, NY)``。
    sweep :
        ``levels`` 取出的仰角序号。
    drange :
        截断斜距（km）；``None`` 表示不截断。
    """

    def __init__(
        self,
        *,
        fields: Sequence[str] = DEFAULT_GRID_FIELDS,
        resolution: Sequence[int] = (1000, 1000),
        sweep: int = 0,
        drange: float | None = None,
    ):
        self.fields = tuple(str(f).upper() for f in fields) or DEFAULT_GRID_FIELDS
        self.resolution = tuple(int(v) for v in resolution)
        self.sweep = int(sweep)
        self.drange = None if drange is None else float(drange)

    def _product_to_volume(self, radar_file, product: str) -> xr.DataArray:
        """基数据的单个产品 → 全仰角 meteva 经纬体扫网格。"""
        product = str(product).upper()
        tilts = radar_file.available_tilt(product)
        if not tilts:
            raise KeyError(f"radar has no product {product!r}")

        standard_name, units = STANDARD_PRODUCT_META.get(product, (product, "1"))
        layers = []
        for tilt in tilts:
            data = radar_file.get_array(
                tilt=tilt,
                drange=self.drange,
                dtype=product,
                fill_value=np.nan,
                out_dtype=np.float32,
            )
            lon, lat = radar_file.get_gate_lon_lat(tilt, dtype=product, drange=self.drange)
            range_km = radar_file.get_range_axis(tilt, dtype=product, drange=self.drange)
            layers.append(
                {
                    "data": data,
                    "lon": lon,
                    "lat": lat,
                    "elevation_deg": float(radar_file.get_elevation(tilt)),
                    "range_max_m": (
                        float(np.nanmax(range_km)) * 1000.0 if range_km.size else 0.0
                    ),
                }
            )
        return layers_to_meteva_volume(
            layers, radar_file, out_name=product, units=units,
            resolution=self.resolution, standard_name=standard_name,
        )

    def process(self, radar_path) -> RadarGridResult:
        """基数据文件 → 各产品六维经纬网格（缺产品跳过）。"""
        radar_file = StandardDataLite(str(radar_path))
        volumes: dict = {}
        levels: dict = {}
        for product in self.fields:
            if not radar_file.available_tilt(product):
                continue
            vol = self._product_to_volume(radar_file, product)
            volumes[product] = vol
            levels[product] = select_grid_level(vol, self.sweep)
        return RadarGridResult(levels=levels, volumes=volumes)
