# -*- coding: utf-8 -*-
"""质控次入口 CLI（radar_qpe_retrieval_qc_cli）冒烟测试。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEMP = ROOT.parent
for p in (TEMP, ROOT):
    s = str(p)
    if s not in sys.path:
        sys.path.insert(0, s)

from diagnose_nowcast.radar_qpe_retrieval.cli.radar_qpe_retrieval_qc_cli import process  # noqa: E402
from diagnose_nowcast.radar_qpe_retrieval.test._data import RADAR_FILE as DATA, needs_radar  # noqa: E402



def test_process_requires_input_path():
    with pytest.raises(ValueError, match="input_path"):
        process()


@needs_radar
def test_process_writes_refl_kdp_att(tmp_path):
    refl_out = tmp_path / "refl_qc.nc"
    kdp_out = tmp_path / "kdp_qc.nc"
    att_out = tmp_path / "att_qc.nc"
    result = process(
        input_path=str(DATA),
        radius=300,
        resolution=(500, 500),
        sweep=0,
        use_attenuation_correction=True,
        despeckle=False,
        use_phidp_texture=False,
        use_kdp_texture=False,
        use_zdr=False,
        refl_output_path=str(refl_out),
        kdp_output_path=str(kdp_out),
        att_output_path=str(att_out),
    )
    assert refl_out.is_file()
    assert kdp_out.is_file()
    assert result["refl"] is not None
    assert result["kdp"] is not None
    assert result["att"] is not None
    assert att_out.is_file()

    # 落盘的变量名为产品名，全称在 standard_name 属性中
    import xarray as xr

    for path, name, std in (
        (refl_out, "REF", "reflectivity"),
        (kdp_out, "KDP", "specific_differential_phase"),
        (att_out, "ATT", "specific_attenuation"),
    ):
        with xr.open_dataset(path) as ds:
            assert list(ds.data_vars) == [name]
            assert ds[name].attrs["standard_name"] == std
