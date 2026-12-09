# -*- coding: utf-8 -*-
"""网格站点融合 CLI。

``process`` 由 ``@merge_params`` 合参，优先级：显式（命令行 key=value / Python 关键字）
> 输入配置 ini > ``resource/conf.ini`` 非空项 > 签名预设。函数体只做校验与调用插件，
不再读取 ini。

``method`` 选择 idw、gaussian、kriging、cressman。
``reprocess`` 与 ``gaussian`` 相互独立。

形参名与 ``InterpSg`` 一一对应（驼峰改蛇形：``effectR``→``effect_r``、``nearNum``→``near_num``、
``halfR``→``half_r``），不再按方法加前缀；多个方法共有的参数（``near_num``、``reprocess``、
``outer_value``）只有一个名字，各方法专属参数只对相应 ``method`` 生效，其余被忽略。

示例（在所属类别目录执行（或 python -m ancillary.utils.nimm_cli））::

    python -m standardize.interpolation_station_grid method=idw sta=resource/obs_gust_d24.csv grid=resource/target_grid.nc
    python -m standardize.interpolation_station_grid method=idw sta=resource/obs_gust_d24.csv background=resource/bg_fcst_idw.nc reprocess=true
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

_PKG_ROOT = Path(__file__).resolve().parents[1]


def _bootstrap_paths() -> None:
    root = _PKG_ROOT
    parent = root.parent
    # 包根必须先于 src，否则 import utils 会命中 src/utils
    for path in (str(parent), str(root / "src"), str(root)):
        if path in sys.path:
            sys.path.remove(path)
        sys.path.insert(0, path)


_bootstrap_paths()

from ancillary.utils.merge_params import merge_params

_KRIGING_MODELS = ("spherical", "exponential", "gaussian")


# 带包名导入需要仓库根在 sys.path 上（类别为命名空间）
import sys as _sys
from pathlib import Path as _Path

_PKG_PARENT = str(_Path(__file__).resolve().parents[3])
if _PKG_PARENT not in _sys.path:
    _sys.path.append(_PKG_PARENT)

@merge_params()
def process(
    method: str = "idw",
    reprocess: bool = False,
    outer_value: Optional[float] = None,
    sta: str = None,
    grid: str = None,
    background: str = None,
    sta_type: str = None,
    grid_type: str = None,
    background_type: str = None,
    output: str = None,
    output_type: str = None,
    # 共有：idw / kriging / cressman 近邻站点数；None 时用各方法默认（idw 8、kriging 20、cressman 100）
    near_num: Optional[int] = None,
    # idw
    effect_r: float = 1000,
    decrease: int = 2,
    gaussian: bool = False,
    # gaussian
    half_r: float = 20,
    # kriging
    model: str = "spherical",
    sill: float = None,
    range_: float = None,
    nugget: float = 0.0,
    # cressman
    r_list: Optional[List[float]] = None,
    rain_limit: Optional[float] = None,
    num_limit: float = 1.0,
    smooth: float = 0.001,
    power_param: float = 2.0,
    r_km_scale: float = 1.35,
    innov_gain: float = 1.0,
    residual_passes: int = 0,
    residual_degree_polish: bool = True,
    residual_polish_rounds: int = 1,
    degree_blend: float = 0.85,
    station_anchor_radius: float = 0.35,
    station_anchor_strength: float = 0.0,
    config=None,
):
    """站点 → 格点插值。参数已由装饰器合参，这里只校验并调用 ``InterpSg``。

    - ``grid`` 与 ``background`` 至少其一；``grid`` 只取网格信息，场值不参与插值。
    - ``reprocess=true`` 时必须提供 ``background``。
    - ``output`` 给出则写格点 nc/m4，否则只打印结果。
    - ``near_num`` 为 ``None`` 时由插件按方法取默认（idw 8、kriging 20、cressman 100）；
      ``method=gaussian`` 不使用。
    - 各方法专属参数：idw 用 ``effect_r`` / ``decrease`` / ``gaussian``，gaussian 用 ``half_r``，
      kriging 用 ``model`` / ``sill`` / ``range_`` / ``nugget``，cressman 用 ``r_list`` 及其余
      高级参数；与当前 ``method`` 无关的参数被忽略（取值仍会先校验）。
    - cressman 高级参数里除 ``r_list`` 外，均只在 ``method=cressman`` 且 ``reprocess=true`` 时生效。
    """
    import meteva_base as meb
    from standardize.interpolation_station_grid.src.interp_sg_plugin import InterpSg

    name = InterpSg._normalize_method(method)
    do_reprocess = _as_bool(reprocess)

    sta_path = _abs(sta)
    grid_path = _abs(grid)
    bg_path = _abs(background)
    out_path = _abs(output)

    if not sta_path:
        raise ValueError("缺少 sta（站点文件）。请传 sta=...，或在 resource/conf.ini [input] 中填写")
    if not grid_path and not bg_path:
        raise ValueError("须提供 grid 或 background。请传 grid=... / background=...")
    if do_reprocess and not bg_path:
        raise ValueError("reprocess=true 时必须提供 background。请传 background=...")
    for label, path in (("sta", sta_path), ("grid", grid_path), ("background", bg_path)):
        if path and not Path(path).is_file():
            raise FileNotFoundError(f"{label} 文件不存在: {path}（相对路径按包根解析）")

    _check_numbers(
        near_num=near_num,
        effect_r=effect_r,
        decrease=decrease,
        half_r=half_r,
        nugget=nugget,
        sill=sill,
        range_=range_,
        rain_limit=rain_limit,
        num_limit=num_limit,
        smooth=smooth,
        power_param=power_param,
        r_km_scale=r_km_scale,
        innov_gain=innov_gain,
        residual_passes=residual_passes,
        residual_polish_rounds=residual_polish_rounds,
        degree_blend=degree_blend,
        station_anchor_radius=station_anchor_radius,
        station_anchor_strength=station_anchor_strength,
    )
    if model not in _KRIGING_MODELS:
        raise ValueError("model 仅支持 spherical / exponential / gaussian")

    sta_t = _io_type(sta_path, sta_type, default="m3", suffix_map={".csv": "csv"})
    grid_t = _io_type(grid_path, grid_type, default="m4", suffix_map={".nc": "nc"}) if grid_path else None
    bg_t = _io_type(bg_path, background_type, default="m4", suffix_map={".nc": "nc"}) if bg_path else None
    out_t = _io_type(out_path, output_type, default="m4", suffix_map={".nc": "nc"}) if out_path else None

    sta_data = _read_sta(sta_path, meb, sta_t)
    grid_info = None
    if grid_path:
        grid_data = _read_grid(grid_path, meb, grid_t)
        grid_info = meb.get_grid_of_data(grid_data)
    bg_data = _read_grid(bg_path, meb, bg_t) if bg_path else None

    outer_v = None if outer_value is None else float(outer_value)
    near = None if near_num is None else int(near_num)  # None：插件按方法取默认
    if name == "idw":
        plugin = InterpSg(
            method="idw",
            effectR=effect_r,
            nearNum=near,
            decrease=decrease,
            gaussian=_as_bool(gaussian),
            outer_value=outer_v,
            reprocess=do_reprocess,
        )
    elif name == "gaussian":
        plugin = InterpSg(
            method="gaussian",
            halfR=half_r,
            outer_value=outer_v,
            reprocess=do_reprocess,
        )
    elif name == "kriging":
        plugin = InterpSg(
            method="kriging",
            model=model,
            sill=sill,
            range_=range_,
            nugget=nugget,
            nearNum=near,
            outer_value=outer_v,
            reprocess=do_reprocess,
        )
    else:  # cressman
        plugin = InterpSg(
            method="cressman",
            r_list=_as_float_list(r_list) if r_list is not None else None,
            nearNum=near,
            outer_value=outer_v,
            reprocess=do_reprocess,
            rain_limit=rain_limit,
            num_limit=num_limit,
            smooth=smooth,
            power_param=power_param,
            r_km_scale=r_km_scale,
            innov_gain=innov_gain,
            residual_passes=residual_passes,
            residual_degree_polish=_as_bool(residual_degree_polish),
            residual_polish_rounds=residual_polish_rounds,
            degree_blend=degree_blend,
            station_anchor_radius=station_anchor_radius,
            station_anchor_strength=station_anchor_strength,
        )

    result = plugin.process(sta_data, grid_info, background=bg_data)
    if result is None:
        raise RuntimeError("插值返回 None：目标超出源网格时请检查 background / outer_value")
    if out_path:
        _write_grid(result, out_path, meb, out_t)
        print("写出 →", out_path)
    print(result)
    return result


def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in ("1", "true", "yes", "y", "on")


def _as_float_list(value) -> List[float]:
    if isinstance(value, str):
        parts = [p.strip() for p in value.split(",") if p.strip()]
        return [float(p) for p in parts]
    if isinstance(value, (list, tuple)):
        return [float(x) for x in value]
    return [float(value)]


def _check_numbers(**kw) -> None:
    if kw["effect_r"] <= 0:
        raise ValueError("effect_r 必须大于 0")
    if kw["half_r"] <= 0:
        raise ValueError("half_r 必须大于 0")
    if kw["near_num"] is not None and int(kw["near_num"]) < 1:
        raise ValueError("near_num 必须大于等于 1")
    if int(kw["decrease"]) < 0:
        raise ValueError("decrease 不能为负")
    if float(kw["nugget"]) < 0:
        raise ValueError("nugget 不能为负")
    for key in ("range_", "sill"):
        if kw[key] is not None and float(kw[key]) <= 0:
            raise ValueError("%s 必须大于 0" % key)
    # Cressman 度制路径（reprocess=true）高级参数；其它路径不使用，但仍先校验取值
    if not 0.0 <= float(kw["degree_blend"]) <= 1.0:
        raise ValueError("degree_blend 须在 [0, 1]")
    for key in ("power_param", "r_km_scale", "station_anchor_radius"):
        if float(kw[key]) <= 0:
            raise ValueError("%s 必须大于 0" % key)
    for key in (
        "num_limit",
        "smooth",
        "innov_gain",
        "residual_passes",
        "residual_polish_rounds",
        "station_anchor_strength",
    ):
        if float(kw[key]) < 0:
            raise ValueError("%s 不能为负" % key)


def _abs(path: Optional[str]) -> Optional[str]:
    """相对路径按包根解析（与 ini 约定一致）。"""
    if path is None or not str(path).strip():
        return None
    p = Path(str(path).strip()).expanduser()
    return str(p if p.is_absolute() else (_PKG_ROOT / p).resolve())


def _io_type(path: Optional[str], explicit: Optional[str], *, default: str, suffix_map: dict) -> str:
    if explicit is not None and str(explicit).strip():
        return str(explicit).strip().lower()
    suffix = Path(path).suffix.lower() if path else ""
    return suffix_map.get(suffix, default)


def _read_sta(path: str, meb, sta_type: str):
    if sta_type == "csv":
        return meb.read_stadata_from_csv(path)
    return meb.read_stadata_from_micaps3(path)


def _read_grid(path: str, meb, grid_type: str):
    if grid_type == "nc":
        return meb.read_griddata_from_nc(path)
    return meb.read_griddata_from_micaps4(path)


def _write_grid(grd, path: str, meb, grid_type: str) -> None:
    out = Path(path)
    if out.parent and str(out.parent) not in ("", "."):
        out.parent.mkdir(parents=True, exist_ok=True)
    if grid_type == "nc":
        meb.write_griddata_to_nc(grd, str(out), creat_dir=True)
    else:
        meb.write_griddata_to_micaps4(grd, str(out), creat_dir=True)
