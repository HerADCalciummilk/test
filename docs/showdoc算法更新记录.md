# 算法 ShowDoc 文档更新台账

> **用途**：跟踪各算法在 ShowDoc 上的文档修改与状态，回答"哪个算法的 ShowDoc 页要改 / 改了什么 / 改到哪一步"。
> **维护人**：王波圆　|　**建立日期**：2026-12-04　|　**最后更新**：2026-12-14（EMOS/SAMOS 插件示例入口）
> **线上对应**：ShowDoc 项目「NIIMM算法」中的[算法及showdoc文档进展清单](https://www.showdoc.com.cn/2598854776811541/11559060627554830)（内部页，不对外展示）。

本表是**文档侧的本地工作台账**：线上进展清单记录各算法的当前文档状态（四档 + 数据标签）；**第二节**跟踪「评估验证 / 检验结果」补写进度，完成后回写线上进展清单。

---

## 一、使用说明

| 项目 | 规则 |
| --- | --- |
| 状态 | `待更新` → `进行中` → `已更新`；确认不写评估验证的记 `不适用`（完成列仍勾 `☑`） |
| 完成 | 完成后把 `☐` 改为 `☑`，并视需要同步线上进展清单 |
| 涉及页面 | 默认 `插件页 + CLI 页`（Skill：CLI 写完整检验表；插件页可贴同一份汇总并链 CLI） |
| 验证类型 | `耗时` / `检验` / `检验+耗时` / `不适用`；表内为**按类别预填的建议**，逐项补写前可改 |
| 算法范围 | 对齐[算法清单](https://www.showdoc.com.cn/2598854776811541/11559060627551917)全部 **49** 项（含 8ancillary） |
| **只记最终结果** | **变更记录与台账要点只写定稿内容**，不记中途试错/反复微调；**禁止流水账** |

**验证类型（按类别建议，可逐项改）**

| 类别 | 建议 |
| --- | --- |
| 0 语义与时空标准化 | 耗时 |
| 1 生成、诊断与外推 | 检验+耗时 |
| 2 时空映射(降尺度) | 检验 |
| 3 概率构造 / 4 单来源校准 / 5 多源融合 / 6 跨时效无缝隙 / 7 一致性调整 | 检验 |
| 8 辅助函数 | 辅助场生成与纯工具均可 `不适用`（本轮：`generate_*` 三包不写评估/耗时） |

---

## 二、本轮台账：补充评估验证（对齐算法清单 49 项）

> 主题：在已有插件/CLI 页上补「评估验证」（处理耗时）和/或「检验结果」（订正前/后 bias·RMSE 等）。逐项在你监督下补写；**不要**无数据时硬编指标。  
> **划分**（务必分开看，勿把「线上原有」算进本轮补写）：

| 划分 | 含义 |
| --- | --- |
| **本轮补写** | 按本台账开写后，监督下**新写或改写**了「评估验证 / 检验结果」 |
| **线上原有** | 开本台账前页面**已有**评估/检验相关节；本轮**未改**该评估内容（仅台账登记） |
| **不适用** | 确认不写评估验证 |
| **暂缓** | 缺样例/缺包/UNC/本轮明确跳过 |
| **待更新** | 有条件可继续补，尚未动 |

> 进度：本轮补写 **9**｜线上原有 **11**｜不适用 **10**｜暂缓 **16**｜待更新 **3**（`#27 gust_factor` 格点实况/HRCLDAS 暂搁）。

### 2.1 本轮补写（已完成）

| 序号 | 类别 | 算法（包名） | 验证类型 | 台账要点 | 完成 |
| --- | --- | --- | --- | --- | --- |
| 2 | 0standardize | `interpolation_grid_grid` | 耗时 | 0.1°→0.01°：nearest 0.040 / conservative 0.160 / linear 0.231 / cubic 1.019 / landsea bilinear 0.411 s | ☑ |
| 4 | 0standardize | `interpolation_grid_station` | 耗时 | 601×801→10000 站：nearest 0.005 / linear 0.006 / cubic 0.020 s | ☑ |
| 5 | 1diagnose_nowcast | `fy4b_argi_l1_decoder` | 耗时+一致性 | 6 景批量中位 2.687 s；00–05×CH01/02/07/09/13 vs `sample/nc` 浮点误差内一致 | ☑ |
| 8 | 1diagnose_nowcast | `radar_echo_classification` | 耗时 | Steiner 240×240 中位 177 s；Hydroclass 400×400 中位 0.749 s | ☑ |
| 11 | 1diagnose_nowcast | `stormcast_predict` | 检验+耗时 | 起报 202609170600：插件 rh/temp/wind 约 0.65–0.68 s；CLI rh@0.01° 约 68 s；域内 18 时效 mean RMSE rh 5.15 / temp 1.13 / wind 0.58 | ☑ |
| 23 | 3probability | `time_lagging` | 耗时 | 无检验口径；601×801 两起报：插件 0.020 s，CLI 含读盘写盘约 0.182 s | ☑ |
| 32 | 4calibrate | `unet3d` | 耗时 | 起报 2026091312 day1 `temp` CUDA：插件 32.3 s；CLI（读+推理+写 NC）297.8 s；数值检验暂缓 | ☑ |
| 7 | 1diagnose_nowcast | `optical_flow_nowcast` | 检验+耗时 | 分层各 1 窗：稀疏 A1（0820）+ 组织 B1（0720）；CLI 四外推；插件另含 Lagrangian（仅 Lsqr）；稀疏 Steps 最优；组织 Linda 最优；Lagrangian Δrmse 约 −0.031/−0.083 | ☑ |
| 28 | 4calibrate | `kalman_element_forecast_correction` | 检验 | 批量 `SWVL,STL`；STL10 mean_rmse 6.296→2.100（Δ−4.197 ℃）；SWVL10 0.106→0.031（Δ−0.075）；汇总 20260625–0630 | ☑ |

### 2.2 线上原有（本轮未改评估内容）

| 序号 | 类别 | 算法（包名） | 验证类型 | 台账要点 | 完成 |
| --- | --- | --- | --- | --- | --- |
| 3 | 0standardize | `interpolation_station_grid` | 耗时 | 已有「评估验证」（10000 站→格点） | ☑ |
| 9 | 1diagnose_nowcast | `radar_qpe_retrieval` | 检验+耗时 | 已有「检验结果」（相对 CMPAS） | ☑ |
| 12 | 2downscale | `orographic_nwp_3d_downscaling` | 检验 | 已有「检验结果」（mean_rmse / Δrmse） | ☑ |
| 13 | 2downscale | `orographic_precipitation_downscaling` | 检验 | 已有「检验结果」 | ☑ |
| 14 | 2downscale | `orographic_temperature_downscaling` | 检验 | 已有「检验结果」（模板页） | ☑ |
| 15 | 2downscale | `orographic_wind_downscaling` | 检验 | 已有「检验结果」 | ☑ |
| 16 | 2downscale | `time_split_linear` | 检验 | 已有「检验结果」 | ☑ |
| 19 | 3probability | `probability_reliability_correction` | 检验 | 已有「检验结果」 | ☑ |
| 30 | 4calibrate | `simple_bias_correction` | 检验 | 已有「检验结果」 | ☑ |
| 31 | 4calibrate | `station_height_difference_correction` | 检验 | 已有「检验结果」 | ☑ |
| 41 | 7consistency | `grid_stat_merge` | 检验 | 已有「检验结果」 | ☑ |

### 2.3 不适用

| 序号 | 类别 | 算法（包名） | 台账要点 | 完成 |
| --- | --- | --- | --- | --- |
| 6 | 1diagnose_nowcast | `feels_like_temperature` | 诊断派生；耗时统计意义有限；已删插件/CLI「评估验证」耗时节（本轮判定） | ☑ |
| 18 | 3probability | `neighbourhood_probability_processing` | 邻域处理无实况检验口径；耗时无代表性格点时意义有限（本轮判定） | ☑ |
| 21 | 3probability | `threshold_probability_conversion` | 阈值转换无实况检验口径；耗时统计意义有限；已删插件/CLI「评估验证」耗时节（本轮判定） | ☑ |
| 43 | 8ancillary | `generate_ancillary` | 辅助场生成；无业务检验口径，耗时统计意义有限（本轮判定） | ☑ |
| 44 | 8ancillary | `generate_derived_solar_fields` | 太阳派生场生成；无业务检验口径，耗时统计意义有限（本轮判定） | ☑ |
| 45 | 8ancillary | `generate_orographic_smoothing_coefficients` | 地形平滑系数生成；无业务检验口径，耗时统计意义有限（本轮判定） | ☑ |
| 46 | 8ancillary | `multipro_plugin` | 并行工具 | ☑ |
| 47 | 8ancillary | `data_distribute_pulgin` | 数据分发工具 | ☑ |
| 48 | 8ancillary | `data_prepare_plugin` | 检验数据准备工具 | ☑ |
| 49 | 8ancillary | `db_trans` | 强度变换工具 | ☑ |

### 2.4 暂缓

| 序号 | 类别 | 算法（包名） | 验证类型（建议） | 台账要点 | 完成 |
| --- | --- | --- | --- | --- | --- |
| 1 | 0standardize | `coordinate_projection_transform` | 耗时 | 样例 m4 未入库 | ☐ |
| 10 | 1diagnose_nowcast | `radar_wind_dealiasing` | 耗时 | 本轮跳过 | ☐ |
| 17 | 3probability | `emos_probability_calibration` | 检验 | 缺 `resource/emos_input` | ☐ |
| 20 | 3probability | `samos_probability_calibration` | 检验 | 同 emos：缺页面示例大样（本轮跳过） | ☐ |
| 22 | 3probability | `quantile_regression_random_forest` | 检验 | 本地无数据（本轮跳过） | ☐ |
| 24 | 4calibrate | `frequency_matching_rain01` | 检验 | 与 `#25/#26` **同批**（全量梳理完再统一补数据）；代码核实：1h QPF FM（R01，1–48h/步1，块内光流），非仅换时效后缀 | ☐ |
| 25 | 4calibrate | `frequency_matching_rain03` | 检验 | 同 `#24/#26` 同批；代码核实：3h FM（R03，3–252h/步3，默认不跑光流，meteva I/O） | ☐ |
| 26 | 4calibrate | `frequency_matching_rain24` | 检验 | 同 `#24/#25` 同批；代码核实：24h TP 订正（36–252h，plugin JSON，`match_mode` 双后端）；插件/CLI 无独立评估节 | ☐ |
| 34 | 5multi_blend | `multi_rain_mait01_blending` | 检验 | 依赖 UNC/共享盘 | ☐ |
| 35 | 5multi_blend | `multi_rain_mait03_blending` | 检验 | 全量 test_data 过大/UNC | ☐ |
| 36 | 5multi_blend | `multi_rain_mait24_blending` | 检验 | 缺可计时全链路样例 | ☐ |
| 38 | 5multi_blend | `wind_fft_blending` | 检验 | resource 无风场 | ☐ |
| 39 | 6seamless | `linear_scd_multi_time_fusion` | 检验 | 无个例 NC | ☐ |
| 40 | 6seamless | `steps_multi_time_fusion` | 检验 | 无融合输入场 | ☐ |
| 42 | 7consistency | `weather_phenom_grid_12h` | 检验 | 无多要素 NC 样例 | ☐ |
| 27 | 4calibrate | `gust_factor` | 检验 | 暂搁：HRCLDAS/RT/CHN/TMIN 仅见 WIND、未见格点 GUST；站点 hold-out 可用但未写页 | ☐ |

### 2.5 待更新（可继续推进）

| 序号 | 类别 | 算法（包名） | 验证类型（建议） | 台账要点 | 完成 |
| --- | --- | --- | --- | --- | --- |
| 29 | 4calibrate | `ots_fzmos_rain` | 检验 | 有 EC 演示；全链路缺 obs → 口径待确认 | ☐ |
| 33 | 4calibrate | `sklearn_code` | 检验 | 有 `resource/data`（无 sample/）；可 hold-out。须避开 conf 默认「TEM→TEM」泄漏；插件页特征集 RF 试跑 predict 窗 Δrmse≈−0.27 ℃ | ☐ |
| 37 | 5multi_blend | `multi_rain_TCH_blending` | 检验 | 有 `sample/verify_out`；可复述检验表 | ☐ |

---

## 三、改完页后的收尾（与线上清单同步）

每完成一个算法的评估验证补写，按以下顺序收尾：

1. **自检**：节名与表式（耗时表 / 检验汇总+逐日）、数字来自本次计算、插件页若贴检验则仅汇总并链 CLI；禁止抄模板数字、禁止在正文写「自建/合成」。
2. **回写线上进展清单**（若该算法状态/数据标签需变）：更新对应行；页首「核对（日期）」段可追加一句。
3. **回写本台账**：该行状态改为 `已更新`、完成列改为 `☑`，并更新文首「最后更新」日期。
4. **核对**：本表序号与[算法清单](https://www.showdoc.com.cn/2598854776811541/11559060627551917) 1–49 一致。

---

## 四、变更记录

> 写法：**一条 = 一批定稿**。中途调整不入表；读者应能从条目直接知道「现在线上/模板是什么样」，而不是改页过程。

| 日期 | 变更内容 | 操作人 |
| --- | --- | --- |
| 2026-12-14 | `emos_probability_calibration` / `samos_probability_calibration` 插件页：对外入口与框架改为 `EmosProbabilityCalibrationPlugin` / `SamosProbabilityCalibrationPlugin`（SAMOS 仍保留 `train_gams`）；使用示例方法调用改为插件 `.process(task=...)`，print 输出与附图未改 | 王波圆 |
| 2026-12-12 | `threshold_probability_conversion`：插件路径改 `resource/sample`；CLI 示例由合成降水改为与插件同口径 EC 2m 气温（阈值 5/10/15 + `fuzzy_factor=0.8`），重出 1×3 图 | 王波圆 |
| 2026-12-12 | `kalman_element_forecast_correction` CLI 页：对外入口改为 `kalman_element_forecast_correction_cli.py`；示例演示 ME+Fix 完整流程（`resource/sample` 0624–0625，2×2）；批量改用 `resource/data`；插件页路径同步为 sample | 王波圆 |
| 2026-12-12 | `kalman_element_forecast_correction` 插件页：KalmanME 补 1×3（预报/实况/ME）；KalmanFix 改为用上一日 ME 订正次日预报，贴 2×2（待订正/ME/订正输出/实况） | 王波圆 |
| 2026-12-12 | `kalman_element_forecast_correction`：`resource/sample` 真实 STL/CLDAS；插件+CLI 示例/批量；检验 STL10 20260625–0630 Δrmse −4.197 ℃；进展页改真实业务数据 | 王波圆 |
| 2026-12-12 | `feels_like_temperature` / `threshold_probability_conversion`：删除插件+CLI「评估验证」耗时节，台账改 **不适用** | 王波圆 |
| 2026-12-12 | `generate_ancillary` / `generate_derived_solar_fields` / `generate_orographic_smoothing_coefficients` 评估验证标 **不适用**（无业务检验口径；耗时统计意义有限） | 王波圆 |
| 2026-12-11 | `orographic_wind_downscaling` CLI：补 `roughness_cli`（`cli=roughness`）；批量改为全国辅料+`InterpGg(linear)`、订正不裁窗，作图/检验再裁 33–36°N/107–112°E；预置色表；检验 mean_bias 0.759→0.676、mean_rmse 1.239→1.267 | 王波圆 |
| 2026-12-11 | `orographic_wind_downscaling` 插件页示例改组合图：RoughnessCalculation 2×2；RoughnessCorrection 辅料 2×2 + 订正前/后/实况 1×3 + hc 单图；检验汇总与 CLI 对齐 | 王波圆 |
| 2026-12-12 | 应用场景「地形精细化格点」风速段：补 `RoughnessCalculation`；示意改订正前/后/实况 1×3（与插件页一致）；路径说明同步 | 王波圆 |
| 2026-12-12 | 应用场景「地形精细化格点」近地面三维：入口由旧 `FastRefineInterpPlugin` 改为 `SpatialInterpPlugin` / `MaxMinPlugin` / `TimeInterpPlugin` / `BestEtaPlugin`（与插件页一致） | 王波圆 |
| 2026-12-11 | `frequency_matching_rain01/03/24` 合并暂缓：全量梳理完再统一补数据；代码核实三者非仅换累计时效（时效范围/光流策略/I/O/架构均不同） | 王波圆 |
| 2026-12-11 | 更正：`frequency_matching_rain24` 曾误归「线上原有」（无独立评估节）；现随 01/03 一并暂缓 | 王波圆 |
| 2026-12-09 | `interpolation_grid_station` 评估验证耗时改与 SG 同口径：**10000** 站（601×801 源场）；nearest 0.005 / linear 0.006 / cubic 0.020 s | 王波圆 |
| 2026-12-09 | 分拣待补评估验证：缺样例/缺包/UNC 共 14 项标「暂缓」；`interpolation_grid_grid` 插件+CLI 补「评估验证」耗时表（0.1°→0.01°，四 method + landsea bilinear） | 王波圆 |
| 2026-12-08 | **第二节台账主题切换**：原「2026-12 代码重构」任务表替换为「补充评估验证」跟踪表（对齐算法清单 49 项）；按类别预填验证类型；已有检验/评估验证的标已更新，纯工具标不适用 | 王波圆 |
| 2026-12-04 | 建立台账，按 12-04 会议内容预填本轮 16 项 ShowDoc 修改任务 | 王波圆 |
| 2026-12-04 | **模板页定稿**（`orographic_temperature_downscaling` 插件页 + CLI 页）：基础信息算法类别中英双语、去掉预报类型；使用示例「数据读取 / 算法调度 / 结果展示」三大模块（读与调度分块）；CLI「怎么跑」与示例注释约定；组合图用 `creat_axs`+`add_mesh`（马赛克体现分辨率，降尺度必用；`add_contourf` 为填色更平滑）；CLI 贴 1×3 / 2×2 组合附图。Skill（`nimm-algo-showdoc`）与模板对齐上述约定 | 王波圆 |
| 2026-12-04 | 类别 6 英文 slug：`6leadtime_blend` → **`6seamless`**（说明 / 算法清单 / 进展清单 / 两类融合插件页正式目录规划；skill `categories.md` 同步） | 王波圆 |
| 2026-12-07 | **示例排版统一**：全部算法插件页与 CLI 页（83 页，模板页除外）「使用示例」按「数据读取 → 算法调度（含 print）→ 结果展示（输出围栏 + 画图代码 + 贴图）」分块，三块注释补全到模板页的详细程度；CLI 页的「数据读取」块改为路径变量定义，`process(...)` 引用变量（路径值与原来一致）。图片、附件均未改动、未重新出图；进展清单未改。入口无读取代码的插件示例不编造读取代码，只补调度/结果标题与注释 | 王波圆 |
| 2026-12-07 | `interpolation_station_grid` CLI 对齐插件 `InterpSg` 并更新 CLI 页：参数去掉方法前缀（`effect_r` / `near_num` / `half_r` / `gaussian` / `model` / `r_list` 等），`near_num` 为共有参数、留空按方法取默认（idw 8 / kriging 20 / cressman 100），`conf.ini`、测试、文档、notebook 同步；CLI 页按现状重写（`method` 取代 `--module`，去掉 `idw_delta` / `total`，`process` 返回格点场），参数表补各方法默认值，示例 `effect_r=150`（千米）并改用绝对路径，贴图不变 | 王波圆 |
| 2026-12-07 | `quantile_regression_random_forest` CLI 页补读入实况 `truth_plane`；`samos_probability_calibration` 插件页调用阈值改为 `[283.1]`，与输出一致 | 王波圆 |
| 2026-12-07 | `frequency_matching_rain01` 插件页与 CLI 页：原版产品路径 `D:/Work/...` 改为 `resource/data/output/rain01/ecmwf_V2/...`，与本包产品路径同级 | 王波圆 |
| 2026-12-07 | `fy4b_argi_l1_decoder` 插件页与 CLI 页对齐新实现并改用真实样例：单文件入口始终返回各通道 `xr.Dataset`，给输出目录时同时写出 nc（批量只落盘，CLI 仅批量强制 `output_root`），CLI 签名与参数表按参数合并后的预设值重写，补充批量同一小时多景共用输出文件的保留规则；示例改用包内 `resource/sample/` 的真实 FY-4B 全盘 HDF（2025-12-31 00 UTC，CH02 反射率 + CH13 亮温，25°S–25°N、80–130°E，0.04°），重新出图；进展清单未改 | 王波圆 |
| 2026-12-07 | `fy4b_argi_l1_decoder` 插件页「FY4BatchLatLonChannelPlugin」与 CLI 页「批量调度示例」改用包内 `resource/sample/` 两份真实 HDF（2025-12-31 00、01 UTC，1050E）：`2025123100`–`2025123101`、CH02 + CH13、25°S–25°N / 80–130°E，print 输出为真实运行结果，读回 nc 画两个时次的 CH13 亮温（插件页、CLI 页共用同两张图）；CLI 页输出中的绝对路径以 `<包根目录>` 代替；进展清单未改 | 王波圆 |
| 2026-12-08 | **命名空间导入**：分类目录改为 PEP 420 后，ShowDoc 示例统一为 `from/python -m {类别}.{包名}`、`python -m ancillary.utils.nimm_cli`、`cd <仓库根>`；模板页、顶层说明/CLI说明/测试数据说明、各算法插件/CLI 页已批量替换；skill 已对齐。补扫示例短模块/相对导入：`from interp_*_plugin` / `from cli.*` / `from src.*` / 裸 `from {包名} import` 已改为 `{类别}.{包名}...`（如 `interpolation_grid_grid`、`interpolation_station_grid`、`station_height_difference_correction`、相关 CLI 与 CLI使用说明） | 王波圆 |
| 2026-12-08 | 顶层「CLI使用说明」按本地 `CLI组织说明.md` 整页同步：PEP 420 命名空间布局、`from/python -m <类别>.<包名>`、`ancillary.utils.nimm_cli` 短名调度、`00_blend` 例外与四级合参说明 | 王波圆 |
| 2026-12-09 | `fy4b_argi_l1_decoder` 插件页 + CLI 页补「评估验证」：2 景 HDF（CH02+CH13，与示例同：25°S–25°N / lon_half=25）批量中位耗时 1.094 s；全盘 0.04° 重解码与包内 `resource/sample/nc` 对照 | 王波圆 |
| 2026-12-09 | `feels_like_temperature` 插件页 + CLI 页补「评估验证」耗时：151×201 风寒 0.008 s / 体感 0.018 s；CLI 含四场读盘约 0.134 s | 王波圆 |
| 2026-12-09 | `radar_echo_classification` 插件页 + CLI 页补「评估验证」耗时：Steiner（Z9010 240×240）中位 177 s；Hydroclass（MLL 400×400）中位 0.749 s | 王波圆 |
| 2026-12-09 | `emos_probability_calibration` 评估验证暂缓（缺 `emos_input`）；删除易歧义的 `resource/showdoc_demo` 16×16 小样 | 王波圆 |
| 2026-12-09 | `fy4b_argi_l1_decoder` 一致性表扩至 CH01/02/07/09/13（`2025123100` vs 本地 HDF）；`sample/nc` 已有 00–05，多景耗时仍待 HDF | 王波圆 |
| 2026-12-09 | `fy4b_argi_l1_decoder` 评估验证按 6 景 HDF 更新：批量中位 2.687 s；00–05×五通道 vs `sample/nc` 均浮点误差内一致 | 王波圆 |
| 2026-12-09 | `neighbourhood_probability_processing` 评估验证标 **不适用**（邻域处理无实况检验口径；耗时无代表性格点时意义有限） | 王波圆 |
| 2026-12-09 | `radar_wind_dealiasing` 评估验证本轮跳过，台账标暂缓 | 王波圆 |
| 2026-12-09 | 第二节台账按划分拆表：**本轮补写** / **线上原有** / 不适用 / 暂缓 / 待更新（避免与开台账前已有评估混计） | 王波圆 |
| 2026-12-09 | `samos_probability_calibration` 同 emos，评估验证本轮跳过，台账改暂缓 | 王波圆 |
| 2026-12-09 | `threshold_probability_conversion` 插件+CLI 补「评估验证」耗时（无检验）：101×121 三阈值+fuzzy 插件 0.001 s / CLI 约 0.027 s | 王波圆 |
| 2026-12-09 | `time_lagging` 插件+CLI 补「评估验证」耗时（无检验）：601×801 两起报插件 0.020 s / CLI 含读盘写盘约 0.182 s | 王波圆 |
| 2026-12-09 | `quantile_regression_random_forest` 评估验证本轮跳过（本地无数据），台账改暂缓 | 王波圆 |
| 2026-12-09 | `stormcast_predict` / `unet3d` 台账要点更正：包在 `jiqixuexi` 侧已有输入/产品（或部份 obs），仍暂缓，待补配对实况后再做检验 | 王波圆 |
| 2026-12-09 | `stormcast_predict` 插件+CLI 按模板结构对齐（Mermaid 框架、蓝签名、参数表版式、怎么跑/优先级、批量示例）；评估验证暂缓 | 王波圆 |
| 2026-12-09 | `stormcast_predict` 补「评估验证」：起报 202609170600，插件 0.65–0.68 s，CLI rh@0.01° 约 68 s；检验域内 18 时效 mean RMSE rh 5.15% / temp 1.13°C / wind 0.58 m/s | 王波圆 |
| 2026-12-09 | `stormcast_predict` 插件+CLI 示例组合图改为 1×3：t0 实况 \| 预报 +60 min \| +60 min 同时刻实况（202609170700） | 王波圆 |
| 2026-12-10 | `stormcast_predict` 组合图子图标题改为写明时效（时效 0 / +60 min） | 王波圆 |
| 2026-12-10 | `stormcast_predict` 组合图子图标题改为具体时刻（202609170600 / 202609170700） | 王波圆 |
| 2026-12-10 | `unet3d` 补「评估验证」耗时：插件 32.3 s；CLI（读 GRIB+推理+写 NC）297.8 s；数值检验暂缓 | 王波圆 |
