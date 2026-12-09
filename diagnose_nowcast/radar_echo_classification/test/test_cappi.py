#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ElevationToCAPPIPlugin 单元测试：合成仰角体扫，校核高度插值与边界处理。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import xarray as xr

from diagnose_nowcast.radar_echo_classification.cli import save_echo_class_grid_to_netcdf
from diagnose_nowcast.radar_echo_classification.src import ElevationToCAPPIPlugin, SteinerConvStratPlugin

# 几何函数已收进插件类内部，测试里直接引用以构造合成体扫。
_beam_height = ElevationToCAPPIPlugin._beam_height
_ground_distance = ElevationToCAPPIPlugin._ground_distance

LAT0, LON0, ALT0 = 30.0, 110.0, 100.0
ELEV = [0.5, 1.5, 2.5, 3.5, 4.5, 6.0, 10.0]
RM = 6371000.0 * 4.0 / 3.0


def _volume(profile=None, elev=ELEV, step=0.02, half=1.0):
    lat = np.arange(LAT0 - half, LAT0 + half + 1e-9, step)
    lon = np.arange(LON0 - half, LON0 + half + 1e-9, step)
    s = _ground_distance(lat, lon, LAT0, LON0)
    layers = []
    for e in elev:
        h = _beam_height(s, e, RM) + ALT0
        layers.append(np.full(s.shape, 20.0) if profile is None else profile(h))
    data = np.stack(layers).astype(np.float32)[None, :, None, None]
    vol = xr.DataArray(
        data,
        dims=("member", "level", "time", "dtime", "lat", "lon"),
        coords={
            "member": ["m0"],
            "level": np.asarray(elev, dtype=np.float32),
            "time": [np.datetime64("2024-01-01T00:00:00")],
            "dtime": [0],
            "lat": lat,
            "lon": lon,
        },
        name="reflectivity",
    )
    vol.attrs.update(
        {
            "level_type": "elevation",
            "level_coordinate": "elevation_deg",
            "elevation_deg": list(elev),
            "site_latitude": LAT0,
            "site_longitude": LON0,
            "site_alt_m": ALT0,
        }
    )
    return vol


def test_linear_profile_is_recovered_exactly():
    # dBZ 随高度线性变化：高度方向线性插值应还原原剖面。
    vol = _volume(lambda h: 50.0 - 0.004 * h)
    out = ElevationToCAPPIPlugin(heights=(1000.0, 2000.0, 3000.0)).process(vol)
    assert dict(out.sizes) == {"member": 1, "level": 3, "time": 1, "dtime": 1, "lat": vol.lat.size, "lon": vol.lon.size}
    assert list(out.level.values) == [1000.0, 2000.0, 3000.0]
    for j, h in enumerate((1000.0, 2000.0, 3000.0)):
        v = out.values[0, j, 0, 0]
        ok = np.isfinite(v)
        assert ok.mean() > 0.2
        np.testing.assert_allclose(v[ok], 50.0 - 0.004 * h, atol=0.02)


def test_attrs_and_level_semantics():
    vol = _volume()
    out = ElevationToCAPPIPlugin(heights=(3000.0, 1000.0)).process(vol)
    assert list(out.level.values) == [1000.0, 3000.0]  # 升序
    assert out.attrs["level_type"] == "height"
    assert out.attrs["level_coordinate"] == "height_m"
    assert out.attrs["height_reference"] == "msl"
    assert "elevation_deg" not in out.attrs
    assert out.attrs["source_elevation_deg"] == ELEV
    assert out.attrs["site_latitude"] == LAT0


def test_equals_sweep_at_its_own_beam_height_and_nan_outside_coverage():
    vol = _volume(lambda h: 0.001 * h)
    s = _ground_distance(vol.lat.values, vol.lon.values, LAT0, LON0)
    i, j = 10, 25
    k = 3
    hk = float(_beam_height(s[i, j], ELEV[k], RM) + ALT0)
    out = ElevationToCAPPIPlugin(heights=(hk, 50.0, 90000.0)).process(vol)
    assert list(out.level.values[[0, 2]]) == [50.0, 90000.0]  # 升序：50 m、hk、90 km
    assert out.level.values[1] == pytest.approx(hk, abs=0.01)
    np.testing.assert_allclose(out.values[0, 1, 0, 0, i, j], vol.values[0, k, 0, 0, i, j], atol=0.05)
    # 50 m 低于所有波束、90 km 高于所有波束：全部缺测
    assert np.isnan(out.values[0, 0]).all()
    assert np.isnan(out.values[0, 2]).all()


def test_nan_in_neighbour_sweep_gives_nan():
    vol = _volume(lambda h: 0.001 * h)
    vol.values[0, 3] = np.nan
    s = _ground_distance(vol.lat.values, vol.lon.values, LAT0, LON0)
    i, j = 10, 25
    h2 = float(_beam_height(s[i, j], ELEV[2], RM) + ALT0)
    h4 = float(_beam_height(s[i, j], ELEV[4], RM) + ALT0)
    mid = (h2 + h4) / 2.0  # 落在第 2、3 层或第 3、4 层之间，都涉及缺测的第 3 层
    out = ElevationToCAPPIPlugin(heights=(mid,)).process(vol)
    assert np.isnan(out.values[0, 0, 0, 0, i, j])


def test_reference_site_shifts_heights_by_site_altitude():
    vol = _volume(lambda h: 0.001 * h)
    a = ElevationToCAPPIPlugin(heights=(3000.0,), reference="msl").process(vol)
    b = ElevationToCAPPIPlugin(heights=(3000.0 - ALT0,), reference="site").process(vol)
    np.testing.assert_allclose(np.nan_to_num(a.values, nan=-1), np.nan_to_num(b.values, nan=-1), atol=1e-3)
    assert b.attrs["height_reference"] == "above_site"


