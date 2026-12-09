# -*- coding: utf-8 -*-
"""按类别目录定位算法包（PEP 420 命名空间布局）。

仓库布局::

    <repo>/                 # 导入根（须在 sys.path 上）
      standardize/<pkg>/
      diagnose_nowcast/<pkg>/
      ...
      ancillary/utils/      # 本文件 → ``ancillary.utils.pkg_layout``

导入示例::

    from downscale.orographic_temperature_downscaling.src.lapse_rate import LapseRate
    from ancillary.utils.merge_params import merge_params
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Union

CATEGORIES: Sequence[str] = (
    "standardize",
    "diagnose_nowcast",
    "downscale",
    "probability",
    "calibrate",
    "multi_blend",
    "seamless",
    "consistency",
    "ancillary",
)

_PathLike = Union[str, os.PathLike]


def repo_root() -> Path:
    """返回算法仓库根目录。"""
    return Path(__file__).resolve().parents[2]


def ensure_repo_root_on_path(root: Optional[Path] = None) -> str:
    """保证仓库根在 ``sys.path`` 最前（类别目录作为命名空间可见）。"""
    root = root or repo_root()
    s = str(root)
    if s in sys.path:
        sys.path.remove(s)
    sys.path.insert(0, s)
    return s


def category_dirs(root: Optional[Path] = None) -> List[Path]:
    """返回仓库下存在的类别目录列表。"""
    root = root or repo_root()
    return [root / c for c in CATEGORIES if (root / c).is_dir()]


def package_category(name: str, root: Optional[Path] = None) -> str:
    """返回算法包所属类别名。"""
    root = root or repo_root()
    for c in CATEGORIES:
        if (root / c / name).is_dir():
            return c
    raise FileNotFoundError(
        "未在类别目录中找到包 %r（已查: %s）" % (name, ", ".join(CATEGORIES))
    )


def package_dir(name: str, root: Optional[Path] = None) -> Path:
    """按包名查找 ``<类别>/<包名>`` 目录。"""
    root = root or repo_root()
    cat = package_category(name, root=root)
    return root / cat / name


def dotted_package(name: str, root: Optional[Path] = None) -> str:
    """返回 ``类别.包名`` 点分模块前缀。"""
    return "%s.%s" % (package_category(name, root=root), name)


def ensure_on_path(*paths: _PathLike) -> List[str]:
    """将存在的目录追加到 ``sys.path``（已在其中则跳过）。"""
    out: List[str] = []
    for path in paths:
        p = Path(path)
        s = str(p)
        if p.is_dir():
            if s not in sys.path:
                sys.path.append(s)
            out.append(s)
    return out


def ensure_packages(
    *names: str,
    add_src: bool = True,
    add_root: bool = False,
    add_category: bool = False,
) -> List[str]:
    """可选：为裸 ``src`` 模块名导入追加 ``<包>/src``。

    优先使用 ``from <类别>.<包>.src.<模块> import ...``；本函数仅作过渡。
    默认会先 ``ensure_repo_root_on_path()``。
    """
    ensure_repo_root_on_path()
    ensured: List[str] = []
    for name in names:
        root = package_dir(name)
        candidates: List[Path] = []
        if add_category:
            candidates.append(root.parent)
        if add_root:
            candidates.append(root)
        if add_src:
            candidates.append(root / "src")
        ensured.extend(ensure_on_path(*candidates))
    return ensured


def ensure_categories_on_path(root: Optional[Path] = None) -> List[str]:
    """已废弃：改为只保证仓库根。"""
    return [ensure_repo_root_on_path(root)]
