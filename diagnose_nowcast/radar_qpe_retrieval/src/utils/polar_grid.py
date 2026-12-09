# -*- coding: utf-8 -*-
"""极坐标扫描层 → meteva 六维经纬网格（两个插件共用的辅助工具）。

``RadarGridPlugin``（仅网格化、无质控）与 ``PolarRadarQCPlugin``（解析 + 质控）都把各仰角的
极坐标场整理成 ``layers`` 列表，交给 :func:`layers_to_meteva_volume` 逐仰角
``grid_2d`` 并堆叠成六维体扫；再用 :func:`select_grid_level` 取出指定仰角。
"""
from __future__ import annotations

from typing import Sequence

import numpy as np
import pandas as pd
import meteva_base as meb
import xarray as xr

from diagnose_nowcast.radar_qpe_retrieval.src.utils.grid_2d import grid_2d


def radar_frequency_hz(radar_file) -> float | None:
    """由站配置波长（cm）换算发射频率（Hz）；缺失返回 ``None``。"""
    wl_cm = getattr(radar_file, "wavelength", None)
    if wl_cm is None:
        return None
    wl_cm = float(wl_cm)
    if not np.isfinite(wl_cm) or wl_cm <= 0:
        return None
    return 3e8 / (wl_cm * 0.01)

def _site_code_of(radar_file) -> str:
    for key in ("code", "site_code"):
        val = getattr(radar_file, key, None)
        if val:
            return str(val)
    return "RADAR"

def _site_name_of(radar_file) -> str | None:
    for key in ("name", "site_name"):
        val = getattr(radar_file, key, None)
        if val:
            return str(val)
    return None

def _apply_site_grid_attrs(gdata: meb.grid_data, radar_file) -> None:
    gdata.attrs["site_code"] = _site_code_of(radar_file)
    gdata.attrs["scan_time"] = str(pd.to_datetime(radar_file.scantime))
    freq_hz = radar_frequency_hz(radar_file)
    if freq_hz is not None:
        gdata.attrs["frequency"] = float(freq_hz)
        gdata.attrs["frequency_units"] = "Hz"
    site_name = _site_name_of(radar_file)
    if site_name:
        gdata.attrs["site_name"] = site_name
    lon = getattr(radar_file, "stationlon", None)
    lat = getattr(radar_file, "stationlat", None)
    if lon is not None:
        gdata.attrs["site_longitude"] = float(lon)
    if lat is not None:
        gdata.attrs["site_latitude"] = float(lat)

def _check_same_horiz_coordinates(grd_list: list[xr.DataArray]) -> bool:
    if not grd_list:
        return False
    ref = grd_list[0]
    for grd in grd_list[1:]:
        if not (
            (grd.member.values == ref.member.values).all()
            and np.allclose(grd.lat.values, ref.lat.values, atol=0.001)
            and np.allclose(grd.lon.values, ref.lon.values, atol=0.001)
        ):
            return False
    return True

def _attach_sweep_level_metadata(
    grid_data: xr.DataArray,
    level_coords: dict,
) -> xr.DataArray:
    normalized = meb.checkout_griddata(grid_data, is_single=False)
    elevation_deg = np.asarray(level_coords["elevation_deg"], dtype=np.float64).ravel()
    height_m = np.asarray(level_coords["height_m"], dtype=np.float64).ravel()
    if elevation_deg.size != int(normalized.sizes["level"]):
        raise ValueError(
            "elevation_deg length must match grid level size: "
            f"{elevation_deg.size} vs {int(normalized.sizes['level'])}"
        )
    if height_m.size != elevation_deg.size:
        raise ValueError("height_m must have the same length as elevation_deg")

    out = normalized.copy()
    out.attrs["level_coordinate"] = "elevation_deg"
    out.attrs["elevation_deg"] = [float(v) for v in elevation_deg]
    out.attrs["height_m"] = [float(v) for v in height_m]
    if "height_reference" in level_coords:
        out.attrs["height_reference"] = str(level_coords["height_reference"])
    if "range_m_used" in level_coords:
        out.attrs["range_m_used"] = float(level_coords["range_m_used"])
    if "site_alt_m" in level_coords:
        out.attrs["site_alt_m"] = float(level_coords["site_alt_m"])

    if "level" in out.coords:
        out.coords["level"].attrs["units"] = "degrees"
        out.coords["level"].attrs["standard_name"] = "elevation_angle"
        out.coords["level"].attrs["long_name"] = "radar fixed angle"
    return out

