# -*- coding: utf-8 -*-
"""把 cli_input 中误标为 lat/lon 的极坐标 hydro 场转到真经纬网格。

源文件里的 ``lat`` 实际是方位角（度），``lon`` 实际是斜距（km），来自
``MLL2217907250U.003.nc``（Monte Lema，单仰角约 1°）。本脚本用站点经纬与
``gate_longitude_latitude_km`` 还原库点位置，再 ``grid_2d`` 重采样，写入
``resource/sample/``，并跑一遍 ``HydroclassSemisupervisedPlugin`` 冒烟。
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

import meteva_base as meb  # noqa: E402

from radar_echo_classification.cli import save_echo_class_grid_to_netcdf  # noqa: E402
from radar_echo_classification.src import HydroclassSemisupervisedPlugin  # noqa: E402
from radar_qpe_retrieval.src.utils.grid_2d import grid_2d  # noqa: E402
from radar_qpe_retrieval.src.utils.standard_data import (  # noqa: E402
    gate_longitude_latitude_km,
)

CLI_INPUT = PKG / "test_data" / "echo_class" / "cli_input"
MLL = PKG / "test_data" / "echo_class" / "MLL2217907250U.003.nc"
OUT = PKG / "resource" / "sample"
RESOLUTION = (400, 400)

# 文件名 → (输出产品名, standard_name, 默认 units 回退)
FIELDS = {
    "hydro_corrected_reflectivity.nc": ("REF", "corrected_reflectivity", "dBZ"),
    "hydro_corrected_differential_reflectivity.nc": (
        "ZDR_COR",
        "corrected_differential_reflectivity",
        "dB",
    ),
    "hydro_specific_differential_phase.nc": (
        "KDP",
        "specific_differential_phase",
        "degrees/km",
    ),
    "hydro_uncorrected_cross_correlation_ratio.nc": (
        "RHO",
        "uncorrected_cross_correlation_ratio",
        "1",
    ),
    "hydro_temperature.nc": ("TMP", "air_temperature", "degree_C"),
}


def _site_from_mll() -> dict:
    with xr.open_dataset(MLL) as ds:
        lat0 = float(np.asarray(ds["latitude"].values).squeeze())
        lon0 = float(np.asarray(ds["longitude"].values).squeeze())
        alt = float(np.asarray(ds["altitude"].values).squeeze())
        elev = float(np.asarray(ds["fixed_angle"].values).squeeze())
        freq = float(np.asarray(ds["frequency"].values).squeeze())
        raw_t = np.asarray(ds["time_coverage_start"].values).squeeze().item()
        if isinstance(raw_t, (bytes, np.bytes_)):
            t0 = raw_t.decode()
        else:
            t0 = str(raw_t)
    return {
        "site_latitude": lat0,
        "site_longitude": lon0,
        "site_alt_m": alt,
        "elevation_deg": elev,
        "frequency": freq,
        "scan_time": t0.replace("Z", "+00:00"),
    }


def _polar_to_lonlat_grid(path: Path, product: str, standard_name: str, units_fallback: str, site: dict):
    da = meb.read_griddata_from_nc(str(path))
    # 文件中 lat=方位角°, lon=斜距 km
    az = np.asarray(da.lat.values, dtype=np.float64)
    range_km = np.asarray(da.lon.values, dtype=np.float64)
    data = np.asarray(da.isel(member=0, level=0, time=0, dtime=0).values, dtype=np.float64)
    if data.shape != (az.size, range_km.size):
        raise ValueError(f"{path.name} 形状 {data.shape} 与 az/range 不一致")

    elev = np.full(az.shape, float(site["elevation_deg"]), dtype=np.float64)
    lon_g, lat_g = gate_longitude_latitude_km(
        range_km=range_km,
        azimuth_deg=az,
        elev_deg=elev,
        centerlon=site["site_longitude"],
        centerlat=site["site_latitude"],
    )
    gridded, lon_out, lat_out = grid_2d(data, lon_g, lat_g, resolution=RESOLUTION)

    scan_time = pd.Timestamp(site["scan_time"])
    grid_def = meb.grid(
        [float(lon_out.min()), float(lon_out.max()), float(lon_out[1] - lon_out[0])],
        [float(lat_out.min()), float(lat_out.max()), float(lat_out[1] - lat_out[0])],
        gtime=scan_time,
        dtime_list=[0],
        level_list=[float(site["elevation_deg"])],
        member_list=["MLL"],
    )
    out = meb.grid_data(grid_def, np.asarray(gridded, dtype=np.float32))
    out.name = product
    units = da.attrs.get("units") or units_fallback
    out.attrs.update(
        {
            "units": units,
            "standard_name": standard_name,
            "level_type": "elevation",
            "level_coordinate": "elevation_deg",
            "elevation_deg": [float(site["elevation_deg"])],
            "site_latitude": site["site_latitude"],
            "site_longitude": site["site_longitude"],
            "site_alt_m": site["site_alt_m"],
            "site_name": "Monte_Lema_MLL",
            "frequency": float(site["frequency"]),
            "frequency_units": "Hz",
            "scan_time": str(scan_time),
            "source_polar_file": path.name,
            "note": "converted from az/range (mislabelled lat/lon) to geographic lon/lat",
        }
    )
    out["level"].attrs = {"units": "degrees", "standard_name": "elevation_angle"}
    return out


def main() -> None:
    if not MLL.is_file():
        raise FileNotFoundError(MLL)
    OUT.mkdir(parents=True, exist_ok=True)
    site = _site_from_mll()
    print("site", site)

    products = {}
    for fname, (product, standard_name, units) in FIELDS.items():
        src = CLI_INPUT / fname
        if not src.is_file():
            raise FileNotFoundError(src)
        grid = _polar_to_lonlat_grid(src, product, standard_name, units, site)
        products[product] = grid

    # 与反射率有效库对齐，避免源 KDP/温度在极坐标上“全场有值”导致空区也被分类
    ref_mask = np.isfinite(products["REF"].values)
    for product in ("ZDR_COR", "KDP", "RHO", "TMP"):
        vals = np.asarray(products[product].values, dtype=np.float32)
        products[product] = products[product].copy(data=np.where(ref_mask, vals, np.nan))

    for product, grid in products.items():
        out_path = OUT / f"MLL_202206280721_{product}_lonlat.nc"
        save_echo_class_grid_to_netcdf(grid, out_path)
        n = int(np.isfinite(grid.values).sum())
        print(
            f"  {out_path.name}: finite={n} "
            f"lat[{float(grid.lat.min()):.3f},{float(grid.lat.max()):.3f}] "
            f"lon[{float(grid.lon.min()):.3f},{float(grid.lon.max()):.3f}] "
            f"min/max={float(np.nanmin(grid.values)):.3g}/{float(np.nanmax(grid.values)):.3g}"
        )

    print("smoke hydroclass …")
    result = HydroclassSemisupervisedPlugin().process(
        refl=products["REF"],
        zdr=products["ZDR_COR"],
        kdp=products["KDP"],
        rhv=products["RHO"],
        temp=products["TMP"],
    )
    hydro = result["hydro"]
    hydro_path = OUT / "MLL_202206280721_hydroclass.nc"
    save_echo_class_grid_to_netcdf(hydro, hydro_path)
    vals = hydro.values[np.isfinite(hydro.values)]
    uniq, cnt = np.unique(vals.astype(int), return_counts=True)
    print(f"  wrote {hydro_path.name} finite={vals.size} classes={dict(zip(uniq.tolist(), cnt.tolist()))}")
    print("done →", OUT)


if __name__ == "__main__":
    main()
