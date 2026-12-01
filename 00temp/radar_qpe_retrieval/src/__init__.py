#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Copyright (c) 2019 NMC Developers.
# Distributed under the terms of the GPL V3 License.
"""核心算法子包。

- ``qpe``：``QPEPlugin`` 等，输入/输出为 meteva ``grid_data`` 网格。
- ``radar_qc``：``PolarRadarQCPlugin``，基数据 → 极坐标质控 → 六维经纬网格。
- ``radar_grid``：``RadarGridPlugin``，基数据 → 六维经纬网格（不做质控）。
- ``utils``：基数据解析（``standard_data``）、极坐标网格化（``polar_grid``、``grid_2d``）等。

质控 / 网格化插件输出的六维网格即 ``QPEPlugin`` 的输入；全链路不依赖 cinrad / Py-ART。
"""

from .qpe import (
    QPEPlugin,
    ZtoR,
    EstimateRainRateA,
    EstimateRainRateHydro,
    EstimateRainRateKdp,
    EstimateRainRateZ,
    EstimateRainRateZA,
    EstimateRainRateZKdp,
    EstimateRainRateZPoly,
    EstimateZtoR,
    est_rain_rate_a,
    est_rain_rate_hydro,
    est_rain_rate_kdp,
    est_rain_rate_z,
    est_rain_rate_za,
    est_rain_rate_zkdp,
    est_rain_rate_zpoly,
)
from .radar_grid import RadarGridPlugin, RadarGridResult
from .radar_qc import PolarQCResult, PolarRadarQCPlugin, PolarSweep

__all__ = [
    "QPEPlugin",
    "EstimateRainRateZ",
    "EstimateRainRateZPoly",
    "EstimateRainRateKdp",
    "EstimateRainRateA",
    "EstimateRainRateZKdp",
    "EstimateRainRateZA",
    "EstimateRainRateHydro",
    "EstimateZtoR",
    "est_rain_rate_z",
    "est_rain_rate_zpoly",
    "est_rain_rate_kdp",
    "est_rain_rate_a",
    "est_rain_rate_zkdp",
    "est_rain_rate_za",
    "est_rain_rate_hydro",
    "ZtoR",
    "PolarRadarQCPlugin",
    "PolarQCResult",
    "PolarSweep",
    "RadarGridPlugin",
    "RadarGridResult",
]
