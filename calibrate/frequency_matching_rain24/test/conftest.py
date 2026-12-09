# -*- coding: utf-8 -*-
"""pytest：仓库根（命名空间）+ 包根/src。"""
# 带包名导入需要仓库根在 sys.path 上（类别为命名空间）
import os
import sys
from pathlib import Path as _Path

_PKG_PARENT = str(_Path(__file__).resolve().parents[3])
if _PKG_PARENT not in sys.path:
    sys.path.append(_PKG_PARENT)

_test_dir = os.path.dirname(os.path.abspath(__file__))
_root = os.path.dirname(_test_dir)
_src = os.path.join(_root, "src")
for p in (_root, _src):
    if p not in sys.path:
        sys.path.insert(0, p)
