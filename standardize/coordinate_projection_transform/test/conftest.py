# -*- coding: utf-8 -*-
"""pytest：仓库根（命名空间）+ 包根（便于 ``from cli...``）。"""

# 带包名导入需要仓库根在 sys.path 上（类别为命名空间）
import sys as _sys
from pathlib import Path as _Path

_PKG_PARENT = str(_Path(__file__).resolve().parents[3])
if _PKG_PARENT not in _sys.path:
    _sys.path.append(_PKG_PARENT)

_ROOT = str(_Path(__file__).resolve().parents[1])
if _ROOT in _sys.path:
    _sys.path.remove(_ROOT)
_sys.path.insert(0, _ROOT)
