# -*- coding: utf-8 -*-
"""把包根与 ``src`` 加入 path，便于测试直接导入插件模块。

包根必须先于 ``src``，否则 ``import utils`` 会命中 ``src/utils``，
从而找不到 ``utils.base_plugin`` / ``utils.merge_params``。
"""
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


def _ensure_paths() -> None:
    root_s, src_s = str(_ROOT), str(_SRC)
    for p in (src_s, root_s):
        if p in sys.path:
            sys.path.remove(p)
    sys.path.insert(0, src_s)
    sys.path.insert(0, root_s)


_ensure_paths()
