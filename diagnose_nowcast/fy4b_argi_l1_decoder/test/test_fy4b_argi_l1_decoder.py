import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


from diagnose_nowcast.fy4b_argi_l1_decoder.src.fy4agri.metadata import CHANNELS, parse_channels
from diagnose_nowcast.fy4b_argi_l1_decoder.src.fy4_batch_latlon_channel_plugin import parse_fy4_filename, parse_time
from diagnose_nowcast.fy4b_argi_l1_decoder.src.fy4_latlon_channel_plugin import FY4LatLonChannelPlugin


def test_parse_channels_range_and_list():
    assert parse_channels("1-3,5") == [1, 2, 3, 5]
    assert CHANNELS[13].unit == "K"


def test_parse_channels_rejects_invalid_channel():
    with pytest.raises(ValueError):
        parse_channels("1,99")


def test_parse_time_supports_hour_precision():
    assert parse_time("2023010406").strftime("%Y%m%d%H%M%S") == "20230104060000"


def test_parse_fy4_filename():
    info = parse_fy4_filename(
        "FY4B-_AGRI--_N_DISK_1050E_L1-_FDI-_MULT_NOM_"
        "20230104060000_20230104061459_4000M_V0001.HDF"
    )
    assert info is not None
    assert info.center == "1050E"
    assert info.ymdh == "2023010406"


def test_plugin_parameter_validation():
    with pytest.raises(ValueError):
        FY4LatLonChannelPlugin(resolution=0)


@pytest.fixture
def fake_hdf(monkeypatch):
    """用桩替换 HDF 读取与重采样，只验证写回分支，不依赖真实 HDF。"""
    import numpy as np

    import diagnose_nowcast.fy4b_argi_l1_decoder.src.fy4_latlon_channel_plugin as mod

    class _FakeFile:
        def __init__(self, path, mode="r"):
            self.attrs = {}

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(mod.h5py, "File", _FakeFile)
    monkeypatch.setattr(mod, "attr_scalar", lambda attrs, name: 105.0)
    monkeypatch.setattr(
        mod,
        "latlon_to_fy4_grid",
        lambda lat2d, lon2d, lon0, attrs: (
            np.zeros(lat2d.shape),
            np.zeros(lat2d.shape),
            np.ones(lat2d.shape, dtype=bool),
        ),
    )
    monkeypatch.setattr(mod, "common_attrs", lambda hdf, path: {"source_file": str(path)})
    monkeypatch.setattr(mod, "read_calibrated_channel", lambda hdf, ch: np.zeros((2, 2)))
    monkeypatch.setattr(
        mod,
        "sample_to_latlon",
        lambda source, line, col, visible, resampling: np.full(line.shape, 1.0, dtype=np.float32),
    )
    return mod


def _small_plugin():
    return FY4LatLonChannelPlugin(resolution=60, channels="2,13")


def test_process_without_path_returns_datasets(fake_hdf, tmp_path):
    result = _small_plugin().process("input.HDF")
    assert len(result) == 2
    assert [int(ds.attrs["channel"]) for ds in result] == [2, 13]
    assert all("channel_value" in ds for ds in result)
    assert result[0]["channel_value"].dims == ("lat", "lon")
    assert result[0].attrs["source_file"] == "input.HDF"
    assert list(tmp_path.iterdir()) == []


def test_process_with_output_dir_writes_files_and_returns_datasets(fake_hdf, tmp_path):
    out = tmp_path / "case"
    result = _small_plugin().process("input.HDF", out)
    # 给输出路径：既写回，也返回数据
    assert [int(ds.attrs["channel"]) for ds in result] == [2, 13]
    assert sorted(path.name for path in out.iterdir()) == ["CH02_0p65um.nc", "CH13_10p8um.nc"]
    import xarray as xr

    with xr.open_dataset(out / "CH13_10p8um.nc") as written:
        assert written["channel_value"].shape == result[1]["channel_value"].shape


def test_cli_single_without_output_dir_returns_datasets(fake_hdf):
    from cli.fy4b_argi_l1_decoder_cli import process

    result = process(module="single", input_hdf="input.HDF", resolution=60, channels="2")
    assert len(result) == 1
    assert int(result[0].attrs["channel"]) == 2


def test_cli_single_with_output_dir_writes_files_and_returns_datasets(fake_hdf, tmp_path):
    from cli.fy4b_argi_l1_decoder_cli import process

    result = process(
        module="single", input_hdf="input.HDF", output_dir=str(tmp_path), resolution=60, channels="2"
    )
    assert len(result) == 1
    assert int(result[0].attrs["channel"]) == 2
    assert [path.name for path in tmp_path.iterdir()] == ["CH02_0p65um.nc"]


def test_process_uses_output_root_when_configured(fake_hdf, tmp_path):
    plugin = FY4LatLonChannelPlugin(output_root=str(tmp_path), resolution=60, channels="2")
    result = plugin.process("sample_input.HDF")
    assert len(result) == 1
    assert (tmp_path / "sample_input" / "CH02_0p65um.nc").exists()

