# -*- coding: utf-8 -*-
"""极坐标雷达质控插件（纯 numpy / scipy；不依赖 Py-ART、cinrad）。

职责边界
--------
- 本模块：吃基数据文件路径（内部用 ``src.utils.standard_data.StandardDataLite``
  解析）与可选 DEM 高度网格，逐仰角在极坐标上做质控，产出各仰角的剔除掩膜与质控后要素场，并
  将要素六维网格化，得到可直接供 ``QPEPlugin`` 使用的 meb 场。
- 质控算子（纹理、斑点、Z-PHI 衰减、DEM 波束遮挡）与读入 / 网格化步骤都是
  ``PolarRadarQCPlugin`` 的方法；六维网格化的共用底层在 ``src/utils/polar_grid.py``。
- 不读文件；路径 I/O 在 ``cli``。

数据结构
--------
``PolarSweep``：单个仰角的极坐标扫描。各要素是同形 ``(nrays, ngates)`` 的
``float32`` 数组，**缺测用 NaN**（取代 Py-ART 的 ``MaskedArray`` + ``GateFilter``）。
剔除掩膜是同形 bool 数组（True=剔除）。

质控环顺序（与业务约定一致，复刻自原 Py-ART 链路）
---------------------------------------------------
无效库 → 反射率阈值 → ρhv →（可选）ZDR →
ΦDP/KDP 沿径向纹理 →（可选）DEM 波束遮挡 →
（可选）衰减：Z-PHI 估比衰减 A + 订正 Z → 斑点剔除 → 掩膜写回（剔除库点置 NaN）→ 六维网格化。

与 Py-ART 的有意差异
--------------------
- 纹理与衰减平滑**忽略缺测库点**（Py-ART 的 ``texture_along_ray`` /
  ``smooth_masked`` 用 ``as_strided`` 取窗，会丢掉掩膜、读到缺测库点底层的无意义数值）。
- 衰减的冻结层截止库按**逐径向**库点海拔判定（Py-ART 用整层名义仰角）。
- 没有天线过渡段（``exclude_transition``）：标准格式基数据无该元数据，原链路中也未生效。
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from typing import Sequence

import numpy as np
import xarray as xr
from numpy.lib.stride_tricks import sliding_window_view
from scipy import ndimage
from scipy.integrate import cumulative_trapezoid

from diagnose_nowcast.radar_qpe_retrieval.src.utils.polar_grid import (
    layers_to_meteva_volume,
    radar_frequency_hz,
    select_grid_level,
)
from diagnose_nowcast.radar_qpe_retrieval.src.utils.standard_data import StandardDataLite
from diagnose_nowcast.radar_qpe_retrieval.utils.base_plugin import BasePlugin

# 基数据产品名 → 扫描场名
PRODUCT_FIELDS = {
    "REF": "reflectivity",
    "ZDR": "differential_reflectivity",
    "PHI": "differential_phase",
    "KDP": "specific_differential_phase",
    "RHO": "cross_correlation_ratio",
}
_ZPHI_COEFFS = {
    "S": (0.02, 0.64884),
    "C": (0.08, 0.64884),
    "X": (0.31916, 0.64884),
}
# 比差分衰减 A_dp = c * A^d 的系数 (c, d)，与 Py-ART ``_param_attzphi_table`` 一致
_ZPHI_DIFF_COEFFS = {
    "S": (0.15917, 1.0804),
    "C": (0.3, 1.0804),
    "X": (0.15917, 1.0804),
}
_DEFAULT_MASK_FIELDS = (
    "reflectivity",
    "specific_differential_phase",
    "cross_correlation_ratio",
    "specific_attenuation",
    "corrected_reflectivity",
    "differential_reflectivity",
    "specific_differential_attenuation",
    "corrected_differential_reflectivity",
)

# 质控后极坐标场名 → (全称，写入网格 attrs["standard_name"]，单位)
FIELD_META = {
    "reflectivity": ("reflectivity", "dBZ"),
    "specific_differential_phase": ("specific_differential_phase", "deg/km"),
    "cross_correlation_ratio": ("cross_correlation_ratio", "1"),
    "differential_reflectivity": ("differential_reflectivity", "dB"),
    "differential_phase": ("differential_phase", "deg"),
    "specific_attenuation": ("specific_attenuation", "dB/km"),
    "corrected_reflectivity": ("corrected_reflectivity", "dBZ"),
    "path_integrated_attenuation": ("path_integrated_attenuation", "dB"),
    "specific_differential_attenuation": ("specific_differential_attenuation", "dB/km"),
    "path_integrated_differential_attenuation": ("path_integrated_differential_attenuation", "dB"),
    "corrected_differential_reflectivity": ("corrected_differential_reflectivity", "dB"),
}

# 网格化产品名：``grid_fields`` 的取值，也是 ``levels`` / ``volumes`` 的键。
# 基础产品沿用基数据产品名（与 ``RadarGridPlugin`` 一致），但取质控后的值；
# 质控新增的衍生量用简短代号：
#   REF 反射率（默认已是衰减订正后的值）   ZDR 差分反射率   RHO 互相关系数
#   KDP 比差分相位                         PHI 差分相位
#   ATT 比衰减   PIA 路径积分衰减   REF_COR 订正后反射率
#   ADP 比差分衰减   PIDA 路径积分差分衰减   ZDR_COR 订正后 ZDR
GRID_PRODUCTS = (
    "REF", "ZDR", "RHO", "KDP", "PHI",
    "ATT", "PIA", "REF_COR",
    "ADP", "PIDA", "ZDR_COR",
)

# 默认网格化的输出产品（与 QPE 包的输入对齐）。其它产品（如水凝物分类所需的 ZDR、RHO）
# 由调用方通过 grid_fields 显式指定；未指定的产品不会出现在输出中。
DEFAULT_QPE_GRID_FIELDS = ("REF", "KDP", "ATT")

@dataclass
class PolarSweep:
    """单个仰角的极坐标扫描（要素缺测为 NaN）。"""

    tilt: int
    elevation_deg: float
    azimuth: np.ndarray  # (nrays,) 度
    range_m: np.ndarray  # (ngates,) 米，门中心斜距
    gate_lon: np.ndarray  # (nrays, ngates)
    gate_lat: np.ndarray
    gate_alt_m: np.ndarray  # 海拔（米，含站高）
    fields: dict = field(default_factory=dict)

    @property
    def shape(self) -> tuple[int, int]:
        return self.gate_lon.shape


@dataclass
class PolarQCResult:
    """质控 + 网格化结果。

    ``levels`` 与 ``volumes`` 只含 ``grid_fields`` 中列出（且基数据里存在）的产品，
    键为产品名（``REF``、``KDP``、``ATT`` 等，见 ``GRID_PRODUCTS``），值为 meb 六维网格；
    未列出的产品不会出现。

    Attributes
    ----------
    levels :
        产品名 → 指定仰角（构造插件时的 ``sweep``）的单层网格。可直接给 ``QPEPlugin``，
        如 ``levels["REF"]`` / ``levels["KDP"]`` / ``levels["ATT"]``。质控剔除的库点已置 NaN。
    volumes :
        产品名 → 全仰角体扫网格（``level`` = 各仰角）。
    sweeps :
        质控后的各仰角极坐标扫描（含新增的衰减相关场）。
    excluded :
        各仰角剔除掩膜（True=剔除），与 ``sweeps`` 一一对应。
    """

    levels: dict
    volumes: dict
    sweeps: list
    excluded: list


class PolarRadarQCPlugin(BasePlugin):
    """极坐标体扫质控 + 质控后要素六维网格化。

    ``process(radar_path, dem=...)`` 返回 ``PolarQCResult``：``levels`` 为指定仰角的单层
    网格、``volumes`` 为全仰角体扫网格（均按产品名索引），``levels["REF"]`` 等可直接
    给 ``QPEPlugin``。

    ``radar_path`` 是雷达基数据文件路径（标准格式，自动识别 gzip/bz2），由插件内部
    解析；调用方无需了解解析器。DEM 在 ``process(..., dem=...)`` 传入（已读入的 meb 高度网格，米；不接受路径）。
    有 ``dem`` 则做波束遮挡（并检查经纬是否覆盖库点）；不传则跳过。

    输出哪些产品由 ``grid_fields`` 决定（产品名见 ``GRID_PRODUCTS``，大小写不敏感；默认
    ``("REF", "KDP", "ATT")``，与 QPE 对齐）；未列出的产品不会出现在 ``levels`` /
    ``volumes`` 中。ZDR 差分衰减订正按需计算：``grid_fields`` 含 ``ADP`` / ``PIDA`` /
    ``ZDR_COR`` 任一项时才做，且不依赖 Z 的衰减订正开关。
    ``zdr_offset_db`` 为 ZDR 标定偏差，只在订正后的 ZDR 中扣除，原始 ZDR 不变。
    """

    def __init__(
        self,
        *,
        # --- 场名 ---
        refl_field: str = "reflectivity",
        rho_field: str = "cross_correlation_ratio",
        zdr_field: str = "differential_reflectivity",
        phidp_field: str = "differential_phase",
        kdp_field: str = "specific_differential_phase",
        # --- 反射率 / ρhv ---
        min_refl_dbz: float = 15.0,
        max_refl_dbz: float = 80.0,
        min_rho: float = 0.85,
        # --- ZDR 联合（杂波区 ZDR 常异常偏大/偏小）---
        use_zdr: bool = True,
        min_zdr_db: float = -4.0,
        max_zdr_db: float = 8.0,
        # --- ΦDP / KDP 沿径向纹理（高纹理多为地物/噪声）---
        use_phidp_texture: bool = True,
        phidp_texture_thresh: float = 20.0,
        phidp_texture_window: int = 7,
        use_kdp_texture: bool = True,
        kdp_texture_thresh: float = 3.0,
        kdp_texture_window: int = 7,
        # --- DEM 波束遮挡阈值（是否启用由 process 是否传入 dem 决定）---
        blockage_clearance_m: float = 0.0,
        blockage_min_range_m: float = 2000.0,
        # --- 衰减订正（Z-PHI：估 A + 订正 Z；基数据无 A 时由此产生）---
        use_attenuation_correction: bool = True,
        attenuation_fzl_m: float = 4000.0,
        attenuation_doc: int = 15,
        spec_at_field: str = "specific_attenuation",
        pia_field: str = "path_integrated_attenuation",
        corr_refl_field: str = "corrected_reflectivity",
        replace_refl_with_corrected: bool = True,
        # --- ZDR 差分衰减订正：``grid_fields`` 含 ADP / PIDA / ZDR_COR 任一项时才计算 ---
        spec_diff_at_field: str = "specific_differential_attenuation",
        pida_field: str = "path_integrated_differential_attenuation",
        corr_zdr_field: str = "corrected_differential_reflectivity",
        zdr_offset_db: float = 0.0,
        # --- 读入范围 / 六维网格化（供 QPE）---
        drange: float | None = None,
        resolution: Sequence[int] = (1000, 1000),
        sweep: int = 0,
        grid_fields: Sequence[str] | None = None,
        # --- 其它 ---
        despeckle: bool = True,
        despeckle_size: int = 15,
        apply_mask: bool = True,
        mask_fields: Sequence[str] | None = None,
    ):
        self.refl_field = refl_field
        self.rho_field = rho_field
        self.zdr_field = zdr_field
        self.phidp_field = phidp_field
        self.kdp_field = kdp_field
        self.min_refl_dbz = float(min_refl_dbz)
        self.max_refl_dbz = float(max_refl_dbz)
        self.min_rho = float(min_rho)
        self.use_zdr = bool(use_zdr)
        self.min_zdr_db = float(min_zdr_db)
        self.max_zdr_db = float(max_zdr_db)
        self.use_phidp_texture = bool(use_phidp_texture)
        self.phidp_texture_thresh = float(phidp_texture_thresh)
        self.phidp_texture_window = int(phidp_texture_window)
        self.use_kdp_texture = bool(use_kdp_texture)
        self.kdp_texture_thresh = float(kdp_texture_thresh)
        self.kdp_texture_window = int(kdp_texture_window)
        self.blockage_clearance_m = float(blockage_clearance_m)
        self.blockage_min_range_m = float(blockage_min_range_m)
        self.use_attenuation_correction = bool(use_attenuation_correction)
        self.attenuation_fzl_m = float(attenuation_fzl_m)
        self.attenuation_doc = int(attenuation_doc)
        self.spec_at_field = str(spec_at_field)
        self.pia_field = str(pia_field)
        self.corr_refl_field = str(corr_refl_field)
        self.replace_refl_with_corrected = bool(replace_refl_with_corrected)
        self.drange = None if drange is None else float(drange)
        self.resolution = tuple(int(v) for v in resolution)
        self.sweep = int(sweep)
        self.spec_diff_at_field = str(spec_diff_at_field)
        self.pida_field = str(pida_field)
        self.corr_zdr_field = str(corr_zdr_field)
        self.zdr_offset_db = float(zdr_offset_db)
        products = DEFAULT_QPE_GRID_FIELDS if grid_fields is None else grid_fields
        self.grid_fields = tuple(str(p).upper() for p in products)
        unknown = [p for p in self.grid_fields if p not in GRID_PRODUCTS]
        if unknown:
            raise ValueError(
                f"grid_fields 含未知产品 {unknown}；可选 {list(GRID_PRODUCTS)}"
            )
        # 只有调用方要输出差分衰减相关产品时，才做 ZDR 差分衰减订正
        self.correct_zdr_attenuation = bool({"ADP", "PIDA", "ZDR_COR"} & set(self.grid_fields))
        self.despeckle = bool(despeckle)
        self.despeckle_size = int(despeckle_size)
        self.apply_mask = bool(apply_mask)
        self.mask_fields = mask_fields

    # -- 读入：基数据 → 各 REF 仰角的 PolarSweep ---------------------------

    def _load_sweeps(
        self,
        radar_file,
        *,
        products: Sequence[str] = tuple(PRODUCT_FIELDS),
    ) -> list[PolarSweep]:
        """基数据对象 → 各 REF 仰角的 ``PolarSweep`` 列表（范围由 ``self.drange`` 决定）。

        只取有 REF 的仰角（脉冲分裂扫描时多普勒仰角自然被跳过）。同一仰角各产品
        库数取最小值以对齐。
        """
        drange = self.drange
        sweeps: list[PolarSweep] = []
        for tilt in radar_file.available_tilt("REF"):
            arrays: dict[str, np.ndarray] = {}
            for prod in products:
                if tilt not in radar_file.available_tilt(prod):
                    continue
                arrays[PRODUCT_FIELDS[prod]] = radar_file.get_array(
                    tilt=tilt,
                    drange=drange,
                    dtype=prod,
                    fill_value=np.nan,
                    out_dtype=np.float32,
                )
            refl = arrays["reflectivity"]
            azimuth = radar_file.get_azimuth(tilt)
            if refl.shape[0] != azimuth.size:
                raise ValueError(
                    f"tilt {tilt}: REF rays {refl.shape[0]} != azimuth {azimuth.size}"
                )
            ngates = min(a.shape[1] for a in arrays.values())
            if any(a.shape[0] != refl.shape[0] for a in arrays.values()):
                raise ValueError(f"tilt {tilt}: moments have different ray counts")
            lon, lat = radar_file.get_gate_lon_lat(tilt, dtype="REF", drange=drange)
            alt = radar_file.get_gate_z(tilt, dtype="REF", drange=drange, as_meters=True)
            range_m = radar_file.get_range_axis(tilt, dtype="REF", drange=drange) * 1000.0
            sweeps.append(
                PolarSweep(
                    tilt=int(tilt),
                    elevation_deg=float(radar_file.get_elevation(tilt)),
                    azimuth=azimuth,
                    range_m=np.asarray(range_m[:ngates], dtype=np.float64),
                    gate_lon=np.asarray(lon[:, :ngates], dtype=np.float64),
                    gate_lat=np.asarray(lat[:, :ngates], dtype=np.float64),
                    gate_alt_m=np.asarray(alt[:, :ngates], dtype=np.float64),
                    fields={k: v[:, :ngates] for k, v in arrays.items()},
                )
            )
        if not sweeps:
            raise ValueError("radar file has no REF tilt")
        return sweeps

    # -- 极坐标质控算子（单仰角 2-D 数组上的纯函数，可单独调用）---------------

    @staticmethod
    def texture_along_ray(data: np.ndarray, window: int = 7, min_valid: int = 1) -> np.ndarray:
        """沿径向（距离轴）滑窗标准差；窗内忽略 NaN，有效点不足 ``min_valid`` 记 NaN。

        边缘库（不足半窗）沿用最近一个完整窗的值，与 Py-ART ``texture_along_ray`` 一致。
        ``window`` 偶数时加 1 取奇数。
        """
        window = int(window)
        if window % 2 == 0:
            window += 1
        half = (window - 1) // 2
        x = np.asarray(data, dtype=np.float64)
        nrays, ngates = x.shape
        out = np.full((nrays, ngates), np.nan, dtype=np.float64)
        if ngates < window or half < 1:
            return out.astype(np.float32)
        win = sliding_window_view(x, window, axis=1)  # (nrays, ngates-window+1, window)
        nvalid = np.isfinite(win).sum(axis=-1)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=RuntimeWarning)
            core = np.nanstd(win, axis=-1)
        core[nvalid < max(1, int(min_valid))] = np.nan
        out[:, half:-half] = core
        out[:, :half] = core[:, :1]
        out[:, -half:] = core[:, -1:]
        return out.astype(np.float32)

    @staticmethod
    def _is_full_circle(azimuth: np.ndarray, delta: float = 5.0) -> bool:
        """方位是否近似 360° PPI（首尾径向相邻，需处理周期边界）。"""
        az = np.asarray(azimuth, dtype=np.float64)
        if az.size < 2:
            return False
        gap = abs(az[0] - az[-1])
        return (gap < delta or gap > 360.0 - delta) and (np.max(az) - np.min(az) > 360.0 - delta)

    @staticmethod
    def despeckle_mask(
        valid: np.ndarray,
        size: int,
        azimuth: np.ndarray | None = None,
        delta: float = 5.0,
    ) -> np.ndarray:
        """找出过小的连通目标（斑点）。

        ``valid`` 为 bool（True=有效回波）。8 邻接连通；若 ``azimuth`` 表明是整圈 PPI，
        则首末径向相邻，跨周期边界合并。返回与 ``valid`` 同形的 bool：属于小于 ``size``
        个库的目标的库点为 True。
        """
        valid = np.asarray(valid, dtype=bool)
        labels, nobj = ndimage.label(valid, structure=np.ones((3, 3), dtype=int))
        if nobj == 0:
            return np.zeros_like(valid)
        counts = np.bincount(labels.ravel(), minlength=nobj + 1).astype(np.int64)
        root = np.arange(nobj + 1)

        if azimuth is not None and PolarRadarQCPlugin._is_full_circle(azimuth, delta) and valid.shape[0] > 1:
            parent = list(range(nobj + 1))

            def find(a: int) -> int:
                while parent[a] != a:
                    parent[a] = parent[parent[a]]
                    a = parent[a]
                return a

            first, last = labels[0], labels[-1]
            for dj in (-1, 0, 1):
                if dj < 0:
                    a, b = first[1:], last[:-1]
                elif dj > 0:
                    a, b = first[:-1], last[1:]
                else:
                    a, b = first, last
                m = (a > 0) & (b > 0)
                for x, y in zip(a[m].tolist(), b[m].tolist()):
                    rx, ry = find(x), find(y)
                    if rx != ry:
                        parent[ry] = rx
            root = np.array([find(i) for i in range(nobj + 1)])
            merged = np.zeros(nobj + 1, dtype=np.int64)
            np.add.at(merged, root, counts)
            counts = merged

        total = counts[root[labels]]
        return valid & (total < int(size))

    @staticmethod
    def _zphi_band(freq_hz: float | None) -> str:
        """发射频率 → 频段 ``S`` / ``C`` / ``X``；频率未知按 C 波段。"""
        if freq_hz is None or not np.isfinite(freq_hz):
            return "C"
        if 2e9 <= freq_hz < 4e9:
            return "S"
        if 4e9 <= freq_hz < 8e9:
            return "C"
        if 8e9 <= freq_hz <= 12e9:
            return "X"
        return "S" if freq_hz < 2e9 else "X"

    @staticmethod
    def zphi_coefficients(freq_hz: float | None) -> tuple[float, float]:
        """按发射频率选 Z-PHI 系数 ``(a_coef, beta)``；频率未知按 C 波段。"""
        return _ZPHI_COEFFS[PolarRadarQCPlugin._zphi_band(freq_hz)]

    @staticmethod
    def zphi_diff_coefficients(freq_hz: float | None) -> tuple[float, float]:
        """按发射频率选比差分衰减系数 ``(c, d)``（``A_dp = c * A**d``）；频率未知按 C 波段。"""
        return _ZPHI_DIFF_COEFFS[PolarRadarQCPlugin._zphi_band(freq_hz)]

    @staticmethod
    def _smooth_mean_along_ray(x: np.ndarray, window: int) -> np.ndarray:
        """沿距离轴滑窗均值：中心库有效才输出，均值只用窗内有效点；边缘半窗为 NaN。"""
        window = int(window)
        if window % 2 == 0:
            window += 1
        half = (window - 1) // 2
        out = np.full(x.shape, np.nan, dtype=np.float64)
        if x.shape[1] < window or half < 1:
            return out
        valid = np.isfinite(x)
        win_sum = sliding_window_view(np.where(valid, x, 0.0), window, axis=1).sum(-1)
        win_cnt = sliding_window_view(valid, window, axis=1).sum(-1)
        center = valid[:, half:-half]
        with np.errstate(invalid="ignore", divide="ignore"):
            core = np.where(center & (win_cnt >= 1), win_sum / win_cnt, np.nan)
        out[:, half:-half] = core
        return out

    @staticmethod
    def _zphi_ah_pia(
        refl: np.ndarray,
        phidp: np.ndarray,
        excluded: np.ndarray,
        range_m: np.ndarray,
        gate_alt_m: np.ndarray,
        *,
        freq_hz: float | None = None,
        fzl_m: float = 4000.0,
        doc: int = 15,
        smooth_window_len: int = 5,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Z-PHI 核心：返回未加掩膜的比衰减 ``ah``（dB/km）与路径积分衰减 ``pia``（dB），float64。

        ``attenuation_zphi``（订正 Z）与 ``attenuation_diff_zphi``（订正 ZDR）共用本结果。
        算法说明见 ``attenuation_zphi``。
        """
        refl = np.asarray(refl, dtype=np.float64)
        phidp = np.asarray(phidp, dtype=np.float64)
        excluded = np.asarray(excluded, dtype=bool)
        nrays, ngates = refl.shape
        a_coef, beta = PolarRadarQCPlugin.zphi_coefficients(freq_hz)
        dr = float(range_m[1] - range_m[0]) / 1000.0  # km

        # 每条径向最后一个冻结层以下的库；整条径向都在冻结层以上时取 6（最小窗）
        below = np.asarray(gate_alt_m) < float(fzl_m)
        last_below = ngates - 1 - np.argmax(below[:, ::-1], axis=1)
        end_gate = np.where(below.any(axis=1), last_below, 6)
        end_gate = np.minimum(end_gate, ngates - int(doc))

        cols = np.arange(ngates)[None, :]
        mask_fzl = np.logical_or(excluded, cols > end_gate[:, None])

        # ΦDP：剔除冻结层以上/缺测/负值后沿径向取累积最大
        bad = np.logical_or(~np.isfinite(phidp), mask_fzl)
        bad = np.logical_or(bad, np.where(np.isfinite(phidp), phidp < 0.0, False))
        corr_phidp = np.maximum.accumulate(np.where(bad, 0.0, phidp), axis=1)

        init = refl + corr_phidp * a_coef
        sm = PolarRadarQCPlugin._smooth_mean_along_ray(init, smooth_window_len) if smooth_window_len > 0 else init
        refl_linear = np.where(np.isfinite(sm), 10.0 ** (0.1 * beta * np.nan_to_num(sm)), 0.0)

        ah = np.zeros((nrays, ngates), dtype=np.float64)
        pia = np.zeros((nrays, ngates), dtype=np.float64)
        for ray in range(nrays):
            eg = int(end_gate[ray])
            if eg < 0 or eg <= smooth_window_len:
                continue
            last_six_good = np.flatnonzero(~excluded[ray, :eg])[-6:]
            if last_six_good.size != 6:
                continue
            ray_lin = refl_linear[ray, :eg]
            phidp_max = np.median(corr_phidp[ray, :eg][last_six_good])
            self_cons = 10.0 ** (0.1 * beta * a_coef * phidp_max) - 1.0
            integ = cumulative_trapezoid(0.46 * beta * dr * ray_lin[::-1])
            integ = np.append(integ, integ[-1])[::-1]
            with np.errstate(invalid="ignore", divide="ignore"):
                ah[ray, :eg] = ray_lin * self_cons / (integ[0] + self_cons * integ)
            pia[ray, :-1] = cumulative_trapezoid(ah[ray, :]) * dr * 2.0
            pia[ray, -1] = pia[ray, -2]
        return ah, pia

    @staticmethod
    def _mask_zphi(
        refl: np.ndarray, ah: np.ndarray, pia: np.ndarray, excluded: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """``ah`` / ``pia`` → 剔除处为 NaN 的 ``(spec_at, pia, corr_z)``（float32）。"""
        spec_at = np.where(excluded, np.nan, ah).astype(np.float32)
        pia_out = np.where(excluded, np.nan, pia).astype(np.float32)
        corr_z = np.where(excluded, np.nan, pia + refl).astype(np.float32)
        return spec_at, pia_out, corr_z

    @staticmethod
    def attenuation_zphi(
        refl: np.ndarray,
        phidp: np.ndarray,
        excluded: np.ndarray,
        range_m: np.ndarray,
        gate_alt_m: np.ndarray,
        *,
        freq_hz: float | None = None,
        fzl_m: float = 4000.0,
        doc: int = 15,
        smooth_window_len: int = 5,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Z-PHI 法估比衰减 A（dB/km）、路径积分衰减 PIA（dB）并订正 Z。

        复刻 Py-ART ``calculate_attenuation_zphi(temp_ref="fixed_fzl")``：只在冻结层
        以下（``gate_alt_m < fzl_m``，且至少去掉径向末尾 ``doc`` 个库）做订正；
        ``excluded`` 为 True 的库不参与；ΦDP 取非负并沿径向单调不减；径向末端有效库不足
        6 个的径向不订正（A=PIA=0，订正 Z 等于原 Z）。

        Returns
        -------
        spec_at, pia, corr_z : 与 ``refl`` 同形 float32；``excluded`` 处为 NaN。
        """
        refl = np.asarray(refl, dtype=np.float64)
        excluded = np.asarray(excluded, dtype=bool)
        ah, pia = PolarRadarQCPlugin._zphi_ah_pia(
            refl, phidp, excluded, range_m, gate_alt_m,
            freq_hz=freq_hz, fzl_m=fzl_m, doc=doc, smooth_window_len=smooth_window_len,
        )
        return PolarRadarQCPlugin._mask_zphi(refl, ah, pia, excluded)

    @staticmethod
    def attenuation_diff_zphi(
        ah: np.ndarray,
        zdr: np.ndarray,
        excluded: np.ndarray,
        range_m: np.ndarray,
        *,
        freq_hz: float | None = None,
        zdr_offset_db: float = 0.0,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """由比衰减 ``ah`` 估比差分衰减与路径积分差分衰减，订正 ZDR。

        复刻 Py-ART ``calculate_attenuation_zphi`` 的 ZDR 部分：
        ``A_dp = c * ah**d``（系数按频段取，见 ``zphi_diff_coefficients``），沿径向积分
        ``PIDA = 2 * dr * cumtrapz(A_dp)``，订正 ZDR = ZDR + PIDA。
        ``zdr_offset_db`` 为 ZDR 的系统标定偏差（测量值 = 真值 + 偏差），订正时先扣除；
        默认 0 表示不做标定订正。

        Parameters
        ----------
        ah :
            ``_zphi_ah_pia`` 返回的未加掩膜比衰减（dB/km）。

        Returns
        -------
        spec_diff_at, pida, corr_zdr : 与 ``zdr`` 同形 float32；``excluded`` 处为 NaN。
        """
        ah = np.asarray(ah, dtype=np.float64)
        zdr = np.asarray(zdr, dtype=np.float64)
        excluded = np.asarray(excluded, dtype=bool)
        c, d = PolarRadarQCPlugin.zphi_diff_coefficients(freq_hz)
        dr = float(range_m[1] - range_m[0]) / 1000.0  # km
        with np.errstate(invalid="ignore"):
            adiff = c * np.power(ah, d)
        pida = np.zeros_like(adiff)
        pida[:, :-1] = cumulative_trapezoid(adiff, axis=1) * dr * 2.0
        pida[:, -1] = pida[:, -2]
        corr_zdr = zdr - float(zdr_offset_db) + pida
        return (
            np.where(excluded, np.nan, adiff).astype(np.float32),
            np.where(excluded, np.nan, pida).astype(np.float32),
            np.where(excluded, np.nan, corr_zdr).astype(np.float32),
        )

    @staticmethod
    def dem_grid_to_arrays(dem) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """meb 高度网格 → ``(hgt_2d, lat_1d, lon_1d)``（米；lat/lon 严格递增）。"""
        if dem is None:
            raise ValueError("dem is None")
        da = dem
        # 压掉长度为 1 的前导维，保留 lat/lon
        for dim in ("member", "level", "time", "dtime"):
            if hasattr(da, "dims") and dim in da.dims and int(da.sizes[dim]) == 1:
                da = da.isel({dim: 0})
        if not hasattr(da, "lat") or not hasattr(da, "lon"):
            raise ValueError("dem must be a grid with lat/lon coordinates")
        lat = np.asarray(da["lat"].values, dtype=np.float64)
        lon = np.asarray(da["lon"].values, dtype=np.float64)
        hgt = np.asarray(np.squeeze(da.values), dtype=np.float32)
        if hgt.ndim != 2:
            raise ValueError(f"dem height must be 2-D after squeeze, got shape {hgt.shape}")
        if lat.size < 2 or lon.size < 2:
            raise ValueError("dem lat/lon must each have at least 2 points")
        if hgt.shape != (lat.size, lon.size):
            # 少数场可能是 (lon, lat)；按坐标长度对齐
            if hgt.shape == (lon.size, lat.size):
                hgt = hgt.T
            else:
                raise ValueError(
                    f"dem height shape {hgt.shape} incompatible with lat={lat.size}, lon={lon.size}"
                )
        if lat[0] > lat[-1]:
            lat = lat[::-1]
            hgt = hgt[::-1, :]
        if lon[0] > lon[-1]:
            lon = lon[::-1]
            hgt = hgt[:, ::-1]
        return hgt, lat, lon

    @staticmethod
    def ensure_dem_covers_sweeps(sweeps, dem_lat: np.ndarray, dem_lon: np.ndarray) -> None:
        """检查 DEM 经纬范围是否覆盖全部库点；不达标则报错（不做裁剪）。"""
        lat_min = min(float(np.nanmin(s.gate_lat)) for s in sweeps)
        lat_max = max(float(np.nanmax(s.gate_lat)) for s in sweeps)
        lon_min = min(float(np.nanmin(s.gate_lon)) for s in sweeps)
        lon_max = max(float(np.nanmax(s.gate_lon)) for s in sweeps)
        if not all(np.isfinite([lat_min, lat_max, lon_min, lon_max])):
            raise ValueError("radar has no finite gate lat/lon for DEM coverage check")
        dlat0, dlat1 = float(np.min(dem_lat)), float(np.max(dem_lat))
        dlon0, dlon1 = float(np.min(dem_lon)), float(np.max(dem_lon))
        if lat_min < dlat0 or lat_max > dlat1 or lon_min < dlon0 or lon_max > dlon1:
            raise ValueError(
                "DEM lat/lon range does not cover radar gates: "
                f"gates lat[{lat_min:.4f},{lat_max:.4f}] lon[{lon_min:.4f},{lon_max:.4f}], "
                f"DEM lat[{dlat0:.4f},{dlat1:.4f}] lon[{dlon0:.4f},{dlon1:.4f}]"
            )

    @staticmethod
    def compute_beam_blockage_mask(
        sweep: PolarSweep,
        dem_hgt: np.ndarray,
        dem_lat: np.ndarray,
        dem_lon: np.ndarray,
        *,
        min_clearance_m: float = 0.0,
        propagate_along_ray: bool = True,
        min_range_m: float = 2000.0,
    ) -> np.ndarray:
        """几何波束遮挡掩膜：地形高度 ≥ 波束高度 − 净空 则判遮挡。

        将 DEM 双线性插值到每个库点 (lat, lon)，与 ``sweep.gate_alt_m`` 比较。
        ``dem_lat`` / ``dem_lon`` 须严格递增；覆盖性检查见 ``ensure_dem_covers_sweeps``。

        Parameters
        ----------
        min_clearance_m :
            波束相对地形的最小净空（米）；0 表示地形触及波束中心即遮挡。
        propagate_along_ray :
            True 时沿径向一旦遮挡，更远库点全部遮挡（地形挡后无回波）。
        min_range_m :
            近站盲区（米）。站址 DEM 常略高于第 1 个库点波束高度，若参与判据并
            ``propagate_along_ray``，会把整条径向误判为遮挡；默认跳过 2 km 内库点。

        Returns
        -------
        blocked : bool ndarray, shape = (nrays, ngates)
        """
        from scipy.interpolate import RegularGridInterpolator

        interp = RegularGridInterpolator(
            (np.asarray(dem_lat, dtype=np.float64), np.asarray(dem_lon, dtype=np.float64)),
            np.asarray(dem_hgt, dtype=np.float64),
            method="linear",
            bounds_error=False,
            fill_value=np.nan,  # 域外不判遮挡
        )
        pts = np.column_stack([sweep.gate_lat.ravel(), sweep.gate_lon.ravel()])
        dem_gates = interp(pts).reshape(sweep.shape).astype(np.float32)
        blocked = np.isfinite(dem_gates) & (
            dem_gates >= (sweep.gate_alt_m.astype(np.float32) - float(min_clearance_m))
        )
        # 近站库点不参与遮挡种子，避免站址 DEM 微差沿径向全灭
        near = sweep.range_m < float(min_range_m)
        if near.any():
            blocked = blocked.copy()
            blocked[:, near] = False
        if propagate_along_ray:
            # axis=1 为库点方向（近→远）
            blocked = np.logical_or.accumulate(blocked, axis=1)
        return blocked

    # -- 单仰角质控 --------------------------------------------------------

    def _exclude_texture(self, sweep, excluded, field_name, thresh, window):
        """沿径向纹理高于 ``thresh`` 的库点并入 ``excluded``。

        窗内没有有效点、纹理算不出来（NaN）的库点**不剔除**：缺该场不构成杂波证据，
        反射率有效的库点不应仅因 KDP/ΦDP 缺测而丢失。
        """
        if field_name not in sweep.fields:
            return excluded
        tex = self.texture_along_ray(sweep.fields[field_name], window)
        with np.errstate(invalid="ignore"):
            return excluded | (tex > float(thresh))

    def _qc_sweep(self, sweep: PolarSweep, dem_arrays, freq_hz) -> np.ndarray:
        """对单个仰角做极坐标质控，原地写入新增场，返回剔除掩膜。"""
        fields = sweep.fields
        refl = fields[self.refl_field]

        # 1) 无效 / 缺测库
        excluded = ~np.isfinite(refl)

        # 2) 反射率阈值：过弱偏噪/地物，过强常为异常（缺测在上一步已剔除，下同）
        with np.errstate(invalid="ignore"):
            excluded |= refl < self.min_refl_dbz
            excluded |= (refl < 0.0) | (refl > self.max_refl_dbz)

        # 3) ρhv：降水区通常较高，低值多非气象回波
        if self.rho_field in fields:
            rho = fields[self.rho_field]
            with np.errstate(invalid="ignore"):
                excluded |= ~np.isfinite(rho) | (rho < self.min_rho)

        # 4) ZDR 联合（场缺失则自动跳过）
        if self.use_zdr and self.zdr_field in fields:
            zdr = fields[self.zdr_field]
            with np.errstate(invalid="ignore"):
                excluded |= ~np.isfinite(zdr) | (zdr < self.min_zdr_db) | (zdr > self.max_zdr_db)

        # 5) ΦDP / KDP 纹理杂波
        if self.use_phidp_texture:
            excluded = self._exclude_texture(
                sweep, excluded, self.phidp_field,
                self.phidp_texture_thresh, self.phidp_texture_window,
            )
        if self.use_kdp_texture:
            excluded = self._exclude_texture(
                sweep, excluded, self.kdp_field,
                self.kdp_texture_thresh, self.kdp_texture_window,
            )

        # 6) DEM 波束遮挡（有 dem 才做）
        if dem_arrays is not None:
            excluded |= self.compute_beam_blockage_mask(
                sweep, *dem_arrays,
                min_clearance_m=self.blockage_clearance_m,
                min_range_m=self.blockage_min_range_m,
            )

        # 7) 衰减订正：在门控之后估 A（Z-PHI），订正 Z；要输出差分衰减相关场时再订正 ZDR
        #    （斑点前，使碎斑清理作用在订正场上）。两者互相独立，共用同一次 Z-PHI 结果。
        has_phidp = self.phidp_field in fields
        do_z = self.use_attenuation_correction and has_phidp
        do_zdr = self.correct_zdr_attenuation and has_phidp and self.zdr_field in fields
        if do_z or do_zdr:
            ah, pia_raw = self._zphi_ah_pia(
                refl,
                fields[self.phidp_field],
                excluded,
                sweep.range_m,
                sweep.gate_alt_m,
                freq_hz=freq_hz,
                fzl_m=self.attenuation_fzl_m,
                doc=self.attenuation_doc,
            )
            if do_z:
                spec_at, pia, cor_z = self._mask_zphi(
                    np.asarray(refl, dtype=np.float64), ah, pia_raw, excluded
                )
                fields[self.spec_at_field] = spec_at
                fields[self.pia_field] = pia
                fields[self.corr_refl_field] = cor_z
                if self.replace_refl_with_corrected:
                    # 订正后的 Z 作为后续 QPE 主反射率
                    fields[self.refl_field] = cor_z.copy()
            if do_zdr:
                spec_diff, pida, cor_zdr = self.attenuation_diff_zphi(
                    ah,
                    fields[self.zdr_field],
                    excluded,
                    sweep.range_m,
                    freq_hz=freq_hz,
                    zdr_offset_db=self.zdr_offset_db,
                )
                fields[self.spec_diff_at_field] = spec_diff
                fields[self.pida_field] = pida
                fields[self.corr_zdr_field] = cor_zdr

        # 8) 斑点放最后：在前述掩膜基础上清残余碎斑
        if self.despeckle:
            cur = fields[self.refl_field]
            with np.errstate(invalid="ignore"):
                valid = ~excluded & np.isfinite(cur) & (cur >= self.min_refl_dbz)
            excluded = excluded | self.despeckle_mask(
                valid, self.despeckle_size, azimuth=sweep.azimuth
            )

        # 9) 掩膜写回：剔除库点置 NaN（网格化前不渗入）
        if self.apply_mask:
            names = (
                self.mask_fields
                if self.mask_fields is not None
                else [n for n in _DEFAULT_MASK_FIELDS if n in fields]
            )
            for name in names:
                if name in fields:
                    arr = fields[name].copy()
                    arr[excluded] = np.nan
                    fields[name] = arr
        return excluded

    # -- 网格化：质控后的极坐标扫描 → 六维经纬网格 ---------------------------

    def _sweeps_field_to_volume(
        self, sweeps, field_name: str, radar_file, product: str
    ) -> xr.DataArray:
        """质控后极坐标扫描的一个场 → 全仰角 meteva 体扫网格。

        网格变量名为产品名 ``product``，``attrs["standard_name"]`` 为场的全称。
        被质控剔除的库点已写成 NaN，最近邻取到 NaN 则该格为 NaN，不渗入网格。
        """
        if not sweeps or any(field_name not in s.fields for s in sweeps):
            raise KeyError(f"sweeps have no field {field_name!r}")
        standard_name, units = FIELD_META.get(field_name, (field_name, "1"))
        layers = [
            {
                "data": s.fields[field_name],
                "lon": s.gate_lon,
                "lat": s.gate_lat,
                "elevation_deg": s.elevation_deg,
                "range_max_m": float(np.nanmax(s.range_m)) if s.range_m.size else 0.0,
            }
            for s in sweeps
        ]
        return layers_to_meteva_volume(
            layers, radar_file, out_name=product, units=units,
            resolution=self.resolution, standard_name=standard_name,
        )

    def _product_field(self, product: str) -> str:
        """网格化产品名 → 极坐标扫描中的场名（随构造时自定义的场名而变）。"""
        return {
            "REF": self.refl_field,
            "ZDR": self.zdr_field,
            "RHO": self.rho_field,
            "KDP": self.kdp_field,
            "PHI": self.phidp_field,
            "ATT": self.spec_at_field,
            "PIA": self.pia_field,
            "REF_COR": self.corr_refl_field,
            "ADP": self.spec_diff_at_field,
            "PIDA": self.pida_field,
            "ZDR_COR": self.corr_zdr_field,
        }[product]

    def _gridify_sweeps(self, sweeps, radar_file) -> tuple[dict, dict]:
        """各产品 → ``(levels, volumes)``：指定仰角单层网格与全体扫网格（缺场跳过；键为产品名）。"""
        volumes: dict = {}
        levels: dict = {}
        for product in self.grid_fields:
            name = self._product_field(product)
            if not sweeps or any(name not in s.fields for s in sweeps):
                continue
            vol = self._sweeps_field_to_volume(sweeps, name, radar_file, product)
            volumes[product] = vol
            levels[product] = select_grid_level(vol, self.sweep)
        return levels, volumes

    # -- 入口 --------------------------------------------------------------

    def process(self, radar_path, dem=None) -> PolarQCResult:
        """读入各仰角、极坐标质控、六维网格化。

        Parameters
        ----------
        radar_path :
            雷达基数据文件路径（``str`` 或 ``Path``）。
        dem :
            可选 meb 高度网格（米）。传入则做波束遮挡；省略则跳过。
        """
        radar_file = StandardDataLite(str(radar_path))
        sweeps = self._load_sweeps(radar_file)
        if self.refl_field not in sweeps[0].fields:
            raise KeyError(f"radar has no field {self.refl_field!r}")
        if self.correct_zdr_attenuation:
            missing = [n for n in (self.phidp_field, self.zdr_field) if n not in sweeps[0].fields]
            if missing:
                raise KeyError(
                    f"ZDR 差分衰减订正需要 {self.phidp_field!r} 与 {self.zdr_field!r}，"
                    f"基数据缺少 {missing}"
                )

        dem_arrays = None
        if dem is not None:
            dem_arrays = self.dem_grid_to_arrays(dem)
            self.ensure_dem_covers_sweeps(sweeps, dem_arrays[1], dem_arrays[2])

        freq_hz = radar_frequency_hz(radar_file)
        excluded = [self._qc_sweep(s, dem_arrays, freq_hz) for s in sweeps]

        levels, volumes = self._gridify_sweeps(sweeps, radar_file)
        return PolarQCResult(
            levels=levels,
            volumes=volumes,
            sweeps=sweeps,
            excluded=excluded,
        )
