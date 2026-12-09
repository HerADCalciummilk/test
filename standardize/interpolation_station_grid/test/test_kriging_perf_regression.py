# -*- coding: utf-8 -*-
"""克里金性能路径回归：Numba 网格求解与 Python 单点求解 float32 一致。"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from standardize.interpolation_station_grid.src.interp_sg_kriging import InterpSgKriging


def test_krige_point_matches_numba_kernel_path() -> None:
    """``_krige_point``（Python）与 ``_krige_grid``（Numba 路径）在相同邻站次序下逐点一致。"""
    plugin = InterpSgKriging(model="spherical", sill=1.0, range_=2.0, nugget=0.0, nearNum=4)
    xyz_sta = np.array(
        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [1.0, 1.0, 0.0]],
        dtype=np.float64,
    )
    values = np.array([1.0, 2.0, 3.0, 4.0], dtype=np.float64)
    xyz_grid = np.array([[0.25, 0.25, 0.0], [0.75, 0.25, 0.0]], dtype=np.float64)

    grid_out = plugin._krige_grid(xyz_sta, values, xyz_grid)
    _, inds = cKDTree(xyz_sta).query(xyz_grid, k=4)
    for i in range(xyz_grid.shape[0]):
        idx = np.asarray(inds[i], dtype=np.int64)
        ref = plugin._krige_point(
            xyz_sta[idx], values[idx], xyz_grid[i], sill=1.0, range_=2.0
        )
        # 产品场为 float32；cdist 与手写距离在 float64 上可有 ~1e-8 级差，cast 后须一致
        assert np.float32(grid_out[i]) == np.float32(ref)