def _stack_gridded_sweeps(
    sweep_grids: list[xr.DataArray],
    level_coords: dict,
) -> xr.DataArray:
    if not sweep_grids:
        raise ValueError("sweep_grids must not be empty")
    if not _check_same_horiz_coordinates(sweep_grids):
        raise ValueError(
            "sweep_grids must share the same member/lat/lon coordinates "
            "(level may differ per sweep before stacking)"
        )

    nlevel = len(sweep_grids)
    if nlevel != len(level_coords["level_list"]):
        raise ValueError("sweep_grids length must match level_list length")

    parts = []
    for grid in sweep_grids:
        part = meb.checkout_griddata(grid, is_single=False)
        if int(part.sizes["level"]) != 1:
            raise ValueError("each sweep grid must have level dimension size 1")
        parts.append(part.values.astype(np.float32, copy=False))

    stacked_values = np.concatenate(parts, axis=1)
    template = meb.checkout_griddata(sweep_grids[0], is_single=False)
    base_grid = meb.get_grid_of_data(template)
    dtime_list = getattr(base_grid, "dtime_list", None)
    if dtime_list is None:
        dtime_list = list(base_grid.dtimes)
    member_list = getattr(base_grid, "member_list", None)
    if member_list is None:
        member_list = list(base_grid.members)

    volume_grid = meb.grid(
        base_grid.glon,
        base_grid.glat,
        gtime=base_grid.gtime,
        dtime_list=dtime_list,
        level_list=list(level_coords["level_list"]),
        member_list=member_list,
        level_type_attr="elevation",
    )
    volume = meb.grid_data(volume_grid, data=stacked_values)
    return _attach_sweep_level_metadata(volume, level_coords)

def _layer_to_meteva(
    data_2d: np.ndarray,
    lon_1d: np.ndarray,
    lat_1d: np.ndarray,
    *,
    field_name: str,
    radar_file,
    level: float,
    units: str,
    member: str | None = None,
    time: pd.Timestamp | None = None,
) -> meb.grid_data:
    if len(lon_1d) < 2 or len(lat_1d) < 2:
        raise ValueError("grid_2d 输出经纬度维度过小")
    dlon = float(lon_1d[1] - lon_1d[0])
    dlat = float(lat_1d[1] - lat_1d[0])
    if time is None:
        time = pd.to_datetime(radar_file.scantime)
    member = member or _site_code_of(radar_file)

    grid = meb.grid(
        [float(lon_1d.min()), float(lon_1d.max()), dlon],
        [float(lat_1d.min()), float(lat_1d.max()), dlat],
        gtime=time,
        dtime_list=[0],
        level_list=[float(level)],
        member_list=[member],
    )
    gdata = meb.grid_data(grid, np.asarray(data_2d, dtype=np.float32))
    gdata.name = field_name
    gdata.attrs["units"] = units
    gdata.attrs["var_name"] = field_name
    gdata.attrs["data_name"] = member
    _apply_site_grid_attrs(gdata, radar_file)
    return gdata

def layers_to_meteva_volume(
    layers: list[dict],
    radar_file,
    *,
    out_name: str,
    units: str,
    resolution: Sequence[int],
    standard_name: str | None = None,
) -> xr.DataArray:
    """逐仰角 ``grid_2d`` 并堆叠成六维体扫（``level`` = 各仰角，度）。

    ``layers`` 每项含 ``data`` / ``lon`` / ``lat``（同形 2-D）、``elevation_deg``、
    ``range_max_m``；各层共用同一经纬轴（首层决定）。

    ``out_name`` 为网格变量名（产品名，如 ``REF``）；``standard_name`` 为写入
    ``attrs["standard_name"]`` 的全称（如 ``reflectivity``），省略时与 ``out_name`` 相同。
    """
    if not layers:
        raise ValueError("layers must not be empty")
    alt = float(getattr(radar_file, "radarheight", 0.0) or 0.0)
    elev = np.asarray([float(l["elevation_deg"]) for l in layers], dtype=np.float64)
    range_m = float(layers[0]["range_max_m"])
    level_coords = {
        "tilt_indices": list(range(len(layers))),
        "level_list": [float(v) for v in elev],
        "elevation_deg": elev,
        "height_m": (alt + range_m * np.sin(np.deg2rad(elev))).astype(np.float64),
        "height_reference": "site_alt + max_range*sin(elevation)",
        "range_m_used": range_m,
        "site_alt_m": alt,
    }
    member = _site_code_of(radar_file)
    scan_time = pd.to_datetime(radar_file.scantime)

    x_out = y_out = None
    sweep_grids = []
    for layer in layers:
        gridded, x_out, y_out = grid_2d(
            np.asarray(layer["data"], dtype=np.float32),
            layer["lon"],
            layer["lat"],
            x_out=x_out,
            y_out=y_out,
            resolution=tuple(resolution),
        )
        sweep_grids.append(
            _layer_to_meteva(
                gridded,
                x_out,
                y_out,
                field_name=out_name,
                radar_file=radar_file,
                level=float(layer["elevation_deg"]),
                units=units,
                member=member,
                time=scan_time,
            )
        )

    volume = _stack_gridded_sweeps(sweep_grids, level_coords)
    volume.name = out_name
    volume.attrs["units"] = units
    volume.attrs["standard_name"] = standard_name or out_name
    _apply_site_grid_attrs(volume, radar_file)
    volume.attrs["site_alt_m"] = alt
    return volume

def select_grid_level(grid_data: xr.DataArray, level_index: int = 0) -> xr.DataArray:
    """从 meteva 网格中取出指定 ``level`` 层（例如某一仰角 PPI）。"""
    normalized = meb.checkout_griddata(grid_data, is_single=False)
    nlevel = int(normalized.sizes["level"])
    idx = int(level_index)
    if idx < 0 or idx >= nlevel:
        raise IndexError(f"level_index {idx} out of range for level size {nlevel}")
    return normalized.isel(level=[idx])


__all__ = ["layers_to_meteva_volume", "radar_frequency_hz", "select_grid_level"]
