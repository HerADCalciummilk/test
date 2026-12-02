# 雷达风场退模糊

## 基本信息

- 算法名称：`radar_wind_dealiasing`
- 原始路径：`D:\workspace\pyart_nimm\region_dealias`
- 算法类型：`01obs_adustment`
- 贡献人：郭云谦、王亭波

## 算法实现原理

该算法从 Py-ART 的区域连通关系退模糊逻辑迁移而来，面向多普勒雷达径向速度做 Nyquist 速度折叠订正。

输入采用 **极坐标套壳**：对外是 `meteva_base.grid_data` 六维 `xarray.DataArray`（维名仍为 `lat/lon`），对内语义是 ray×gate，不是真经纬网格。原因是核心连通合并依赖极坐标邻接；先插成规则经纬再退模糊会破坏拓扑。规则经纬仅可作为插件可选后处理输出。输出默认同为套壳体扫，并可附加门点经纬或重映射到规则经纬网格。

## 主要方法

| 方法 | 功能 |
| --- | --- |
| `dealias_region_based` | 基于区域连通关系的核心退模糊 |
| `RegionDealiasPlugin` | 插件封装，含地理后处理 |
| `GridGateFilter` | 门点过滤掩码构造 |
| `cli/radar_wind_dealiasing_cli.process` | 文件式 CLI 调用 |
| `cli/polar_volume_cli` | 极坐标体扫准备与校验 |

## 目录说明

| 类型 | 路径 | 说明 |
| --- | --- | --- |
| 核心源码 | `src/region_dealias.py`、`src/grid_gate_filter.py` | 插件类、核心算法与门控过滤 |
| 内部工具 | `src/utils/` | 区域求解、地理重映射、体扫辅助 |
| 插件基类 | `utils/base_plugin.py` | 本地 BasePlugin |
| CLI | `cli/radar_wind_dealiasing_cli.py`、`cli/polar_volume_cli.py` | 示例入口 |
| 测试 | `test/` | 单元测试与 CLI 测试 |
| 文档 | `docs/radar_wind_dealiasing.md` | 详细算法说明 |
| notebook | `nbs/radar_wind_dealiasing.ipynb` | 示例 |
| 资源 | `resource/` | 仅说明；样例未同步 |

## 当前整理状态

- 2026-10-13 自 `D:\workspace\pyart_nimm\region_dealias` 增量同步；导入统一为 `radar_wind_dealiasing`。
- 已去掉中间目录多余的 `utils/utils.py`（原目录已无，改用 `meb`）；已删包内脚手架。
- 未同步 `test_data/`；中间目录 pytest 33 passed；正式入库前需筛选必要小样例并调整 `NIMM` 包路径。

## 算法调用示例

在本包目录：

```text
python -m cli velocity_path=velocity.nc output_path=dealiased.nc
```

```python
from cli.radar_wind_dealiasing_cli import process

process(velocity_path="velocity.nc", output_path="dealiased.nc")
```
