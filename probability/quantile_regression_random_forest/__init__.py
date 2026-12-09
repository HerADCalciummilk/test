"""Quantile Regression Random Forest（分位数回归随机森林）。"""

from probability.quantile_regression_random_forest.src.quantile_regression_random_forest import apply_qrf, train_qrf

__all__ = ["apply_qrf", "train_qrf"]

# Ensure repository root is on sys.path so category dirs are PEP 420 namespaces
# (e.g. ``import downscale.orographic_temperature_downscaling``).
import os as _os
import sys as _sys
_repo_root = _os.path.normpath(
    _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..")
)
if _os.path.isdir(_repo_root) and _repo_root not in _sys.path:
    _sys.path.insert(0, _repo_root)
del _os, _sys, _repo_root
