# -*- coding: utf-8 -*-
"""用风速风向计算地形增强。"""
import os
import sys
from pathlib import Path

_CLI_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR = os.path.dirname(_CLI_DIR)
_PARENT = os.path.dirname(_ROOT_DIR)
_REPO_ROOT = os.path.dirname(_PARENT)
for _p in (_REPO_ROOT, _ROOT_DIR):
    if _p in sys.path:
        sys.path.remove(_p)
sys.path.insert(0, _ROOT_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(1, _REPO_ROOT)

import meteva_base as meb
import numpy as np

from downscale.orographic_precipitation_downscaling.src.orographic_enhancement import (
    MetaOrographicEnhancement,
)
from ancillary.utils.merge_params import merge_params

_UNBOUNDED = (-np.inf, np.inf, np.nan)


def _need(name, value):
    if value is None or not str(value).strip():
        raise ValueError("缺少参数: %s" % name)
    return value


@merge_params()
def process(
    temperature_path: str = None,
    humidity_path: str = None,
    pressure_path: str = None,
    wind_speed_path: str = None,
    wind_direction_path: str = None,
    orography_path: str = None,
    output_path: str = None,
    boundary_height: float = 1000.0,
    boundary_height_units: str = "m",
    config=None,
):
    """读温湿压、风速风向和地形，调用 ``MetaOrographicEnhancement.process``，按需写出。"""
    _ = config
    temperature_path = _need("temperature_path", temperature_path)
    humidity_path = _need("humidity_path", humidity_path)
    pressure_path = _need("pressure_path", pressure_path)
    wind_speed_path = _need("wind_speed_path", wind_speed_path)
    wind_direction_path = _need("wind_direction_path", wind_direction_path)
    orography_path = _need("orography_path", orography_path)
    temperature = meb.checkout_griddata(
        meb.read_griddata_from_nc(temperature_path), valid_val=_UNBOUNDED
    )
    humidity = meb.checkout_griddata(
        meb.read_griddata_from_nc(humidity_path), valid_val=_UNBOUNDED
    )
    pressure = meb.checkout_griddata(
        meb.read_griddata_from_nc(pressure_path), valid_val=_UNBOUNDED
    )
    wind_speed = meb.checkout_griddata(
        meb.read_griddata_from_nc(wind_speed_path), valid_val=_UNBOUNDED
    )
    wind_direction = meb.checkout_griddata(
        meb.read_griddata_from_nc(wind_direction_path), valid_val=_UNBOUNDED
    )
    orography = meb.checkout_griddata(
        meb.read_griddata_from_nc(orography_path),
        is_single=True,
        valid_val=_UNBOUNDED,
    )
    for label, field in (
        ("相对湿度场", humidity),
        ("气压场", pressure),
        ("风速场", wind_speed),
        ("风向场", wind_direction),
    ):
        if not meb.checkout_griddata_same_coords([temperature, field], is_time_match=True):
            raise ValueError(f"{label}与温度场的空间/时效坐标不一致")
    result = MetaOrographicEnhancement(
        boundary_height=boundary_height,
        boundary_height_units=boundary_height_units,
    ).process(temperature, humidity, pressure, wind_speed, wind_direction, orography)
    if output_path is not None and str(output_path).strip():
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        var_name = result.name if result.name else "orographic_enhancement"
        result.to_dataset(name=var_name).to_netcdf(output_file, mode="w")
    return result
