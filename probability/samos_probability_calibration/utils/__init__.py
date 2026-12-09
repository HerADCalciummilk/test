"""把共享 ``ancillary/utils`` 并入本包 ``utils``，以便 ``merge_params``。"""
import os

_here = os.path.dirname(os.path.abspath(__file__))
_src_utils = os.path.normpath(os.path.join(_here, "..", "src", "utils"))
if os.path.isdir(_src_utils) and _src_utils not in __path__:
    __path__.append(_src_utils)
