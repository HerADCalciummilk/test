"""Shared utilities for linear_scd_multi_time_fusion.

导入约定：共享能力用 ``from ancillary.utils.xxx import ...``；
本包工具用 ``from seamless.linear_scd_multi_time_fusion.utils...`` 或相对导入。
"""
import os

_here = os.path.dirname(os.path.abspath(__file__))
_src_utils = os.path.normpath(os.path.join(_here, "..", "src", "utils"))
if os.path.isdir(_src_utils) and _src_utils not in __path__:
    __path__.append(_src_utils)
