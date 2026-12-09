#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""基数据质控次入口：基数据 → 极坐标质控 → 六维经纬网格（不依赖 cinrad / Py-ART）。

流程：基数据解析（``src.utils.standard_data``）→ 极坐标质控（``PolarRadarQCPlugin``）
→ 极坐标转经纬网格（六维 meteva 网格）→ 可选落盘。产出的 refl / kdp / att 网格
即 QPE 主入口（``radar_qpe_retrieval_cli``）的输入。

在所属类别目录执行（或 ``python -m ancillary.utils.nimm_cli``）（``cli=qc`` 选择本入口）::

    python -m diagnose_nowcast.radar_qpe_retrieval cli=qc input_path=PATH refl_output_path=refl.nc kdp_output_path=kdp.nc
    python -m diagnose_nowcast.radar_qpe_retrieval cli=qc input_path=PATH dem_path=DEM att_output_path=att.nc
    python -m diagnose_nowcast.radar_qpe_retrieval cli=qc input_path=PATH min_refl_dbz=20 despeckle=false

Python::

    from diagnose_nowcast.radar_qpe_retrieval.cli.radar_qpe_retrieval_qc_cli import process
    process(input_path="PATH", refl_output_path="refl.nc")

参数由 ``@merge_params(section="qc")`` 与 ``resource/conf.ini`` 的 ``[qc]`` 合并：
显式传入 > 输入配置 > 默认 conf.ini > 签名预设。给定 ``dem_path`` 则做波束遮挡。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Tuple


def _bootstrap_paths() -> None:
    """把所属类别目录与本包根放入 sys.path，使 ``utils.merge_params`` 可导入。"""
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


@merge_params(section="qc")
def process(
    input_path: str = None,
    *,
    dem_path: str = None,
    radius: int = 300,
    resolution: Tuple[int, int] = (1000, 1000),
    sweep: int = 0,
    use_attenuation_correction: bool = True,
    replace_refl_with_corrected: bool = True,
    attenuation_fzl_m: float = 4000.0,
    min_refl_dbz: float = 15.0,
    max_refl_dbz: float = 80.0,
    min_rho: float = 0.85,
    use_zdr: bool = True,
    use_phidp_texture: bool = True,
    use_kdp_texture: bool = True,
    despeckle: bool = True,
    despeckle_size: int = 15,
    refl_output_path: str = None,
    kdp_output_path: str = None,
    att_output_path: str = None,
) -> Dict[str, Any]:
    """极坐标质控统一入口：读基数据 → 质控 + 网格化 → 可选落盘。

    路径类参数默认 ``None``，可由 ``conf.ini`` ``[qc]`` 填补；
    其余有方法默认值。给定 ``dem_path`` 则做波束遮挡。
    ``radius`` 为读入的最大斜距（km）；``sweep`` 为输出的仰角序号。
    """
    if not input_path:
        raise ValueError(
            "input_path 必填（命令行 input_path=PATH 或 conf.ini [qc]）"
        )

    import meteva_base as meb

    from diagnose_nowcast.radar_qpe_retrieval.src.radar_qc import PolarRadarQCPlugin
    from diagnose_nowcast.radar_qpe_retrieval.utils.grid_io import save_meteva_grid_to_netcdf

    dem = None
    if dem_path is not None:
        dem = meb.read_griddata_from_nc(str(dem_path))

    plugin = PolarRadarQCPlugin(
        drange=None if radius is None else float(radius),
        resolution=tuple(int(v) for v in resolution),
        sweep=int(sweep),
        min_refl_dbz=float(min_refl_dbz),
        max_refl_dbz=float(max_refl_dbz),
        min_rho=float(min_rho),
        use_zdr=bool(use_zdr),
        use_phidp_texture=bool(use_phidp_texture),
        use_kdp_texture=bool(use_kdp_texture),
        use_attenuation_correction=bool(use_attenuation_correction),
        replace_refl_with_corrected=bool(replace_refl_with_corrected),
        attenuation_fzl_m=float(attenuation_fzl_m),
        despeckle=bool(despeckle),
        despeckle_size=int(despeckle_size),
    )
    result = plugin.process(input_path, dem=dem)

    # 次入口输出 QPE 用的三个场（插件默认的 grid_fields）
    refl = result.levels.get("REF")
    kdp = result.levels.get("KDP")
    att = result.levels.get("ATT")

    if refl_output_path is not None:
        save_meteva_grid_to_netcdf(refl, refl_output_path)
    if kdp_output_path is not None and kdp is not None:
        save_meteva_grid_to_netcdf(kdp, kdp_output_path)
    if att_output_path is not None and att is not None:
        save_meteva_grid_to_netcdf(att, att_output_path)

    return {
        "refl": refl,
        "kdp": kdp,
        "att": att,
        "sweeps": result.sweeps,
        "excluded": result.excluded,
    }
