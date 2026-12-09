"""radar_wind_dealiasing 通用工具。合并 ``ancillary/utils`` 与 ``src/utils``。"""
import os

_here = os.path.dirname(os.path.abspath(__file__))
_src_utils = os.path.normpath(os.path.join(_here, "..", "src", "utils"))
if os.path.isdir(_src_utils) and _src_utils not in __path__:
    __path__.append(_src_utils)
