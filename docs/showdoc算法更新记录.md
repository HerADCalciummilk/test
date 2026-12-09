# 算法 ShowDoc 文档更新台账

> **用途**：跟踪各算法在 ShowDoc 上的文档修改与状态，回答"哪个算法的 ShowDoc 页要改 / 改了什么 / 改到哪一步"。
> **维护人**：王波圆　|　**建立日期**：2026-12-04　|　**最后更新**：2026-12-08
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
| 8 辅助函数 | `generate_*` 偏耗时；`multipro` / `data_*` / `db_trans` 等纯工具 → 不适用 |

---

## 二、本轮台账：补充评估验证（对齐算法清单 49 项）

> 主题：在已有插件/CLI 页上补「评估验证」（处理耗时）和/或「检验结果」（订正前/后 bias·RMSE 等）。逐项在你监督下补写；**不要**无数据时硬编指标。  
> 线上已有内容（检索口径：`评估验证` / `## 检验结果` / `mean_rmse` / 明确检验展示）先标 `已更新`；纯工具标 `不适用`。

| 序号 | 类别 | 算法（包名） | 涉及页面 | 验证类型（建议） | 台账要点 / 线上现状 | 状态 | 完成 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0standardize | `coordinate_projection_transform` | 插件页 + CLI 页 | 耗时 | **暂缓**：样例 m4 未入库，无法复现 CLI 计时 | 暂缓 | ☐ |
| 2 | 0standardize | `interpolation_grid_grid` | 插件页 + CLI 页 | 耗时 | 线上已有「评估验证」（0.1°→0.01°：nearest 0.040 / conservative 0.160 / linear 0.231 / cubic 1.019 / landsea bilinear 0.411 s） | 已更新 | ☑ |
| 3 | 0standardize | `interpolation_station_grid` | 插件页 + CLI 页 | 耗时 | 线上已有「评估验证」（10000 站→格点参考耗时） | 已更新 | ☑ |
| 4 | 0standardize | `interpolation_grid_station` | 插件页 + CLI 页 | 耗时 | 线上已有「评估验证」（601×801→**10000** 站：nearest 0.005 / linear 0.006 / cubic 0.020 s） | 已更新 | ☑ |
| 5 | 1diagnose_nowcast | `fy4b_argi_l1_decoder` | 插件页 + CLI 页 | 耗时 | 有 HDF 样例；建议先 **耗时**（解码一致性非气象检验） | 待更新 | ☐ |
| 6 | 1diagnose_nowcast | `feels_like_temperature` | 插件页 + CLI 页 | 耗时 | 有 cli_input；无体感实况 → 建议先 **耗时** | 待更新 | ☐ |
| 7 | 1diagnose_nowcast | `optical_flow_nowcast` | 插件页 + CLI 页 | 检验+耗时 | **暂缓**：包内无降水序列样例 | 暂缓 | ☐ |
| 8 | 1diagnose_nowcast | `radar_echo_classification` | 插件页 + CLI 页 | 耗时 | 有样例 nc；建议先 **耗时**（分类 KGO 口径另议） | 待更新 | ☐ |
| 9 | 1diagnose_nowcast | `radar_qpe_retrieval` | 插件页 + CLI 页 | 检验+耗时 | 线上已有「检验结果」（相对 CMPAS） | 已更新 | ☑ |
| 10 | 1diagnose_nowcast | `radar_wind_dealiasing` | 插件页 + CLI 页 | 耗时 | 有 sweep 样例；无独立真值 → **只补耗时** | 待更新 | ☐ |
| 11 | 1diagnose_nowcast | `stormcast_predict` | 插件页 + CLI 页 | 检验+耗时 | **暂缓**：仓库无此包 | 暂缓 | ☐ |
| 12 | 2downscale | `orographic_nwp_3d_downscaling` | 插件页 + CLI 页 | 检验 | 线上已有「检验结果」（mean_rmse / Δrmse） | 已更新 | ☑ |
| 13 | 2downscale | `orographic_precipitation_downscaling` | 插件页 + CLI 页 | 检验 | 线上已有「检验结果」 | 已更新 | ☑ |
| 14 | 2downscale | `orographic_temperature_downscaling` | 插件页 + CLI 页 | 检验 | 线上已有「检验结果」（模板页） | 已更新 | ☑ |
| 15 | 2downscale | `orographic_wind_downscaling` | 插件页 + CLI 页 | 检验 | 线上已有「检验结果」 | 已更新 | ☑ |
| 16 | 2downscale | `time_split_linear` | 插件页 + CLI 页 | 检验 | 线上已有「检验结果」 | 已更新 | ☑ |
| 17 | 3probability | `emos_probability_calibration` | 插件页 + CLI 页 | 检验 | 有 cli_input+truth；可写检验（口径待你确认） | 待更新 | ☐ |
| 18 | 3probability | `neighbourhood_probability_processing` | 插件页 + CLI 页 | 检验 | **暂缓**：test_data 未同步 | 暂缓 | ☐ |
| 19 | 3probability | `probability_reliability_correction` | 插件页 + CLI 页 | 检验 | 线上已有「检验结果」 | 已更新 | ☑ |
| 20 | 3probability | `samos_probability_calibration` | 插件页 + CLI 页 | 检验 | 有 cli_input+truth；同 emos | 待更新 | ☐ |
| 21 | 3probability | `threshold_probability_conversion` | 插件页 + CLI 页 | 耗时 | 有样例；确定性转换 → 建议先 **耗时** | 待更新 | ☐ |
| 22 | 3probability | `quantile_regression_random_forest` | 插件页 + CLI 页 | 检验 | 合成 demo；检验措辞需避开「自建」表述 → 补前确认 | 待更新 | ☐ |
| 23 | 3probability | `time_lagging` | 插件页 + CLI 页 | 耗时 | 有样例 nc；建议先 **耗时** | 待更新 | ☐ |
| 24 | 4calibrate | `frequency_matching_rain01` | 插件页 + CLI 页 | 检验 | 有 sample/data+verify；对齐 rain24 可写检验（先改路径） | 待更新 | ☐ |
| 25 | 4calibrate | `frequency_matching_rain03` | 插件页 + CLI 页 | 检验 | **暂缓**：无完整模式/实况小样（仅 before/after 图） | 暂缓 | ☐ |
| 26 | 4calibrate | `frequency_matching_rain24` | 插件页 + CLI 页 | 检验 | 线上 CLI 已有检验/评分展示（含 verify 数据） | 已更新 | ☑ |
| 27 | 4calibrate | `gust_factor` | 插件页 + CLI 页 | 检验 | 有 sample/test_data；可写检验（路径需对齐） | 待更新 | ☐ |
| 28 | 4calibrate | `kalman_element_forecast_correction` | 插件页 + CLI 页 | 检验 | **暂缓**：无场数据 | 暂缓 | ☐ |
| 29 | 4calibrate | `ots_fzmos_rain` | 插件页 + CLI 页 | 检验 | 有 EC 演示/阈值 npz；全链路缺 obs → 口径待确认 | 待更新 | ☐ |
| 30 | 4calibrate | `simple_bias_correction` | 插件页 + CLI 页 | 检验 | 线上已有「检验结果」 | 已更新 | ☑ |
| 31 | 4calibrate | `station_height_difference_correction` | 插件页 + CLI 页 | 检验 | 线上已有「检验结果」 | 已更新 | ☑ |
| 32 | 4calibrate | `unet3d` | 插件页 + CLI 页 | 检验 | **暂缓**：仓库无此包 | 暂缓 | ☐ |
| 33 | 4calibrate | `sklearn_code` | 插件页 + CLI 页 | 检验 | 有 sample/data；可 hold-out RMSE（改 conf 路径） | 待更新 | ☐ |
| 34 | 5multi_blend | `multi_rain_mait01_blending` | 插件页 + CLI 页 | 检验 | **暂缓**：依赖 UNC/共享盘，无包内全链路样例 | 暂缓 | ☐ |
| 35 | 5multi_blend | `multi_rain_mait03_blending` | 插件页 + CLI 页 | 检验 | **暂缓**：全量 test_data 过大/UNC | 暂缓 | ☐ |
| 36 | 5multi_blend | `multi_rain_mait24_blending` | 插件页 + CLI 页 | 检验 | **暂缓**：缺可计时全链路样例 | 暂缓 | ☐ |
| 37 | 5multi_blend | `multi_rain_TCH_blending` | 插件页 + CLI 页 | 检验 | 有 `sample/verify_out`；可复述检验表，耗时暂缓 | 待更新 | ☐ |
| 38 | 5multi_blend | `wind_fft_blending` | 插件页 + CLI 页 | 检验 | **暂缓**：resource 无风场，外置 test_data | 暂缓 | ☐ |
| 39 | 6seamless | `linear_scd_multi_time_fusion` | 插件页 + CLI 页 | 检验 | **暂缓**：无个例 NC | 暂缓 | ☐ |
| 40 | 6seamless | `steps_multi_time_fusion` | 插件页 + CLI 页 | 检验 | **暂缓**：无融合输入场 | 暂缓 | ☐ |
| 41 | 7consistency | `grid_stat_merge` | 插件页 + CLI 页 | 检验 | 线上已有「检验结果」 | 已更新 | ☑ |
| 42 | 7consistency | `weather_phenom_grid_12h` | 插件页 + CLI 页 | 检验 | **暂缓**：无多要素 NC 样例；现象码难 RMSE | 暂缓 | ☐ |
| 43 | 8ancillary | `generate_ancillary` | 插件页 + CLI 页 | 耗时 | 有 cli_input；**只补耗时** | 待更新 | ☐ |
| 44 | 8ancillary | `generate_derived_solar_fields` | 插件页 + CLI 页 | 耗时 | 有 cli_input；**只补耗时** | 待更新 | ☐ |
| 45 | 8ancillary | `generate_orographic_smoothing_coefficients` | 插件页 + CLI 页 | 耗时 | 有地形样例；**只补耗时** | 待更新 | ☐ |
| 46 | 8ancillary | `multipro_plugin` | 插件页 | 不适用 | 并行工具，不写评估验证 | 不适用 | ☑ |
| 47 | 8ancillary | `data_distribute_pulgin` | 插件页 | 不适用 | 数据分发工具，不写评估验证 | 不适用 | ☑ |
| 48 | 8ancillary | `data_prepare_plugin` | 插件页 | 不适用 | 检验数据准备工具，本身不写评估验证 | 不适用 | ☑ |
| 49 | 8ancillary | `db_trans` | 插件页 + CLI 页 | 不适用 | 强度变换工具，不写评估验证 | 不适用 | ☑ |

> 进度快照：已更新 **13** + 不适用 **4** + **暂缓 14**（缺样例/缺包/UNC）+ 可推进约 **18**（优先耗时：#2/#4/#5/#6/#8/#10/#21/#23/#43–45；检验待确认：#17/#20/#24/#27/#29/#33/#37）。没思路的保持「暂缓」，有样例的在监督下逐项补。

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
