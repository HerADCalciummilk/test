# -*- coding: utf-8 -*-
"""极坐标质控：算子单元测试（合成数据）+ 样例体扫端到端冒烟测试。"""
from __future__ import annotations

import meteva_base as meb
import numpy as np
import pytest

from diagnose_nowcast.radar_qpe_retrieval.cli.radar_qpe_retrieval_qc_cli import process as radar_qc_process
from diagnose_nowcast.radar_qpe_retrieval.src.radar_qc import PolarQCResult, PolarRadarQCPlugin, PolarSweep
from diagnose_nowcast.radar_qpe_retrieval.src.utils.standard_data import StandardDataLite
from diagnose_nowcast.radar_qpe_retrieval.test._data import (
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
attenuation_diff_zphi = PolarRadarQCPlugin.attenuation_diff_zphi
zphi_diff_coefficients = PolarRadarQCPlugin.zphi_diff_coefficients
_zphi_ah_pia = PolarRadarQCPlugin._zphi_ah_pia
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


def test_zphi_diff_coefficients_by_band():
    # 与 Py-ART ``_param_attzphi_table`` 一致
    assert zphi_diff_coefficients(2.8e9) == pytest.approx((0.15917, 1.0804))
    assert zphi_diff_coefficients(5.6e9) == pytest.approx((0.3, 1.0804))
    assert zphi_diff_coefficients(9.4e9) == pytest.approx((0.15917, 1.0804))
    assert zphi_diff_coefficients(None) == zphi_diff_coefficients(5.6e9)


def test_attenuation_diff_zphi_physical_properties():
    refl, phidp, range_m, alt = _synthetic_rain()
    zdr = (0.5 + 0.03 * (refl - 20)).astype(np.float32)
    excl = np.zeros(refl.shape, dtype=bool)
    ah, _ = _zphi_ah_pia(refl, phidp, excl, range_m, alt, freq_hz=5.6e9)
    adp, pida, czdr = attenuation_diff_zphi(ah, zdr, excl, range_m, freq_hz=5.6e9)
    assert np.all(adp >= 0) and np.all(pida >= 0)
    # 差分衰减沿径向不减；订正后的 ZDR 不小于原值
    assert np.all(np.diff(pida, axis=1) >= -1e-6)
    assert np.all(czdr >= zdr - 1e-4)
    assert pida.max() > 0.05
    # 比差分衰减由比衰减按幂律换算：A_dp = c * A^d
    c, d = zphi_diff_coefficients(5.6e9)
    assert np.allclose(adp, c * ah ** d, rtol=1e-4, atol=1e-6)
    # 零 ΦDP → 无差分衰减，订正值等于原 ZDR
    ah0, _ = _zphi_ah_pia(refl, np.zeros_like(phidp), excl, range_m, alt, freq_hz=5.6e9)
    _, pida0, czdr0 = attenuation_diff_zphi(ah0, zdr, excl, range_m, freq_hz=5.6e9)
    assert np.allclose(pida0, 0) and np.allclose(czdr0, zdr)
    # 标定偏差先于差分衰减扣除
    _, _, czdr_off = attenuation_diff_zphi(ah, zdr, excl, range_m, freq_hz=5.6e9, zdr_offset_db=0.3)
    assert np.allclose(czdr_off, czdr - 0.3, atol=1e-5)


def test_attenuation_diff_zphi_excluded_gates_are_nan():
    refl, phidp, range_m, alt = _synthetic_rain()
    zdr = np.full(refl.shape, 0.5, dtype=np.float32)
    excl = np.zeros(refl.shape, dtype=bool)
    excl[:, 250:] = True
    ah, _ = _zphi_ah_pia(refl, phidp, excl, range_m, alt, freq_hz=5.6e9)
    adp, pida, czdr = attenuation_diff_zphi(ah, zdr, excl, range_m, freq_hz=5.6e9)
    for arr in (adp, pida, czdr):
        assert np.isnan(arr[:, 250:]).all() and np.isfinite(arr[:, :250]).all()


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
                     "corrected_reflectivity"):
            assert name in s.fields
        # 默认订正后的 Z 覆盖 reflectivity
        np.testing.assert_array_equal(
            s.fields["reflectivity"], s.fields["corrected_reflectivity"]
        )
    # 不覆盖时 reflectivity 保持原值，订正后的 Z 不小于原始 Z
    kept = PolarRadarQCPlugin(
        drange=300, grid_fields=(), despeckle_size=10, replace_refl_with_corrected=False
    ).process(DATA)
    for s in kept.sweeps:
        a = s.fields["corrected_reflectivity"]
        b = s.fields["reflectivity"]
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
    qpe_fields = ("REF", "KDP", "ATT")
    # 未指定 grid_fields 时，默认只输出 QPE 用的场，单层与体扫的键一致
    assert set(result.levels) == set(qpe_fields) == set(result.volumes)
    for name in qpe_fields:
        grid = result.levels[name]
        assert grid.ndim == 6 and int(grid.sizes["level"]) == 1
        assert int(result.volumes[name].sizes["level"]) == len(result.sweeps)
    assert np.isfinite(np.asarray(result.levels["REF"].values)).any()
    # 单层网格就是体扫中指定仰角的那一层
    assert float(result.levels["REF"].level.values[0]) == pytest.approx(
        result.sweeps[0].elevation_deg, abs=0.05
    )


