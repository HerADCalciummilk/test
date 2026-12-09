#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""基数据 → 经纬网格附属 CLI（无质控；轻量读入，不依赖 cinrad）。

在所属类别目录执行（或 ``python -m ancillary.utils.nimm_cli``）（``cli=grid`` 选择本入口）::

    python -m diagnose_nowcast.radar_qpe_retrieval cli=grid input_path=PATH output_dir=OUT
    python -m diagnose_nowcast.radar_qpe_retrieval cli=grid input_path=PATH fields=REF,KDP radius=230 resolution=500,500 output_dir=OUT
    python -m diagnose_nowcast.radar_qpe_retrieval cli=grid input_path=PATH output_dir=OUT volume=true

Python::

    from diagnose_nowcast.radar_qpe_retrieval.cli.radar_qpe_retrieval_grid_cli import process
    process(input_path="PATH", output_dir="OUT")

参数由 ``@merge_params(section="grid")`` 与 ``resource/conf.ini`` 的
``[grid]`` 合并：显式传入 > 输入配置（``config=``）> 默认 conf.ini > 签名预设。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Tuple


def _bootstrap_paths() -> None:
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


def _parse_fields(fields) -> Tuple[str, ...]:
    if fields is None:
        return ("REF",)
    if isinstance(fields, (list, tuple)):
        parts = [str(p).strip().upper() for p in fields if str(p).strip()]
    else:
        parts = [p.strip().upper() for p in str(fields).split(",") if p.strip()]
    return tuple(parts) or ("REF",)


def _parse_resolution(resolution) -> Tuple[int, int]:
    if resolution is None:
        return (1000, 1000)
    if isinstance(resolution, (list, tuple)) and len(resolution) >= 2:
        return (int(resolution[0]), int(resolution[1]))
    parts = [p.strip() for p in str(resolution).split(",") if p.strip()]
    if len(parts) != 2:
        raise ValueError(f"resolution 须为 NX,NY，收到 {resolution!r}")
    return (int(parts[0]), int(parts[1]))


@merge_params(section="grid")
def process(
    input_path: str = None,
    *,
    output_dir: str = None,
    fields: str = None,
    radius: int = 230,
    resolution: Tuple[int, int] = (1000, 1000),
    sweep: int = 0,
    volume: bool = False,
) -> Dict[str, Any]:
    """基数据 → 轻量读入 → ``RadarGridPlugin``（无质控）经纬网格 → 可选落盘。

    ``input_path`` / ``output_dir`` / ``fields`` 默认 ``None``，可由 ``conf.ini``
    ``[grid]`` 填补。默认只网格化 ``REF``，写出选定 ``sweep`` 层；
    ``volume=True`` 则写全仰角体。``radius`` 为截断斜距（km）。
    """
    if not input_path:
        raise ValueError(
            "input_path 必填（命令行 input_path=PATH 或 conf.ini [grid]）"
        )

    field_names = _parse_fields(fields)
    res = _parse_resolution(resolution)
    drange = None if radius is None else float(radius)

    from diagnose_nowcast.radar_qpe_retrieval.src.radar_grid import RadarGridPlugin
    from diagnose_nowcast.radar_qpe_retrieval.utils.grid_io import save_meteva_grid_to_netcdf

    plugin = RadarGridPlugin(
        fields=field_names,
        resolution=res,
        sweep=int(sweep),
        drange=drange,
    )
    gridded = plugin.process(input_path)
    levels, volumes = gridded.levels, gridded.volumes
    if not levels:
        raise ValueError(
            f"未网格化到任何产品：请求 {field_names}，请检查文件可用产品"
        )

    saved: Dict[str, str] = {}
    if output_dir is not None:
        out_root = Path(output_dir)
        out_root.mkdir(parents=True, exist_ok=True)
        to_write = volumes if volume else levels
        for product, grd in to_write.items():
            path = out_root / f"{product}.nc"
            save_meteva_grid_to_netcdf(grd, path)
            saved[product] = str(path)

    return {
        "levels": levels,
        "volumes": volumes,
        "saved": saved,
        "fields": tuple(levels.keys()),
    }
