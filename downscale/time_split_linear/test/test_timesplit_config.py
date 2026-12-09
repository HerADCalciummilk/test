# -*- coding: utf-8 -*-
"""CLI 合参与目录结构：参数合并由 @merge_params 完成，函数体只做校验。"""
from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from cli.time_split_linear_cli import process
import downscale.time_split_linear.src.time_split_linear_plugin as plugin_module
import ancillary.utils.grid_combine as grid_combine

REQUIRED = dict(
    input_fh="0,6,3",
    output_fh="0,6,1",
    input_fmt="a/YYYYMMDDHH.TTT.nc",
    time="2026072700",
)


class _FakePlugin:
    """记录 CLI 传给插件的构造参数，不做真实插值。"""

    seen: dict = {}

    def __init__(self, **kwargs) -> None:
        _FakePlugin.seen = kwargs

    def process(self, fcst, uv=None):
        return "fine", "coarse"


@pytest.fixture
def fake_run(monkeypatch):
    """读数返回占位对象，插件换成记录器。"""
    monkeypatch.setattr(grid_combine, "read_multi_griddata", lambda *args, **kwargs: object())
    monkeypatch.setattr(plugin_module, "TimeSplitLinearPlugin", _FakePlugin)
    _FakePlugin.seen = {}
    return _FakePlugin


def _ini(tmp_path: Path, body: str) -> str:
    path = tmp_path / "run.ini"
    path.write_text("[process]\n" + body, encoding="utf-8")
    return str(path)


def test_project_layout() -> None:
    root = Path(__file__).resolve().parent.parent
    for name in ("src", "cli", "resource", "test", "nbs", "docs", "utils"):
        assert (root / name).is_dir(), f"missing directory: {name}"
    assert not (root / "src" / "cal_griddata_TimeSplit_plugin.py").is_file()
    assert (root / "src" / "time_split_linear_plugin.py").is_file()
    assert not (root / "src" / "timesplit_hourtomin_plugin.py").is_file()
    assert not (root / "src" / "readdata_fromtime_plugin.py").is_file()
    assert (root / "cli" / "time_split_linear_cli.py").is_file()
    assert not (root / "cli" / "cal_griddata_TimeSplit_plugin_cli.py").is_file()
    assert not (root / "cli" / "timesplit_hourtomin_plugin_cli.py").is_file()
    assert not (root / "cli" / "readdata_fromtime_plugin_cli.py").is_file()
    assert not (root / "utils" / "util_env.py").is_file()


def test_signature_defaults_align_with_plugin() -> None:
    cli = inspect.signature(process).parameters
    plugin = inspect.signature(plugin_module.TimeSplitLinearPlugin.__init__).parameters
    assert cli["interp_method"].default == plugin["interp_method"].default == "slinear"
    assert cli["index"].default == plugin["index"].default == "dtime"
    assert cli["is_min"].default == plugin["is_Min"].default is False
    assert cli["delta"].default is None and cli["output_fmt"].default is None
    assert "delta_hour" not in cli and "module" not in cli


@pytest.mark.parametrize("missing", ["input_fh", "output_fh", "input_fmt", "time"])
def test_required_args_missing_raises(missing) -> None:
    args = {key: value for key, value in REQUIRED.items() if key != missing}
    with pytest.raises(ValueError, match=missing):
        process(**args)


def test_invalid_index_raises() -> None:
    with pytest.raises(ValueError, match="index 只支持 dtime 或 time"):
        process(index="bad", **REQUIRED)


def test_explicit_overrides_ini(tmp_path, fake_run) -> None:
    ini = _ini(tmp_path, "interp_method=cubic\nis_min=true\n")
    process(config=ini, interp_method="linear", **REQUIRED)
    assert fake_run.seen["interp_method"] == "linear"
    assert fake_run.seen["is_Min"] is True  # ini 的 is_min=true 经注解转成 bool


def test_ini_fills_missing_and_signature_default_is_last(tmp_path, fake_run) -> None:
    process(config=_ini(tmp_path, "delta=1\n"), **REQUIRED)
    assert fake_run.seen["delta"] == "1"
    assert fake_run.seen["interp_method"] == "slinear"  # ini 没写，用签名默认值
    assert fake_run.seen["is_Min"] is False
    assert fake_run.seen["index"] == "dtime"


def test_empty_delta_turns_off_ini_delta(tmp_path, fake_run) -> None:
    # 命令行写 delta=（空串）算显性传入，压过 ini 的 delta；插件把空串当作不差分
    process(config=_ini(tmp_path, "delta=1\n"), delta="", **REQUIRED)
    assert fake_run.seen["delta"] is None


def test_explicit_delta_overrides_ini_delta(tmp_path, fake_run) -> None:
    process(config=_ini(tmp_path, "delta=1\n"), delta="3", **REQUIRED)
    assert fake_run.seen["delta"] == "3"


def test_process_raises_when_no_data_read(monkeypatch) -> None:
    # 读不到文件时抛 ValueError（nimm_cli 会输出到 stderr 并返回退出码 1），不再返回 (None, None)
    monkeypatch.setattr(grid_combine, "read_multi_griddata", lambda *args, **kwargs: None)
    with pytest.raises(ValueError, match="未读到 input_fmt 对应数据"):
        process(**{**REQUIRED, "input_fmt": "missing/YYYYMMDDHH.TTT.nc"})


def test_process_raises_when_uv_not_read(monkeypatch) -> None:
    # 主场读到、uv_fmt 给了但读不到：抛 ValueError；uv_fmt 为空时不读 V 分量
    calls = []

    def fake_read(fmt, *args, **kwargs):
        calls.append(fmt)
        return object() if fmt.startswith("u/") else None

    monkeypatch.setattr(grid_combine, "read_multi_griddata", fake_read)
    with pytest.raises(ValueError, match="未读到 uv_fmt（V 分量）对应数据"):
        process(**{**REQUIRED, "input_fmt": "u/YYYYMMDDHH.TTT.nc"}, uv_fmt="v/YYYYMMDDHH.TTT.nc")
    assert calls == ["u/YYYYMMDDHH.TTT.nc", "v/YYYYMMDDHH.TTT.nc"]


def test_uv_fmt_empty_skips_reading_v(fake_run, monkeypatch) -> None:
    calls = []

    def fake_read(fmt, *args, **kwargs):
        calls.append(fmt)
        return object()

    monkeypatch.setattr(grid_combine, "read_multi_griddata", fake_read)
    process(uv_fmt="", **REQUIRED)
    assert calls == [REQUIRED["input_fmt"]]