def test_plugin_grid_fields_selects_extra_outputs():
    grid_fields = ("REF", "ZDR", "RHO")
    result = PolarRadarQCPlugin(
        drange=300, despeckle=False, resolution=(500, 500), sweep=0, grid_fields=grid_fields
    ).process(DATA)
    # 只含 grid_fields 中的场；比衰减未列出，不在单层与体扫输出中（但仍在 sweeps 内部计算）
    assert set(result.levels) == set(grid_fields) == set(result.volumes)
    assert "ATT" not in result.volumes
    assert "specific_attenuation" in result.sweeps[0].fields
    # 变量名为产品名，全称写在 standard_name
    zdr = result.volumes["ZDR"]
    assert (zdr.name, zdr.attrs["standard_name"], zdr.attrs["units"]) == (
        "ZDR", "differential_reflectivity", "dB"
    )
    assert result.levels["RHO"].name == "RHO"
    assert result.levels["RHO"].attrs["standard_name"] == "cross_correlation_ratio"
    for name in ("ZDR", "RHO"):
        assert int(result.volumes[name].sizes["level"]) == len(result.sweeps)
        assert result.volumes[name].attrs["frequency"] == pytest.approx(2.87e9)
    # ZDR 与反射率共用质控掩膜：反射率为 NaN 的格点，ZDR 也应为 NaN
    refl_nan = ~np.isfinite(np.asarray(result.levels["REF"].values))
    assert not np.isfinite(np.asarray(result.levels["ZDR"].values)[refl_nan]).any()


@needs_data
def test_grid_fields_accepts_product_names_case_insensitive_and_rejects_unknown():
    plugin = PolarRadarQCPlugin(grid_fields=("ref", "Zdr_Cor"))
    assert plugin.grid_fields == ("REF", "ZDR_COR")
    assert plugin.correct_zdr_attenuation is True
    assert PolarRadarQCPlugin().grid_fields == ("REF", "KDP", "ATT")
    assert PolarRadarQCPlugin().correct_zdr_attenuation is False
    with pytest.raises(ValueError, match="未知产品"):
        PolarRadarQCPlugin(grid_fields=("REF", "reflectivity"))


@needs_data
def test_zdr_attenuation_correction_follows_grid_fields():
    kw = dict(drange=150, despeckle=False, resolution=(200, 200), sweep=0)
    # 产品名 → 极坐标扫描中的场名
    zdr_diff = {
        "ADP": "specific_differential_attenuation",
        "PIDA": "path_integrated_differential_attenuation",
        "ZDR_COR": "corrected_differential_reflectivity",
    }
    cor = zdr_diff["ZDR_COR"]

    # 默认输出（QPE 用的产品）：不计算 ZDR 差分衰减订正
    default = PolarRadarQCPlugin(**kw)
    assert default.correct_zdr_attenuation is False
    assert all(n not in s.fields for s in default.process(DATA).sweeps for n in zdr_diff.values())

    # grid_fields 含任一差分衰减相关产品即触发；原始 ZDR 不变
    plain = PolarRadarQCPlugin(grid_fields=("ZDR",), **kw).process(DATA)
    for product, field_name in zdr_diff.items():
        plugin = PolarRadarQCPlugin(grid_fields=("ZDR", product), **kw)
        assert plugin.correct_zdr_attenuation is True
        result = plugin.process(DATA)
        assert product in result.volumes and int(result.volumes[product].sizes["level"]) == len(result.sweeps)
        for s, s0 in zip(result.sweeps, plain.sweeps):
            assert field_name in s.fields
            assert np.array_equal(s.fields["differential_reflectivity"], s0.fields["differential_reflectivity"],
                                  equal_nan=True)

    # 订正后 ZDR 不小于原 ZDR（有效库点），标定偏差被扣除
    on = PolarRadarQCPlugin(grid_fields=("ZDR_COR",), **kw).process(DATA)
    off = PolarRadarQCPlugin(grid_fields=("ZDR_COR",), zdr_offset_db=0.2, **kw).process(DATA)
    for s, s0, so in zip(on.sweeps, plain.sweeps, off.sweeps):
        ok = np.isfinite(s.fields[cor])
        assert ok.any()
        assert np.all(s.fields[cor][ok] >= s0.fields["differential_reflectivity"][ok] - 1e-4)
        assert np.allclose(so.fields[cor][ok], s.fields[cor][ok] - 0.2, atol=1e-4)
        # 订正 ZDR 与反射率共用质控掩膜
        assert not np.isfinite(s.fields[cor][~np.isfinite(s.fields["reflectivity"])]).any()

    # 不要求 Z 的衰减订正时，ZDR 订正独立工作
    z_off = PolarRadarQCPlugin(grid_fields=("ZDR_COR",), use_attenuation_correction=False, **kw).process(DATA)
    assert "specific_attenuation" not in z_off.sweeps[0].fields
    assert cor in z_off.sweeps[0].fields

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
