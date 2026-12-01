# -*- coding: utf-8 -*-
"""极坐标质控：算子单元测试（合成数据）+ 样例体扫端到端冒烟测试。"""
from __future__ import annotations

import meteva_base as meb
import numpy as np
import pytest

from radar_qpe_retrieval.cli.radar_qpe_retrieval_qc_cli import process as radar_qc_process
from radar_qpe_retrieval.src.radar_qc import PolarQCResult, PolarRadarQCPlugin, PolarSweep
from radar_qpe_retrieval.src.utils.standard_data import StandardDataLite
from radar_qpe_retrieval.test._data import (
    DEM_FILE as DEM,
    RADAR_FILE as DATA,
    needs_radar,
    needs_radar_and_dem,
)

# 质控算子是 PolarRadarQCPlugin 的静态方法，这里取别名便于单元测试直接调用。
texture_along_ray = PolarRadarQCPlugin.texture_along_ray
despeckle_mask = PolarRadarQCPlugin.despeckle_mask
zphi_coefficients = PolarRadarQCPlugin.zphi_coefficients
attenuation_zphi = PolarRadarQCPlugin.attenuation_zphi
dem_grid_to_arrays = PolarRadarQCPlugin.dem_grid_to_arrays
compute_beam_blockage_mask = PolarRadarQCPlugin.compute_beam_blockage_mask


needs_data = needs_radar


# ---------------------------------------------------------------------------
# 算子单元测试（合成数据，不依赖样例文件）
# ---------------------------------------------------------------------------


def test_texture_along_ray_ignores_nan_and_fills_edges():
    x = np.array([[1.0, 2.0, 3.0, np.nan, 5.0, 6.0, 7.0, 8.0, 9.0]], dtype=np.float32)
    tex = texture_along_ray(x, 3)
    assert tex.shape == x.shape
    # 窗 [2,3,nan] 只用有效点 → 标准差 0.5，不被缺测库拉高
    assert tex[0, 2] == pytest.approx(0.5, abs=1e-6)
    # 边缘沿用最近完整窗
    assert tex[0, 0] == tex[0, 1]
    assert tex[0, -1] == tex[0, -2]
    # 窗内全缺测 → NaN
    all_nan = texture_along_ray(np.full((1, 9), np.nan, dtype=np.float32), 3)
    assert np.isnan(all_nan).all()


def test_texture_even_window_rounds_up_to_odd():
    x = np.random.default_rng(0).normal(size=(4, 50)).astype(np.float32)
    assert np.allclose(texture_along_ray(x, 6), texture_along_ray(x, 7), equal_nan=True)


def test_despeckle_removes_small_objects_and_keeps_large():
    valid = np.zeros((40, 40), dtype=bool)
    valid[5:9, 5:9] = True  # 16 库，保留
    valid[20:22, 20:22] = True  # 4 库，斑点
    valid[30, 30] = True  # 1 库，斑点
    speckle = despeckle_mask(valid, size=10)
    assert not speckle[5:9, 5:9].any()
    assert speckle[20:22, 20:22].all()
    assert speckle[30, 30]


def test_despeckle_merges_objects_across_azimuth_seam():
    valid = np.zeros((360, 30), dtype=bool)
    valid[:4, 10:14] = True  # 16 库
    valid[-4:, 10:14] = True  # 与上块跨 0°/360° 相连，合并后 32 库
    az = np.arange(360, dtype=float)
    # 单块 16 库 < 20，不合并会被当斑点；跨边界合并后 32 库应保留
    assert not despeckle_mask(valid, size=20, azimuth=az).any()
    # 不告知方位（不处理周期边界）时两块各自 16 库，均被当作斑点
    no_seam = despeckle_mask(valid, size=20, azimuth=None)
    assert no_seam[:4, 10:14].all() and no_seam[-4:, 10:14].all()


