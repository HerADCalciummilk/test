# -*- coding: utf-8 -*-
"""从 test_data/sample 的雷达基数据与 EC 场，生成 ShowDoc 用 resource/sample。

流程
----
1. ``PolarRadarQCPlugin``：质控并网格化 ``REF`` / ``ZDR_COR`` / ``KDP`` / ``RHO``（仰角体扫）。
2. 按各仰角层波束海拔，把 EC 等压层温度插到与雷达同形的仰角网格。
3. ``ElevationToCAPPIPlugin``：由质控后 ``REF`` 生成 CAPPI。

输出写到 ``resource/sample/``，不改 ``test_data/sample`` 里的原始拷贝，也不同步到
``NIMM_pip_testdata``。
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]  # 00temp
PKG = Path(__file__).resolve().parents[1]  # radar_echo_classification
sys.path.insert(0, str(ROOT))

warnings.filterwarnings("ignore")

import meteva_base as meb  # noqa: E402

from radar_echo_classification.src import ElevationToCAPPIPlugin  # noqa: E402
from radar_qpe_retrieval.src.radar_qc import PolarRadarQCPlugin  # noqa: E402
from radar_qpe_retrieval.utils.grid_io import save_meteva_grid_to_netcdf  # noqa: E402
from utils.pressure_to_height_plugin import (  # noqa: E402
    UNDERGROUND_TOLERANCE_M,
    stack_pressure_levels,
)

SRC = PKG / "test_data" / "sample"
OUT = PKG / "resource" / "sample"
RADAR = SRC / "Z_RADR_I_Z9010_20260512000600_O_DOR_SAD_CAP_FMT.bin.bz2"
DEM = ROOT / "radar_qpe_retrieval" / "resource" / "sample" / "HGT_M_1KM_CHINA.nc"
ORO = SRC / "EC_D1D_orography_20km.nc"

# 与既有 small 样例一致：约 1.5 km、半径 300 km
RESOLUTION = (400, 400)
DRANGE_KM = 300.0
CAPPI_HEIGHTS = (1000.0, 2000.0, 3000.0, 4000.0, 5000.0)
PRESSURE_LEVELS = (
    1000, 950, 925, 900, 850, 800, 700, 600, 500, 400, 300, 250, 200, 150, 100, 50, 10,
)
def _ec_layer_path(kind: str, level: int) -> Path:
    return SRC / "EC" / kind / str(level) / "2026" / "20260512" / "2026051200.000.nc"


def _read_pressure_stack(kind: str) -> xr.DataArray:
    layers = []
    for level in PRESSURE_LEVELS:
        path = _ec_layer_path(kind, level)
        if not path.is_file():
            raise FileNotFoundError(path)
        field = meb.read_griddata_from_nc(str(path))
        layers.append(field.assign_coords(level=[float(level)]))
    return stack_pressure_levels(layers, level_units="hPa")


def _interp_horizontal(field_ll: np.ndarray, lat_src, lon_src, lat_dst, lon_dst) -> np.ndarray:
    """把 (nlev, nlat, nlon) 从规则经纬网格双线性插到目标 lat/lon。"""
    from scipy.interpolate import RegularGridInterpolator

    lat_src = np.asarray(lat_src, dtype=np.float64)
    lon_src = np.asarray(lon_src, dtype=np.float64)
    # RegularGridInterpolator 要求升序
    if lat_src[0] > lat_src[-1]:
        lat_src = lat_src[::-1]
        field_ll = field_ll[:, ::-1, :]
    if lon_src[0] > lon_src[-1]:
        lon_src = lon_src[::-1]
        field_ll = field_ll[:, :, ::-1]

    nlev = field_ll.shape[0]
    lon2d, lat2d = np.meshgrid(lon_dst, lat_dst)
    pts = np.column_stack([lat2d.ravel(), lon2d.ravel()])
    out = np.empty((nlev, lat_dst.size, lon_dst.size), dtype=np.float64)
    for k in range(nlev):
        interp = RegularGridInterpolator(
            (lat_src, lon_src),
            field_ll[k],
            bounds_error=False,
            fill_value=np.nan,
        )
        out[k] = interp(pts).reshape(lat_dst.size, lon_dst.size)
    return out


def _vertical_to_targets(
    heights_m: np.ndarray,
    values: np.ndarray,
    targets_m: np.ndarray,
) -> np.ndarray:
    """沿气压层高度把 values 插到 targets_m。

    heights_m / values: (nlev, nlat, nlon)；targets_m: (n_elev, nlat, nlon)。
    返回 (n_elev, nlat, nlon)。地下层（已置 NaN）不参与。
    """
    nlev, nlat, nlon = heights_m.shape
    n_tgt = targets_m.shape[0]
    out = np.full((n_tgt, nlat, nlon), np.nan, dtype=np.float64)

    valid = np.isfinite(heights_m)
    height_for_sort = np.where(valid, heights_m, np.inf)
    order = np.argsort(height_for_sort, axis=0)
    h_sorted = np.take_along_axis(heights_m, order, axis=0)
    v_sorted = np.take_along_axis(values, order, axis=0)
    h_sorted = np.where(np.isfinite(h_sorted), h_sorted, np.nan)

    for j in range(n_tgt):
        target = targets_m[j]
        col = np.full((nlat, nlon), np.nan, dtype=np.float64)
        for index in range(nlev - 1):
            z0 = h_sorted[index]
            z1 = h_sorted[index + 1]
            f0 = v_sorted[index]
            f1 = v_sorted[index + 1]
            ok = (
                np.isfinite(target)
                & np.isfinite(z0)
                & np.isfinite(z1)
                & np.isfinite(f0)
                & np.isfinite(f1)
                & (z1 > z0)
                & (target >= z0)
                & (target <= z1)
            )
            if not np.any(ok):
                continue
            w = (target[ok] - z0[ok]) / (z1[ok] - z0[ok])
            col[ok] = f0[ok] * (1.0 - w) + f1[ok] * w
        out[j] = col
    return out


def temperature_on_elevation_grid(refl: xr.DataArray) -> xr.DataArray:
    """EC 等压层温度 → 与 ``refl`` 同形的仰角网格温度（℃，波束海拔处）。"""
    tmp_stack = _read_pressure_stack("TMP")
    hgt_stack = _read_pressure_stack("HGT")
    oro = meb.read_griddata_from_nc(str(ORO))

    # 裁到雷达域附近，加速水平插值
    lat = np.asarray(refl.lat.values, dtype=np.float64)
    lon = np.asarray(refl.lon.values, dtype=np.float64)
    pad = 1.0
    lat_min, lat_max = float(lat.min()) - pad, float(lat.max()) + pad
    lon_min, lon_max = float(lon.min()) - pad, float(lon.max()) + pad

    def _crop(da: xr.DataArray) -> xr.DataArray:
        return da.sel(lat=slice(lat_min, lat_max), lon=slice(lon_min, lon_max))

    tmp_c = _crop(tmp_stack)
    hgt_c = _crop(hgt_stack)
    oro_c = _crop(oro)

    tmp_ll = np.asarray(tmp_c.transpose("level", "lat", "lon").values, dtype=np.float64)
    hgt_ll = np.asarray(hgt_c.transpose("level", "lat", "lon").values, dtype=np.float64)
    # member/time/dtime 已在 transpose 前挤掉：stack 是六维
    if tmp_ll.ndim != 3:
        tmp_ll = np.asarray(
            tmp_c.isel(member=0, time=0, dtime=0).transpose("level", "lat", "lon").values,
            dtype=np.float64,
        )
        hgt_ll = np.asarray(
            hgt_c.isel(member=0, time=0, dtime=0).transpose("level", "lat", "lon").values,
            dtype=np.float64,
        )
    oro_2d = np.asarray(oro_c.isel(member=0, level=0, time=0, dtime=0).values, dtype=np.float64)

    tmp_r = _interp_horizontal(tmp_ll, tmp_c.lat.values, tmp_c.lon.values, lat, lon)
    hgt_r = _interp_horizontal(hgt_ll, hgt_c.lat.values, hgt_c.lon.values, lat, lon)
    oro_r = _interp_horizontal(oro_2d[None, ...], oro_c.lat.values, oro_c.lon.values, lat, lon)[0]

    # 低于地表的气压层不参与垂直插值
    underground = hgt_r < (oro_r[None, ...] - UNDERGROUND_TOLERANCE_M)
    hgt_r = np.where(underground, np.nan, hgt_r)
    tmp_r = np.where(underground, np.nan, tmp_r)

    plugin = ElevationToCAPPIPlugin
    lat0 = float(refl.attrs["site_latitude"])
    lon0 = float(refl.attrs["site_longitude"])
    alt = float(refl.attrs["site_alt_m"])
    elev = np.asarray(refl.attrs["elevation_deg"], dtype=np.float64)
    s = plugin._ground_distance(lat, lon, lat0, lon0)
    rm = plugin.EARTH_RADIUS_M * (4.0 / 3.0)
    beam_msl = np.stack([plugin._beam_height(s, e, rm) + alt for e in elev])

    temp_lev = _vertical_to_targets(hgt_r, tmp_r, beam_msl).astype(np.float32)

    # 与反射率缺测对齐，便于水凝物分类示例
    refl_3d = np.asarray(
        refl.isel(member=0, time=0, dtime=0).transpose("level", "lat", "lon").values,
        dtype=np.float32,
    )
    temp_lev = np.where(np.isfinite(refl_3d), temp_lev, np.nan).astype(np.float32)

    out = refl.copy(data=temp_lev[None, :, None, None])
    out.name = "TMP"
    attrs = dict(refl.attrs)
    attrs["units"] = "degree_C"
    attrs["standard_name"] = "air_temperature"
    attrs["long_name"] = "air_temperature_at_beam_altitude"
    attrs["source"] = "EC pressure-level TMP interpolated to radar beam MSL height"
    attrs["ec_valid_time"] = "2026-05-12T00:00:00Z"
    out.attrs = attrs
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if not RADAR.is_file():
        raise FileNotFoundError(RADAR)

    dem = meb.read_griddata_from_nc(str(DEM)) if DEM.is_file() else None
    print("QC + gridify …")
    qc = PolarRadarQCPlugin(
        drange=DRANGE_KM,
        resolution=RESOLUTION,
        sweep=0,
        grid_fields=("REF", "ZDR_COR", "KDP", "RHO"),
    ).process(str(RADAR), dem=dem)

    products = {
        "REF": qc.volumes["REF"],
        "ZDR_COR": qc.volumes["ZDR_COR"],
        "KDP": qc.volumes["KDP"],
        "RHO": qc.volumes["RHO"],
    }
    for name, vol in products.items():
        path = OUT / f"Z9010_202605120006_{name}_elevation.nc"
        save_meteva_grid_to_netcdf(vol, path)
        print(f"  wrote {path.name} shape={dict(vol.sizes)} finite={int(np.isfinite(vol.values).sum())}")

    print("temperature at beam height …")
    temp = temperature_on_elevation_grid(products["REF"])
    temp_path = OUT / "Z9010_202605120006_TMP_elevation.nc"
    save_meteva_grid_to_netcdf(temp, temp_path)
    print(
        f"  wrote {temp_path.name} finite={int(np.isfinite(temp.values).sum())} "
        f"min/max={float(np.nanmin(temp.values)):.2f}/{float(np.nanmax(temp.values)):.2f}"
    )

    print("CAPPI …")
    cappi = ElevationToCAPPIPlugin(heights=CAPPI_HEIGHTS, reference="msl").process(products["REF"])
    cappi_path = OUT / "Z9010_202605120006_REF_cappi.nc"
    save_meteva_grid_to_netcdf(cappi, cappi_path)
    print(f"  wrote {cappi_path.name} levels={list(map(float, cappi.level.values))} "
          f"finite={int(np.isfinite(cappi.values).sum())}")

    # 冒烟：水凝物分类 + Steiner
    print("smoke hydroclass / steiner …")
    from radar_echo_classification.src import HydroclassSemisupervisedPlugin, SteinerConvStratPlugin

    hydro_out = HydroclassSemisupervisedPlugin().process(
        refl=products["REF"],
        zdr=products["ZDR_COR"],
        kdp=products["KDP"],
        rhv=products["RHO"],
        temp=temp,
    )
    hydro = hydro_out["hydro"]
    hydro_path = OUT / "Z9010_202605120006_hydroclass.nc"
    save_meteva_grid_to_netcdf(hydro, hydro_path)
    uniq = np.unique(hydro.values[np.isfinite(hydro.values)]).astype(int)
    print(f"  wrote {hydro_path.name} finite={int(np.isfinite(hydro.values).sum())} classes={uniq.tolist()}")

    steiner = SteinerConvStratPlugin(work_level=3000.0).process(cappi)
    steiner_path = OUT / "Z9010_202605120006_steiner.nc"
    save_meteva_grid_to_netcdf(steiner, steiner_path)
    print(f"  wrote {steiner_path.name} finite={int(np.isfinite(steiner.values).sum())}")
    print("done →", OUT)


if __name__ == "__main__":
    main()
