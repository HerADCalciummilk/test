#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Copyright (c) 2019 NMC Developers.
# Distributed under the terms of the GPL V3 License.
"""radar_qpe_retrieval 模块 CLI 菜单。"""

from typing import Optional, Sequence


def main(argv: Optional[Sequence[str]] = None):
    """列出本包命令行入口。"""
    del argv
    lines = [
        "radar_qpe_retrieval 命令行（在所属类别目录执行（或 python -m ancillary.utils.nimm_cli），参数均为 key=value）：",
        "",
        "QPE 降水反演（主入口）：",
        "  python -m diagnose_nowcast.radar_qpe_retrieval method=z refl_path=PATH [output_path=PATH]",
        "",
        "基数据 → 极坐标质控 → 六维经纬网格（次入口 cli=qc）：",
        "  python -m diagnose_nowcast.radar_qpe_retrieval cli=qc input_path=PATH refl_output_path=OUT "
        "[kdp_output_path=OUT] [att_output_path=OUT] [dem_path=DEM]",
        "",
        "基数据 → 经纬网格，无质控（次入口 cli=grid）：",
        "  python -m diagnose_nowcast.radar_qpe_retrieval cli=grid input_path=PATH output_dir=OUT "
        "[fields=REF,KDP] [radius=230] [volume=true]",
    ]
    print("\n".join(lines))
    return 0
