#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Copyright (c) 2019 NMC Developers.
# Distributed under the terms of the GPL V3 License.
"""仰角体扫转等高面（CAPPI）命令行。

把 ``level`` 为仰角（度）的体扫网格转换成 ``level`` 为高度（米）的等高面体扫，
结果可直接作为 ``steiner_conv_strat``、``feature_detection``、``conv_strat_raut`` 的输入。

在本包目录执行::

    python -m cli elevation_to_cappi volume_path=PATH [heights=1000,2000,3000] [output_path=PATH]

Python::

    from cli.elevation_to_cappi_cli import process
    process(volume_path="PATH", heights=[1000, 2000, 3000])
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

import meteva_base as meb
import xarray as xr


def _bootstrap_paths() -> None:
    """沿用原脚本：把所属类别目录放进 sys.path，并让包根上的 utils 优先。"""
    root = Path(__file__).resolve().parent.parent
    temp_root = root.parent
    temp_s = str(temp_root)
    if temp_s not in sys.path:
        sys.path.insert(0, temp_s)
    root_s = str(root)
    if root_s not in sys.path:
        sys.path.insert(0, root_s)


_bootstrap_paths()

from ancillary.utils.merge_params import merge_params
from ancillary.utils.conf_ini import overlay_none


def _as_height_list(heights) -> Optional[List[float]]:
    """把命令行/ini 给出的高度规整成浮点列表：支持标量、逗号分隔字符串和序列。"""
    if heights is None:
        return None
    if isinstance(heights, str):
        heights = [item for item in heights.replace(" ", "").split(",") if item]
    elif not isinstance(heights, (list, tuple)):
        try:
            heights = list(heights)
        except TypeError:
            heights = [heights]
    return [float(item) for item in heights]


@merge_params()
def process(
    volume_path: str,
    *,
    heights: Optional[List[float]] = None,
    earth_radius_factor: float = 4.0 / 3.0,
    reference: str = "msl",
    output_path: Optional[str] = None, config=None) -> xr.DataArray:
    """把仰角体扫经纬网格转换为等高面（CAPPI）体扫网格。

    参数
    ----
    volume_path : str
        输入仰角体扫网格 NetCDF 文件路径。``level`` 为仰角（度）；``attrs`` 需含
        ``site_latitude``、``site_longitude``，``elevation_deg``（或 ``level`` 带仰角标记），
        ``reference="msl"`` 时还应含 ``site_alt_m``。
    heights : list of float, optional
        输出的目标高度（米），命令行可写 ``heights=1000,2000,3000``；
        为空时取 500～10000 m、间隔 500 m。
    earth_radius_factor : float, optional
        等效地球半径与地球半径之比，默认 4/3（标准大气折射）。
    reference : str, optional
        ``heights`` 的参考面：``"msl"`` 为海拔，``"site"`` 为高于雷达站。
    output_path : str, optional
        结果 NetCDF 输出路径；为空时仅返回内存结果。

    返回
    ----
    xr.DataArray
        六维网格，``level`` 为高度（米，升序），属性 ``level_type='height'``。
    """
    # 只填补仍为 None 的项。默认 resource/conf.ini 为空，不改已传入的参数。
    _over = overlay_none(__file__, config, {
        "heights": (heights, "float_list"),
        "output_path": (output_path, "str"),
    })
    heights = _as_height_list(_over['heights'])
    output_path = _over['output_path']
    from diagnose_nowcast.radar_echo_classification.src.cappi import ElevationToCAPPIPlugin

    # 读入
    volume = meb.read_griddata_from_nc(volume_path)
    # 插件计算
    plugin = ElevationToCAPPIPlugin(
        heights=heights,
        earth_radius_factor=float(earth_radius_factor),
        reference=reference,
    )
    result = plugin(volume)
    # 写出 NetCDF
    if output_path is not None:
        from diagnose_nowcast.radar_echo_classification.cli import save_echo_class_grid_to_netcdf

        save_echo_class_grid_to_netcdf(result, output_path)
    return result
