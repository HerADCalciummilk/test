# -*- coding: utf-8 -*-
"""基数据 → 经纬网格附属 CLI 冒烟测试（轻量读入，无 cinrad）。"""
from __future__ import annotations

import numpy as np
import pytest

from diagnose_nowcast.radar_qpe_retrieval.test._data import RADAR_FILE as DATA, needs_radar



@needs_radar
def test_standard_data_lite_parses_sample_and_rejects_garbage(tmp_path):
    from diagnose_nowcast.radar_qpe_retrieval.src.utils.standard_data import (
        RadarDecodeError,
        StandardDataLite,
    )

    radar = StandardDataLite(str(DATA))
    assert radar.site_code
    refl = radar.get_array(tilt=0, drange=80, dtype="REF")
    assert refl.ndim == 2 and refl.shape[0] > 0

    bad = tmp_path / "not_radar.bin"
    bad.write_bytes(b"X" * 64)  # 足够读头，但魔数非法
    with pytest.raises(RadarDecodeError):
        StandardDataLite(str(bad))


@needs_radar
def test_process_grids_ref_to_netcdf(tmp_path):
    from diagnose_nowcast.radar_qpe_retrieval.cli.radar_qpe_retrieval_grid_cli import process

    out_dir = tmp_path / "grid_out"
    result = process(
        input_path=str(DATA),
        output_dir=str(out_dir),
        fields="REF",
        radius=100,
        resolution=(200, 200),
        sweep=0,
    )
    assert "REF" in result["levels"]
    refl = result["levels"]["REF"]
    assert refl.ndim == 6
    assert int(refl.sizes["level"]) == 1
    assert np.isfinite(np.asarray(refl.values, dtype=np.float64)).any()
    assert (out_dir / "REF.nc").is_file()


@needs_radar
def test_process_volume_multi_field(tmp_path):
    from diagnose_nowcast.radar_qpe_retrieval.cli.radar_qpe_retrieval_grid_cli import process

    out_dir = tmp_path / "vol_out"
    result = process(
        input_path=str(DATA),
        output_dir=str(out_dir),
        fields="REF,KDP",
        radius=80,
        resolution=(120, 120),
        volume=True,
    )
    assert "REF" in result["fields"]
    for name, vol in result["volumes"].items():
        assert int(vol.sizes["level"]) >= 1
        assert (out_dir / f"{name}.nc").is_file()
