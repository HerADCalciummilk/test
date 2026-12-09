# 雷达降水定量反演QPE

## 基本信息

- 算法名称：`radar_qpe_retrieval`
- 原始路径：`D:\workspace\pyart_nimm\qpe`
- 算法类型：`01obs_adustment`
- 贡献人：郭云谦、王亭波

## 算法功能

该算法从 Py-ART 的定量降水估算逻辑迁移而来，面向雷达网格数据执行 QPE 降水率反演；同包提供基数据解析、极坐标质控和六维经纬网格化（不依赖 cinrad / Py-ART），前处理输出直接作为 QPE 的输入。算法以 `meteva_base.grid_data` 风格的 `xarray.DataArray` 为输入输出，支持反射率、KDP、比衰减和水凝物分类等多种雷达变量，输出降水率网格，通常单位为 `mm/h`。

## 主要方法

- `est_rain_rate_z`：基于反射率和幂律 Z-R 关系估算降水率。
- `est_rain_rate_zpoly`：基于反射率多项式经验关系估算降水率。
- `est_rain_rate_kdp`：基于 KDP 估算降水率。
- `est_rain_rate_a`：基于比衰减估算降水率。
- `est_rain_rate_zkdp`：融合反射率和 KDP 估算降水率。
- `est_rain_rate_za`：融合反射率和比衰减估算降水率。
- `est_rain_rate_hydro`：结合水凝物分类、反射率和比衰减估算降水率。
- `ZtoR`：使用经典 `Z = aR^b` 关系反算降水率。

## 目录说明

| 类型 | 路径 | 说明 |
| --- | --- | --- |
| 核心源码 | `src/qpe.py` | QPE 插件与算法函数（**meteva `grid_data` 网格**） |
| 内部工具 | `src/utils/_freq.py`、`src/utils/_grid.py` | 频率系数与网格重组装 |
| 插件基类 | `utils/base_plugin.py` | BasePlugin / PostProcessingPlugin |
| CLI（主） | `cli/radar_qpe_retrieval_cli.py` | QPE 统一入口（网格进、网格出） |
| CLI（次） | `cli/radar_qpe_retrieval_qc_cli.py`、`cli/radar_qpe_retrieval_grid_cli.py` | `cli=qc` 质控、`cli=grid` 无质控网格化 |
| 插件 | `src/radar_qc.py`、`src/radar_grid.py` | `PolarRadarQCPlugin`、`RadarGridPlugin` |
| 解析与网格工具 | `src/utils/standard_data.py`、`polar_grid.py`、`grid_2d.py` | 基数据解析、极坐标转经纬网格 |
| 网格落盘 | `utils/grid_io.py` | `save_meteva_grid_to_netcdf` |
| 测试 | `test/` | 单元测试、插件、CLI |
| 文档 | `docs/qpe.md`、`docs/基数据质控与网格化.md` | QPE 原始算法说明；质控与网格化说明 |
| notebook | `nbs/qpe.ipynb` | 示例 |
| 资源 | `resource/` | `conf.ini`；`sample/` 为 ShowDoc 示例用数据（Z9010 基数据、DEM、CMPAS 实况，示例输出也写在此） |

## 插件入口

| 插件 | 模块 | 输入 | 输出 |
| --- | --- | --- | --- |
| `QPEPlugin` | `src/qpe.py` | meteva 风格网格（REF/KDP 等） | 降水率网格 |
| `PolarRadarQCPlugin` | `src/radar_qc.py` | 基数据文件路径（可选 DEM） | 质控后六维网格：`levels`（指定仰角）与 `volumes`（全仰角），按场名索引；默认含 reflectivity / KDP / 比衰减，其它要素由 `grid_fields` 指定 |
| `RadarGridPlugin` | `src/radar_grid.py` | 基数据文件路径 | 无质控六维经纬网格 |

质控与网格化的说明见 `docs/基数据质控与网格化.md`。命令行：`python -m diagnose_nowcast.radar_qpe_retrieval`（QPE）、`cli=qc`（质控）、`cli=grid`（网格化）。


`QPEPlugin` 通过 `method` 选择 `z`、`zpoly`、`kdp`、`a`、`zkdp`、`za`、`hydro`、`ztor` 等方法。

## 当前整理状态

当前阶段为原始算法整理至中间目录，尚未补充至正式算法仓库目录。

已完成：

- 自 `D:\workspace\pyart_nimm\qpe` 同步 src/、utils/、cli/、test/、docs/、nbs/（2026-07-13）。
- 导入路径已统一为中间目录模块名 `radar_qpe_retrieval`。
- 移除旧中间目录中 echo_class 等无关文件。
- 建立算法内 00log/、00temp/、NIMM_list.md、.gitignore。

待处理：

- 补充至 NIMM/01obs_adustment/ 时需将导入路径调整为仓库正式包路径。
- test_data 体量较大，正式入库前建议筛选必要小样例。
- resource/ 当前为空，正式补充时确认是否保留。