def test_zphi_coefficients_by_band():
    assert zphi_coefficients(2.8e9)[0] == pytest.approx(0.02)
    assert zphi_coefficients(5.6e9)[0] == pytest.approx(0.08)
    assert zphi_coefficients(9.4e9)[0] == pytest.approx(0.31916)
    assert zphi_coefficients(None) == zphi_coefficients(5.6e9)


def _synthetic_rain(nrays=30, ngates=300):
    rg = np.arange(ngates)[None, :]
    refl = np.repeat(25 + 15 * np.exp(-((rg - 120) / 50.0) ** 2), nrays, axis=0)
    phidp = np.cumsum(np.clip(refl - 15, 0, None) * 0.004, axis=1)
    range_m = (np.arange(ngates) + 1.0) * 250.0
    alt = np.repeat((100.0 + range_m * np.sin(np.deg2rad(0.5)))[None, :], nrays, axis=0)
    return refl.astype(np.float32), phidp.astype(np.float32), range_m, alt


def test_attenuation_zphi_physical_properties():
    refl, phidp, range_m, alt = _synthetic_rain()
    excl = np.zeros(refl.shape, dtype=bool)
    a, pia, cz = attenuation_zphi(refl, phidp, excl, range_m, alt, freq_hz=5.6e9)
    assert np.all(a >= 0) and np.all(pia >= 0)
    # PIA 沿径向不减；订正后不小于原值
    assert np.all(np.diff(pia, axis=1) >= -1e-6)
    assert np.all(cz >= refl - 1e-4)
    assert pia.max() > 0.1  # 强降水段确有衰减订正
    # 零 ΦDP → 无衰减
    a0, pia0, cz0 = attenuation_zphi(refl, np.zeros_like(phidp), excl, range_m, alt, freq_hz=5.6e9)
    assert np.allclose(pia0, 0) and np.allclose(cz0, refl)


def test_attenuation_zphi_excluded_gates_are_nan_and_dont_affect_others():
    refl, phidp, range_m, alt = _synthetic_rain()
    excl = np.zeros(refl.shape, dtype=bool)
    excl[:, 250:] = True
    a, pia, cz = attenuation_zphi(refl, phidp, excl, range_m, alt, freq_hz=5.6e9)
    assert np.isnan(a[:, 250:]).all() and np.isnan(cz[:, 250:]).all()
    assert np.isfinite(cz[:, :250]).all()


# ---------------------------------------------------------------------------
# 样例体扫
# ---------------------------------------------------------------------------


@needs_data
def test_process_sweeps_consistent_geometry():
    n_ref_tilts = len(StandardDataLite(str(DATA)).available_tilt("REF"))
    sweeps = PolarRadarQCPlugin(drange=230, grid_fields=()).process(DATA).sweeps
    assert len(sweeps) == n_ref_tilts
    for s in sweeps:
        assert isinstance(s, PolarSweep)
        for arr in s.fields.values():
            assert arr.shape == s.shape and arr.dtype == np.float32
        assert s.gate_lon.shape == s.shape == s.gate_alt_m.shape
        assert s.azimuth.size == s.shape[0] and s.range_m.size == s.shape[1]
        assert {"reflectivity", "differential_phase", "specific_differential_phase"} <= set(s.fields)


@needs_data
def test_polar_qc_plugin_masks_and_reduces_valid_gates():
    # 质控前的反射率：直接用解析器读，与插件内部读入互相独立
    radar = StandardDataLite(str(DATA))
    raw_refl = [
        radar.get_array(
            tilt=t, drange=300, dtype="REF", fill_value=np.nan, out_dtype=np.float32
        )
        for t in radar.available_tilt("REF")
    ]
    plugin = PolarRadarQCPlugin(drange=300, grid_fields=(), despeckle_size=10)
    result = plugin.process(DATA)
    assert len(result.sweeps) == len(result.excluded) == len(raw_refl)
    for raw, s, ex in zip(raw_refl, result.sweeps, result.excluded):
        assert ex.shape == s.shape and ex.dtype == bool
        assert ex.any()
        # 质控掩膜写回：剔除处为 NaN，保留的库点数只减不增
        assert np.isnan(s.fields["reflectivity"][ex]).all()
        assert np.isfinite(s.fields["reflectivity"]).sum() <= np.isfinite(raw).sum()
        for name in ("specific_attenuation", "path_integrated_attenuation",
                     "corrected_reflectivity", "reflectivity_uncorrected"):
            assert name in s.fields
        # 订正后的 Z 不小于原始 Z
        a = s.fields["reflectivity"]
        b = s.fields["reflectivity_uncorrected"]
        ok = np.isfinite(a) & np.isfinite(b)
        assert np.all(a[ok] >= b[ok] - 1e-4)
    assert np.isfinite(
        np.concatenate([s.fields["specific_attenuation"].ravel() for s in result.sweeps])
    ).any()


