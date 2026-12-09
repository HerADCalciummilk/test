# -*- coding: utf-8 -*-
"""CLI 参数合并（@merge_params 四级优先级）与必填项校验。"""
from __future__ import annotations

import configparser
import inspect
from pathlib import Path

import pytest

from cli.fy4b_argi_l1_decoder_cli import process

_ROOT = Path(__file__).resolve().parents[1]


def _recorder(returned):
    """替身插件：记录构造参数与 process 调用参数，不做任何解码。"""

    class _Plugin:
        init_kwargs = None
        process_args = None

        def __init__(self, **kwargs):
            type(self).init_kwargs = kwargs

        def process(self, *args):
            type(self).process_args = args
            return returned

    return _Plugin


def test_signature_presets_are_method_defaults() -> None:
    params = inspect.signature(process).parameters
    assert params["module"].default == "batch"
    assert params["resolution"].default == 0.04
    assert params["lat_min"].default == -60.0
    assert params["lat_max"].default == 60.0
    assert params["lon_half_width"].default == 75.0
    assert params["channels"].default == "1-15"
    assert params["resampling"].default == "bilinear"
    assert params["centers"].default == "1050E,1330E"
    assert params["overwrite"].default is False
    assert params["recursive"].default is False
    # 路径与时间没有预设，必须由参数或 conf.ini 给出
    for name in ("input_root", "output_root", "start_time", "end_time", "input_hdf", "output_dir"):
        assert params[name].default is None


def test_conf_ini_keys_are_process_params() -> None:
    parser = configparser.ConfigParser()
    parser.read(_ROOT / "resource" / "conf.ini", encoding="utf-8")
    keys = {key for section in parser.sections() for key, _ in parser.items(section)}
    assert keys <= set(inspect.signature(process).parameters)


def test_invalid_module() -> None:
    with pytest.raises(ValueError, match="module"):
        process(module="unknown")


def test_batch_requires_paths_and_times() -> None:
    with pytest.raises(ValueError, match="input_root"):
        process(module="batch", output_root="out", start_time="2023010406", end_time="2023010423")
    with pytest.raises(ValueError, match="output_root"):
        process(module="batch", input_root="in", start_time="2023010406", end_time="2023010423")
    with pytest.raises(ValueError, match="start_time"):
        process(module="batch", input_root="in", output_root="out", end_time="2023010423")


def test_single_requires_input_hdf() -> None:
    with pytest.raises(ValueError, match="input_hdf"):
        process(module="single", output_dir="out")


def test_batch_priority_explicit_over_ini_over_default(tmp_path, monkeypatch) -> None:
    import diagnose_nowcast.fy4b_argi_l1_decoder.src.fy4_batch_latlon_channel_plugin as batch_mod

    plugin = _recorder([])
    monkeypatch.setattr(batch_mod, "FY4BatchLatLonChannelPlugin", plugin)
    ini = tmp_path / "run.ini"
    ini.write_text(
        "[grid]\n"
        "resolution=0.1\n"
        "channels=1-3\n"
        "[batch]\n"
        f"input_root={(tmp_path / 'in').as_posix()}\n"
        f"output_root={(tmp_path / 'out').as_posix()}\n"
        "start_time=2023010406\n"
        "end_time=2023010423\n"
        "overwrite=true\n",
        encoding="utf-8",
    )

    process(module="batch", channels="3", config=str(ini))

    got = plugin.init_kwargs
    assert got["channels"] == "3"  # 调用参数覆盖 ini
    assert got["resolution"] == 0.1  # 输入 ini 覆盖默认
    assert got["lat_min"] == -60.0  # 都没写，取预设
    assert got["overwrite"] is True  # 字符串按 bool 注解转换
    assert got["centers"] == ["1050E", "1330E"]
    assert got["start_time"] == "2023010406"
    assert Path(got["input_root"]) == tmp_path / "in"
    assert Path(got["output_root"]) == tmp_path / "out"


def test_single_output_dir_is_optional_and_relative_path_uses_package_root(monkeypatch) -> None:
    import diagnose_nowcast.fy4b_argi_l1_decoder.src.fy4_latlon_channel_plugin as single_mod

    plugin = _recorder([])
    monkeypatch.setattr(single_mod, "FY4LatLonChannelPlugin", plugin)

    process(module="single", input_hdf="resource/sample/input.HDF")

    hdf_path, out_dir = plugin.process_args
    assert Path(hdf_path) == (_ROOT / "resource" / "sample" / "input.HDF").resolve()
    assert out_dir is None  # 不给 output_dir：交给插件返回数据
