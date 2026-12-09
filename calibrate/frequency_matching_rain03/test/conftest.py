# -*- coding: utf-8 -*-
"""pytest path bootstrap。"""
from __future__ import annotations

# 带包名导入需要仓库根在 sys.path 上（类别为命名空间）
import sys as _sys
from pathlib import Path as _Path

_PKG_PARENT = str(_Path(__file__).resolve().parents[3])
if _PKG_PARENT not in _sys.path:
    _sys.path.append(_PKG_PARENT)


import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
for p in (str(_ROOT), str(_SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)