@needs_data
def test_each_qc_ring_only_excludes_more():

    def n_excluded(**kw):
        res = PolarRadarQCPlugin(
            drange=300, grid_fields=(), use_attenuation_correction=False, despeckle=False, **kw
        ).process(DATA)
        return sum(int(e.sum()) for e in res.excluded)

    n_thresh = n_excluded(use_zdr=False, use_phidp_texture=False, use_kdp_texture=False)
    n_zdr = n_excluded(use_zdr=True, use_phidp_texture=False, use_kdp_texture=False)
    n_tex = n_excluded(use_zdr=True, use_phidp_texture=True, use_kdp_texture=True)
    assert n_thresh <= n_zdr <= n_tex
    assert n_tex > n_thresh


@needs_data
def test_radar_qc_process_shapes():
    out = radar_qc_process(
        input_path=str(DATA), radius=300, resolution=(1000, 1000), sweep=0
    )
    refl0, kdp0, att0 = out["refl"], out["kdp"], out["att"]
    assert refl0.ndim == 6 and kdp0.ndim == 6
    assert att0 is not None and att0.ndim == 6
    assert refl0.sizes["lat"] == 1000 and refl0.sizes["lon"] == 1000
    assert float(refl0.level.values[0]) == pytest.approx(out["sweeps"][0].elevation_deg, abs=0.05)
    assert np.isfinite(np.asarray(refl0.values)).any()
    assert np.isfinite(np.asarray(att0.values)).any()
    assert out["excluded"][0].any() and (~out["excluded"][0]).any()


@needs_data
def test_plugin_process_returns_qpe_grids():
    result = PolarRadarQCPlugin(
        drange=300, despeckle=False, resolution=(500, 500), sweep=0
    ).process(DATA)
    assert isinstance(result, PolarQCResult)
    for grid in (result.refl, result.kdp, result.att):
        assert grid is not None and grid.ndim == 6
    assert np.isfinite(np.asarray(result.refl.values)).any()
    assert int(result.volumes["reflectivity"].sizes["level"]) == len(result.sweeps)


@needs_radar_and_dem
def test_beam_blockage_with_dem_excludes_gates():
    dem = meb.read_griddata_from_nc(str(DEM))
    hgt, lat, lon = dem_grid_to_arrays(dem)
    assert hgt.ndim == 2
    assert lat.size >= 2 and lon.size >= 2

    kw = dict(
        drange=300,
        grid_fields=(),
        use_phidp_texture=False,
        use_kdp_texture=False,
        use_zdr=False,
        use_attenuation_correction=False,
        despeckle=False,
    )
    base = PolarRadarQCPlugin(**kw).process(DATA)
    with_bb = PolarRadarQCPlugin(**kw).process(DATA, dem=dem)
    n_base = sum(int(e.sum()) for e in base.excluded)
    n_bb = sum(int(e.sum()) for e in with_bb.excluded)
    assert n_bb >= n_base

    s0 = base.sweeps[0]  # 几何（经纬度、海拔、距离）与是否质控无关
    blocked = compute_beam_blockage_mask(s0, hgt, lat, lon)
    assert blocked.shape == s0.shape and blocked.dtype == bool
    # 近站盲区修复后，最低仰角不应被整层误判为遮挡
    assert blocked.mean() < 0.95
