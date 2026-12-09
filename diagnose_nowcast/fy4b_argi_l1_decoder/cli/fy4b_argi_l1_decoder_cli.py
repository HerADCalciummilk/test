# -*- coding: utf-8 -*-
"""FY-4B AGRI L1 解码。

``process`` 按 ``module`` 调用单文件或批量通道插件。
配置键都是具名参数。``None`` 再读 ini。

写回规则：
- ``module=batch`` 必须给出 ``output_root``，按 ``CHxx/YYYYMMDD/YYYYMMDDHH.nc`` 落盘，返回路径列表。
- ``module=single`` 始终返回各通道 ``xr.Dataset`` 列表；仅给出 ``output_dir`` 时才同时写回 nc。
  不给 ``output_dir`` 时不落盘（命令行下结果不会保存，只适合 Python 调用）。
"""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _path in (str(_ROOT / "src"), str(_ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from ancillary.utils.merge_params import merge_params

# module 的别名，兼容旧写法
_MODULE_ALIASES = {"batch_latlon": "batch", "single_file": "single"}


def _centers(text: str):
    return [item.strip() for item in str(text).split(",") if item.strip()]


def _missing(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _require(name: str, value):
    """必填项检查：参数与 conf.ini 都没有时报错，不猜测路径。"""
    if _missing(value):
        raise ValueError(f"{name} 未指定。请传同名参数，或在 resource/conf.ini 中填写 {name}")
    return value


def _abs_path(value):
    """路径转绝对路径。相对路径按包根目录解析，空值返回 None。"""
    if _missing(value):
        return None
    path = Path(str(value).strip()).expanduser()
    return str(path if path.is_absolute() else (_ROOT / path).resolve())


# 带包名导入需要仓库根在 sys.path 上（类别为命名空间）
import sys as _sys
from pathlib import Path as _Path

_PKG_PARENT = str(_Path(__file__).resolve().parents[3])
if _PKG_PARENT not in _sys.path:
    _sys.path.append(_PKG_PARENT)

@merge_params(sections=("cli", "grid", "batch", "single"), anchor=__file__)
def process(
    module: str = "batch",
    input_root: str = None,
    output_root: str = None,
    start_time: str = None,
    end_time: str = None,
    centers: str = "1050E,1330E",
    overwrite: bool = False,
    recursive: bool = False,
    input_hdf: str = None,
    output_dir: str = None,
    resolution: float = 0.04,
    lat_min: float = -60.0,
    lat_max: float = 60.0,
    lon_half_width: float = 75.0,
    channels: str = "1-15",
    resampling: str = "bilinear",
    config: str = None,
):
    """按 module 调度单文件或批量解码插件。

    参数优先级由 ``@merge_params`` 处理：调用参数 > 本次 ``config`` > ``resource/conf.ini`` > 签名预设。

    Args:
        module: ``batch`` 批量，``single`` 单文件。
        input_root: 批量 HDF 输入根目录，必填。
        output_root: 批量输出根目录，必填。
        start_time / end_time: 批量起止时间，支持 YYYYMMDD、YYYYMMDDHH、YYYYMMDDHHMM、YYYYMMDDHHMMSS，必填。
        centers: 批量筛选的星下点，逗号分隔。
        overwrite: 批量时已存在的 nc 是否覆盖。
        recursive: 批量时是否递归扫描子目录。
        input_hdf: 单文件输入 HDF，必填。
        output_dir: 单文件输出目录。给出则写回各通道 nc；留空则不落盘。无论是否给出都返回各通道 ``xr.Dataset``。
        resolution / lat_min / lat_max / lon_half_width: 目标经纬度网格。
        channels: 通道，如 ``1-15`` 或 ``1,3,7``。
        resampling: ``nearest`` 或 ``bilinear``。
        config: 本次使用的 ini；省略则读 ``resource/conf.ini``。

    Returns:
        ``module=single``：各通道 ``xr.Dataset`` 列表（与 ``channels`` 顺序一致）；
        ``module=batch``：本次新写出的 nc 路径列表。
    """
    module_name = _MODULE_ALIASES.get(str(module).strip(), str(module).strip())
    if module_name not in ("batch", "single"):
        raise ValueError("module 未指定或无效，可选 batch、single")

    if module_name == "single":
        from diagnose_nowcast.fy4b_argi_l1_decoder.src.fy4_latlon_channel_plugin import FY4LatLonChannelPlugin

        # 读入：单文件必须有输入 HDF；输出目录可空（空则返回数据）
        hdf_path = _abs_path(_require("input_hdf", input_hdf))
        out_dir = _abs_path(output_dir)
        # 单文件：定标并重采样到经纬度网格
        return FY4LatLonChannelPlugin(
            resolution=resolution,
            lat_min=lat_min,
            lat_max=lat_max,
            lon_half_width=lon_half_width,
            channels=channels,
            resampling=resampling,
        ).process(hdf_path, out_dir)

    from diagnose_nowcast.fy4b_argi_l1_decoder.src.fy4_batch_latlon_channel_plugin import FY4BatchLatLonChannelPlugin

    # 读入：批量必须有输入、输出根目录和起止时间
    in_root = _abs_path(_require("input_root", input_root))
    out_root = _abs_path(_require("output_root", output_root))
    start = str(_require("start_time", start_time)).strip()
    end = str(_require("end_time", end_time)).strip()
    # 批量：按时段扫描 HDF，再逐文件调用通道解码并落盘
    return FY4BatchLatLonChannelPlugin(
        input_root=in_root,
        output_root=out_root,
        start_time=start,
        end_time=end,
        resolution=resolution,
        lat_min=lat_min,
        lat_max=lat_max,
        lon_half_width=lon_half_width,
        channels=channels,
        resampling=resampling,
        centers=_centers(centers),
        overwrite=overwrite,
        recursive=recursive,
    ).process()
