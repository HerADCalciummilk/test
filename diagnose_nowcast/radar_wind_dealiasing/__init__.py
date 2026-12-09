#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Copyright (c) 2019 NMC Developers.
# Distributed under the terms of the GPL V3 License.
"""region_dealias 模块入口。"""

from diagnose_nowcast.radar_wind_dealiasing.src import GridGateFilter, RegionDealiasPlugin, dealias_region_based

__all__ = ["dealias_region_based", "RegionDealiasPlugin", "GridGateFilter"]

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
