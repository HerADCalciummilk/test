# -*- coding: utf-8 -*-
"""NIMM 共享插件工具包（``ancillary.utils``）。

提供 ``cli_base``、``nimm_cli``、``base_plugin``、``multipro_plugin``、
``data_prepare_plugin``、``data_distribute_pulgin``、``merge_params`` 等跨算法通用模块。

导入约定：``from ancillary.utils.xxx import ...``。

常用可调用插件
--------------
- ``from ancillary.utils.cli_base import CliBase, merge_params``
- ``from ancillary.utils.merge_params import merge_params, collect_merged_params``
- ``from ancillary.utils.nimm_cli import nimm_cli``
- ``from ancillary.utils.base_plugin import BasePlugin``
- ``from ancillary.utils.multipro_plugin import SimpleParallelTool``

统一调度（仓库根在 ``sys.path``）::

    python -m ancillary.utils.nimm_cli
    python -m ancillary.utils.nimm_cli frequency_matching_rain24
    python -m ancillary.utils.nimm_cli frequency_matching_rain24 pro_count=1
    python -m calibrate.frequency_matching_rain24
"""
