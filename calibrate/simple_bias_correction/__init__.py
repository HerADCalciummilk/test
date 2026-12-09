#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Copyright (c) 2019 NMC Developers.
# Distributed under the terms of the GPL V3 License.
"""简单加性偏差订正模块。"""

from calibrate.simple_bias_correction.src.simple_bias_correction import (
    ApplyBiasCorrection,
    CalculateForecastBias,
    apply_additive_correction,
    evaluate_additive_error,
)

__all__ = [
    "CalculateForecastBias",
    "ApplyBiasCorrection",
    "evaluate_additive_error",
    "apply_additive_correction",
]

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
