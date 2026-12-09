# 快速精细化插值算法说明

> 此文保留早期说明。当前用法见 [配置运行说明](配置运行说明.md)。

## 算法用途

`nimm_g_interp` 封装原 `g_interp` 快速精细化插值流程，用于基于模式场、
地形、站点或格点配置执行细网格/站点插值，以及可选的最优参数求解。

## 公开插件

公开类为 `FastRefineInterpPlugin`，位于 `src/fast_refine_interp_plugin.py`。
插件方法为 `process()`。

## 主要参数

- `work_dir`：业务运行目录，通常放置 `Fast_refine_interp_*.ini`。
- `root_path`：业务根目录，包含 `Parameter` 和 `lib`；不传时按旧规则推断。
- `model_region`：模式区域，例如 `EC_12P5KM`、`GRAPES_12P5KM`。
- `operation`：`i` 表示插值，`p` 表示求参，`ip` 表示两者都执行。
- `resolution`：`site`、`1km` 或 `5km`。
- `begin_date`：业务时间，格式 `YYYYMMDDHH`。

## 当前验证结论

原始代码可以完成语法编译；原始工程依赖当前工作目录和目录名
推断模式区域，改造后已支持通过插件和 CLI 显式传入。

完整业务运行仍依赖真实模式数据、地形数据、站点文件和配置路径。

## 历史成果展示

以下为此前归档的 2 米气温插值成果。

![FH006 原始 g_interp 格点场](figures/006_2t_g_interp_grid.png)

![FH006 nimm_g_interp 格点场](figures/006_2t_nimm_g_interp_grid.png)

![原始 g_interp 与 nimm_g_interp 的站点对比](figures/2t_original_vs_modified_bar.png)