def test_uses_level_when_marked_as_elevation():
    vol = _volume(lambda h: 0.001 * h)
    vol.attrs.pop("elevation_deg")
    with pytest.raises(ValueError, match="仰角"):
        ElevationToCAPPIPlugin().process(vol)
    vol["level"].attrs["units"] = "degrees"
    out = ElevationToCAPPIPlugin(heights=(3000.0,)).process(vol)
    assert np.isfinite(out.values).any()


def test_missing_site_attrs_raise():
    vol = _volume()
    vol.attrs.pop("site_latitude")
    with pytest.raises(ValueError, match="site_latitude"):
        ElevationToCAPPIPlugin().process(vol)


def test_missing_site_alt_warns_for_msl():
    vol = _volume()
    vol.attrs.pop("site_alt_m")
    with pytest.warns(UserWarning, match="site_alt_m"):
        ElevationToCAPPIPlugin(heights=(3000.0,)).process(vol)


def test_length_mismatch_of_elevation_attr_raises():
    vol = _volume()
    vol.attrs["elevation_deg"] = ELEV[:-1]
    with pytest.raises(ValueError, match="不一致"):
        ElevationToCAPPIPlugin().process(vol)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"heights": ()},
        {"heights": (1000.0, 1000.0)},
        {"heights": (float("nan"),)},
        {"earth_radius_factor": 0.0},
        {"reference": "agl"},
    ],
)
def test_invalid_constructor_args(kwargs):
    with pytest.raises(ValueError):
        ElevationToCAPPIPlugin(**kwargs)


def test_output_feeds_steiner_with_height_work_level():
    # 转换后的体扫可直接送入 Steiner，work_level 为高度（米）。
    vol = _volume(lambda h: 15.0 + 25.0 * np.exp(-(((h - 3000.0) / 4000.0) ** 2)))
    cappi = ElevationToCAPPIPlugin(heights=(1000.0, 2000.0, 3000.0, 4000.0)).process(vol)
    res = SteinerConvStratPlugin(work_level=3000.0).process(cappi)
    assert res.shape[1] == 1
    assert res.attrs["standard_name"]


def test_default_heights_and_none_heights_equal():
    assert np.array_equal(ElevationToCAPPIPlugin().heights, ElevationToCAPPIPlugin(heights=None).heights)
    assert ElevationToCAPPIPlugin().heights[0] == 500.0 and ElevationToCAPPIPlugin().heights[-1] == 10000.0


# ---------------------------------------------------------------- CLI


def _write_volume_nc(tmp_path: Path, profile=None) -> Path:
    """把合成仰角体写到临时 NetCDF，供 CLI 经 ``meb.read_griddata_from_nc`` 读入。"""
    path = tmp_path / "elev_volume.nc"
    save_echo_class_grid_to_netcdf(_volume(profile), path)
    return path


def test_cli_matches_plugin_and_writes_netcdf(tmp_path):
    """CLI 结果应与插件一致；写出的 NetCDF 读回后数值与属性不变。"""
    import meteva_base as meb

    from diagnose_nowcast.radar_echo_classification.cli.elevation_to_cappi_cli import process

    path = _write_volume_nc(tmp_path)
    out_path = tmp_path / "cappi_cli.nc"
    result = process(str(path), heights=[1000.0, 3000.0, 5000.0], output_path=str(out_path))

    expected = ElevationToCAPPIPlugin(heights=[1000.0, 3000.0, 5000.0]).process(meb.read_griddata_from_nc(str(path)))
    np.testing.assert_array_equal(result.values, expected.values)
    assert out_path.is_file()

    back = meb.read_griddata_from_nc(str(out_path))
    np.testing.assert_allclose(back.level.values, [1000.0, 3000.0, 5000.0])
    np.testing.assert_allclose(back.values, expected.values, equal_nan=True)
    assert back.attrs["level_type"] == "height"
    assert back.attrs["site_latitude"] == pytest.approx(expected.attrs["site_latitude"])


def test_cli_heights_accepts_comma_string_and_default(tmp_path):
    """命令行 heights=1000,2000 以字符串到达 process 时也能解析；不传时用默认高度。"""
    from diagnose_nowcast.radar_echo_classification.cli.elevation_to_cappi_cli import process

    path = _write_volume_nc(tmp_path)
    res = process(str(path), heights="2000,4000")
    np.testing.assert_allclose(res.level.values, [2000.0, 4000.0])
    res = process(str(path))
    assert res.sizes["level"] == len(ElevationToCAPPIPlugin.DEFAULT_HEIGHTS)


def test_cli_output_feeds_steiner(tmp_path):
    """CLI 写出的等高面文件可直接作为 Steiner 输入。"""
    import meteva_base as meb

    from diagnose_nowcast.radar_echo_classification.cli.elevation_to_cappi_cli import process

    path = _write_volume_nc(
        tmp_path,
        profile=lambda h: 15.0 + 25.0 * np.exp(-(((h - 3000.0) / 4000.0) ** 2)),
    )
    out_path = tmp_path / "cappi_cli.nc"
    process(str(path), heights=[2000.0, 3000.0, 4000.0], output_path=str(out_path))
    cappi = meb.read_griddata_from_nc(str(out_path))
    res = SteinerConvStratPlugin(work_level=3000.0).process(cappi)
    assert res.shape[1] == 1
