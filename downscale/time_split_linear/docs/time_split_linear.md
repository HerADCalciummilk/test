# 预报时效拆分

## 基本信息

- 算法名称：`time_split_linear`
- 算法类型：预报场时间预处理
- 作者：cheny
- 时间：2024-04-15

## 算法实现原理

数值预报经常是 3 小时一帧，下游却要 1 小时或 10 分钟一帧。这个模块把粗时效沿时间插值成细时效。

它不做订正，也不改空间网格。只处理时间维。

## 算法功能

- `TimeSplitLinearPlugin`：对内存中的格点沿 `dtime` 或 `time` 插值。读文件不在插件里：CLI 模块级 `process` 内完成解析与 `read_multi_griddata` 读拼后再传入。`index` 默认 `dtime`。`index="time"` 时输入场已含多个起报时间，输出三元组是相对最早起报时间的偏移。`is_Min` 默认关闭；打开后输出坐标按分钟。沿 `dtime` 时，没有时效 0 就先补一帧全 0，已有时效 0 则保留原值，分钟输出再把源时效乘 60。沿 `time` 时不补这帧，预报时效也不变。插值方法默认 `slinear`，可用 `interp_method` 更换。可选传入 V 分量合成风速，或做差分。`delta` 为累计差分间隔：单位与 `is_Min` 一致（假=小时，真=分钟），不必等于 `output_fh` 步长；有值时差分后细场负值裁成 `0`（与是否写盘无关；瞬时场不要设：留空即不差分，写 `0` 会报错）。`index=time` 且分钟输出时，插件把分钟间隔换成小时再交给 `meb.change`。给出输出模板时，每个输出时效或每个输出起报时间写成一个 nc。分钟起报时间的模板要带 `FF`。分钟时效超过 999 时，路径模板用 `TTTT`。目标超出源坐标两端时按斜率外推。

多时效读拼不在本包插件内，见共用工具 `ancillary/utils/grid_combine.py`：

- `read_multi_griddata`：同一起报，沿 `dtime` 读拼（`TimeSplitLinearPlugin` CLI 读数用此函数；`index=time` 时 `is_ob=True`）
- `concat_griddata`：通用坐标并集拼接

时效三元组是 `[起点, 终点, 步长]`，终点包含在结果中。覆盖 0 到 72 小时时，3 小时输入写 `0,72,3`，1 小时输出写 `0,72,1`。`TimeSplitLinearPlugin` 打开分钟输出时，输入读数仍写小时，输出改写分钟：0 到 6 小时收成逐 10 分钟，输入写 `0,6,1`，输出写 `0,360,10`。沿起报时间把 00、01、02 时收成逐 30 分钟时，时效写 `0,0,1`，输出偏移写 `0,120,30`，并打开分钟输出。

从起报累计到该时效的序列，插值后仍是累计；再设 `delta=1`（小时输出）得到逐小时增量。近 3 小时合计需要先加回从起报开始的累计，再做这两步。

## 主要入口

- `src/time_split_linear_plugin.py`
  - `TimeSplitLinearPlugin.process(fcst: xr.DataArray, uv: xr.DataArray | None = None)`
- `cli/time_split_linear_cli.py`
  - `process(...)`：由 `@merge_params` 装饰的 CLI 核心，补齐参数、读数拼接并调用 `TimeSplitLinearPlugin`

通用读拼在共享目录 `ancillary/utils/grid_combine.py` 的 `read_multi_griddata`。`TimeSplitLinearPlugin` CLI 的 `process` 内：`index=dtime` 时 `is_ob=False`（一报多时效）；`index=time` 时 `is_ob=True`（多钟点沿 `time` 拼，`dtime=0`）。单个起报时间不会被扩成 12 小时。风速由 `meteva_base.u_v_to_speed_angle` 计算。插件基类来自 `utils.base_plugin.PostProcessingPlugin`。

## 目录说明

- `src/`：`TimeSplitLinearPlugin` 时效处理插件。
- `cli/`：对应 CLI 入口。
- `resource/conf.ini`：`[process]` 节的非空项。命令行未显式传入的参数先读 `config=` 指定的文件，再读此文件，最后用 `process` 签名上的默认值。
- `utils/`：多时效读取和拼接在上一级共享目录 `ancillary/utils/grid_combine.py`，由本包 `utils` 并入后以 `utils.grid_combine` 调用；参数合并由 `utils.merge_params` 的装饰器完成。
- `test/`：命令行参数合并、点数检查等测试。
- `nbs/`：方法说明、参数表和命令行示例 notebook。
- `docs/`：本说明。

## CLI 示例

在本包目录下执行。没写的参数先读 `config=` 指定的 ini，再读 `resource/conf.ini`，都没有再用 `process` 签名上的默认值。`input_fh`、`output_fh`、`input_fmt`、`time` 四项必填，合并后仍为空会报错。`delta=` 写成空值表示不差分，可以压过 ini 里的 `delta`。`TimeSplitLinearPlugin` 的 CLI 会进入模块级 `process`：读数、拼接后调用插件。

```bash
python -m cli input_fh=0,72,3 output_fh=0,72,1 input_fmt=<预报模板> time=2023070100
python -m cli input_fh=0,6,1 output_fh=0,360,10 is_min=true input_fmt=<预报模板> time=2023070100
python -m cli index=time input_fh=0,0,1 output_fh=0,120,30 is_min=true input_fmt=<预报模板> time=2023070100,2023070101,2023070102
```

插值方法默认 `slinear`，分钟输出默认关闭，插值轴默认 `dtime`（即 `process` 签名上的默认值，与插件一致）。

## 依赖与运行条件

实际拆分依赖 `meteva_base`、`xarray`、`numpy`、`pandas`，以及 `utils.base_plugin.PostProcessingPlugin`。命令行查看参数时不加载这些库。

## 当前限制

- 没有随包样例数据以外的业务样例说明；样例见 `resource/EC/APCP` 与 `nbs/`。
