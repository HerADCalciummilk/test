# -*- coding: utf-8 -*-
"""项目根优先（加载 ``utils`` 合并 ``src/utils``），再 ``src``（加载 ``proc`` / ``runner``）。"""

# 带包名导入需要仓库根在 sys.path 上（类别为命名空间）
import sys as _sys
from pathlib import Path as _Path

_PKG_PARENT = str(_Path(__file__).resolve().parents[3])
if _PKG_PARENT not in _sys.path:
    _sys.path.append(_PKG_PARENT)

import os
import sys

_test_dir = os.path.dirname(os.path.abspath(__file__))
_root = os.path.dirname(_test_dir)
_src = os.path.join(_root, "src")
_ordered = (_root, _src)
for _p in _ordered:
    while _p in sys.path:
        sys.path.remove(_p)
for _p in reversed(_ordered):
    sys.path.insert(0, _p)
