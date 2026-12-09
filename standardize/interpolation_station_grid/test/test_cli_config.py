# -*- coding: utf-8 -*-
"""CLI 合参约定：签名预设 / conf.ini 键名 / 输入 config 覆盖 / 校验报错。"""
from __future__ import annotations

import configparser
import inspect
import typing
from pathlib import Path

import pytest

import cli.interpolation_station_grid_cli as cli_mod
from ancillary.utils.merge_params import collect_merged_params

PKG = Path(cli_mod.__file__).resolve().parents[1]
CLI_FILE = cli_mod.__file__
process = cli_mod.process
RAW = process.__wrapped__


def _merged(external=None, config=None):
    sig = inspect.signature(RAW)
    presets = {n: p.default for n, p in sig.parameters.items() if p.default is not p.empty}
    ann = typing.get_type_hints(RAW)
    ext = dict(external or {})
    if config is not None:
        ext["config"] = config
    return collect_merged_params(
        ext,
        anchor_file=CLI_FILE,
        presets=presets,
        annotations=ann,
        param_names=list(sig.parameters),
    )


def test_ini_keys_match_process_params_and_are_unique() -> None:
    parser = configparser.ConfigParser()
    parser.read(PKG / "resource" / "conf.ini", encoding="utf-8")
    params = set(inspect.signature(RAW).parameters) - {"config"}
    keys = [k for s in parser.sections() for k in parser[s]]
    assert len(keys) == len(set(keys)), "conf.ini 中键名重复"
    assert set(keys) <= params, "conf.ini 中有不属于 process 形参的键: %s" % (set(keys) - params)


def test_defaults_from_ini_and_signature() -> None:
    got = _merged()
    assert got["method"] == "idw"
    assert got["reprocess"] is False
    assert got["outer_value"] is None
    assert got["effect_r"] == 1000
    # near_num 为各方法共用；留空 → 由插件按方法取默认（idw 8 / kriging 20 / cressman 100）
    assert got["near_num"] is None
    assert got["gaussian"] is False
    assert got["r_list"] is None
    assert got["sta"] is None


def test_explicit_string_values_are_cast() -> None:
    got = _merged({"reprocess": "true", "effect_r": "500", "gaussian": "true"})
    assert got["reprocess"] is True
    assert got["effect_r"] == 500
    assert got["gaussian"] is True


def test_input_config_overrides_default_ini(tmp_path: Path) -> None:
    alt = tmp_path / "alt.ini"
    alt.write_text("[idw]\ngaussian=true\n[shared]\nnear_num=5\n", encoding="utf-8")
    got = _merged(config=str(alt))
    assert got["gaussian"] is True
    assert got["near_num"] == 5
    # 显式传入压过输入配置
    over = _merged({"near_num": "3"}, config=str(alt))
    assert over["near_num"] == 3


def test_invalid_methods_rejected() -> None:
    for bad in ("idw_delta", "total", "unknown"):
        with pytest.raises(ValueError, match="method"):
            process(method=bad, sta="resource/obs_gust_d24.csv", background="resource/bg_fcst_idw.nc")


def test_missing_sta_and_grid_background() -> None:
    with pytest.raises(ValueError, match="sta"):
        process(grid="resource/target_grid.nc")
    with pytest.raises(ValueError, match="grid 或 background"):
        process(sta="resource/obs_gust_d24.csv")


def test_reprocess_requires_background() -> None:
    with pytest.raises(ValueError, match="background"):
        process(sta="resource/obs_gust_d24.csv", grid="resource/target_grid.nc", reprocess=True)


def test_process_writes_output(tmp_path: Path) -> None:
    out = tmp_path / "out.nc"
    result = process(
        method="idw",
        sta="resource/obs_gust_d24.csv",
        grid="resource/target_grid.nc",
        output=str(out),
    )
    assert result is not None
    assert out.is_file()


# ---------------------------------------------------------------------------
# 完整性：半径小数、Cressman 高级参数、默认值与插件一致、ini 与形参一一对应
# ---------------------------------------------------------------------------
_CRESSMAN_ADV = (
    "rain_limit",
    "num_limit",
    "smooth",
    "power_param",
    "r_km_scale",
    "innov_gain",
    "residual_passes",
    "residual_degree_polish",
    "residual_polish_rounds",
    "degree_blend",
    "station_anchor_radius",
    "station_anchor_strength",
)


def test_every_process_param_has_ini_key() -> None:
    """形参 ↔ conf.ini 键名双向一一对应（config 例外）。"""
    parser = configparser.ConfigParser()
    parser.read(PKG / "resource" / "conf.ini", encoding="utf-8")
    keys = {k for s in parser.sections() for k in parser[s]}
    params = set(inspect.signature(RAW).parameters) - {"config"}
    assert params <= keys, "conf.ini 缺少键: %s" % sorted(params - keys)


def test_radius_params_accept_decimal_strings() -> None:
    got = _merged({"half_r": "12.5", "effect_r": "300.5"})
    assert got["half_r"] == 12.5
    assert got["effect_r"] == 300.5


def test_cressman_advanced_defaults_match_plugin() -> None:
    """CLI 里 Cressman 高级参数的预设值必须与 InterpSgCressman 构造默认值一致，避免漂移。"""
    from standardize.interpolation_station_grid.src.interp_sg_cressman_plugin import InterpSgCressman

    cli_params = inspect.signature(RAW).parameters
    plugin_params = inspect.signature(InterpSgCressman.__init__).parameters
    for name in _CRESSMAN_ADV:
        assert cli_params[name].default == plugin_params[name].default, name
    # near_num 留空（None）→ 子插件各自默认；统一入口 InterpSg 的 nearNum 同样默认 None
    assert cli_params["near_num"].default is None


def test_cli_params_align_with_interp_sg_facade() -> None:
    """CLI 形参（除 IO / 合参类）必须是 InterpSg 形参的蛇形写法，且预设一致。"""
    from standardize.interpolation_station_grid.src.interp_sg_plugin import InterpSg

    camel = {"effectR": "effect_r", "nearNum": "near_num", "halfR": "half_r"}
    facade = {
        camel.get(n, n): p.default
        for n, p in inspect.signature(InterpSg.__init__).parameters.items()
        if n not in ("self", "method")
    }
    io_params = {
        "method", "sta", "grid", "background", "sta_type", "grid_type", "background_type",
        "output", "output_type", "config",
    }
    cli_params = {
        n: p.default
        for n, p in inspect.signature(RAW).parameters.items()
        if n not in io_params
    }
    assert set(cli_params) == set(facade), (set(cli_params) ^ set(facade))
    for name, default in cli_params.items():
        if name == "gaussian":  # 门面为 None（按 False），CLI 写成 False
            assert default is False
            continue
        assert default == facade[name], name


@pytest.mark.parametrize("method, expected_near", [("idw", None), ("kriging", None), ("cressman", None)])
def test_near_num_none_forwarded_for_method_default(monkeypatch, method, expected_near) -> None:
    """near_num 留空时三种方法都把 nearNum=None 交给插件，由插件取各自默认。"""
    import standardize.interpolation_station_grid.src.interp_sg_plugin as interp_sg_plugin

    seen = {}

    class _Spy(interp_sg_plugin.InterpSg):
        def __init__(self, **kw):
            seen.update(kw)

        def process(self, sta, grid=None, background=None):
            return "result"

    monkeypatch.setattr(interp_sg_plugin, "InterpSg", _Spy)
    process(method=method, sta="resource/obs_gust_d24.csv", grid="resource/target_grid.nc")
    assert seen["nearNum"] is expected_near


def test_cressman_advanced_params_are_cast_from_strings() -> None:
    got = _merged(
        {
            "degree_blend": "1.0",
            "rain_limit": "0.01",
            "residual_passes": "2",
            "residual_degree_polish": "false",
        }
    )
    assert got["degree_blend"] == 1.0
    assert got["rain_limit"] == 0.01
    assert got["residual_passes"] == 2
    assert got["residual_degree_polish"] is False


def test_cressman_advanced_params_forwarded_to_interp_sg(monkeypatch) -> None:
    """CLI 把全部 Cressman 参数原样转给 InterpSg（不真正插值，只截获构造参数）。"""
    import standardize.interpolation_station_grid.src.interp_sg_plugin as interp_sg_plugin

    seen = {}

    class _Spy(interp_sg_plugin.InterpSg):
        def __init__(self, **kw):
            seen.update(kw)

        def process(self, sta, grid=None, background=None):
            return "result"

    monkeypatch.setattr(interp_sg_plugin, "InterpSg", _Spy)
    process(
        method="cressman",
        sta="resource/obs_gust_d24.csv",
        background="resource/bg_fcst_idw.nc",
        reprocess=True,
        r_list="1.0,0.8,0.6,0.4",
        near_num=50,
        rain_limit=0.01,
        num_limit=2.0,
        smooth=0.002,
        power_param=1.5,
        r_km_scale=1.2,
        innov_gain=0.9,
        residual_passes=1,
        residual_degree_polish=False,
        residual_polish_rounds=2,
        degree_blend=1.0,
        station_anchor_radius=0.5,
        station_anchor_strength=0.3,
    )
    assert seen["method"] == "cressman"
    assert seen["reprocess"] is True
    assert seen["r_list"] == [1.0, 0.8, 0.6, 0.4]
    assert seen["nearNum"] == 50
    expected = {
        "rain_limit": 0.01,
        "num_limit": 2.0,
        "smooth": 0.002,
        "power_param": 1.5,
        "r_km_scale": 1.2,
        "innov_gain": 0.9,
        "residual_passes": 1,
        "residual_degree_polish": False,
        "residual_polish_rounds": 2,
        "degree_blend": 1.0,
        "station_anchor_radius": 0.5,
        "station_anchor_strength": 0.3,
    }
    for key, value in expected.items():
        assert seen[key] == value, key


def test_decimal_radius_forwarded_without_truncation(monkeypatch) -> None:
    import standardize.interpolation_station_grid.src.interp_sg_plugin as interp_sg_plugin

    seen = {}

    class _Spy(interp_sg_plugin.InterpSg):
        def __init__(self, **kw):
            seen.update(kw)

        def process(self, sta, grid=None, background=None):
            return "result"

    monkeypatch.setattr(interp_sg_plugin, "InterpSg", _Spy)
    process(
        method="gaussian",
        sta="resource/obs_gust_d24.csv",
        grid="resource/target_grid.nc",
        half_r=12.5,
    )
    assert seen["halfR"] == 12.5


@pytest.mark.parametrize(
    "key, value, match",
    [
        ("degree_blend", 1.5, "degree_blend"),
        ("degree_blend", -0.1, "degree_blend"),
        ("power_param", 0.0, "power_param"),
        ("r_km_scale", 0.0, "r_km_scale"),
        ("station_anchor_radius", 0.0, "station_anchor_radius"),
        ("smooth", -1.0, "smooth"),
        ("residual_passes", -1, "residual_passes"),
    ],
)
def test_cressman_advanced_values_validated(key, value, match) -> None:
    with pytest.raises(ValueError, match=match):
        process(
            method="cressman",
            sta="resource/obs_gust_d24.csv",
            background="resource/bg_fcst_idw.nc",
            reprocess=True,
            **{key: value},
        )
