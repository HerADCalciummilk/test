**基础信息**
- **所属包**: `interpolation_station_grid`
- **插件页**: [interpolation_station_grid](https://www.showdoc.com.cn/2598854776811541/11559060627552458)
- **调度脚本**: `cli/interpolation_station_grid_cli.py`

本页是 CLI 使用说明；算法参数见插件页。样例为包内阵风站点 + `bg_fcst_idw` 背景（约 0.1°）。本包以单次 `method=` 调用为主，无批量调度节。

**参数优先级**（由高到低）：**显式传入**（命令行 `key=value` / `process(...)` 关键字）**>** **输入配置**（`config=` 指定的 ini 非空项）**>** **默认配置**（`resource/conf.ini` 非空项）**>** 代码预设默认值。空 ini 项不覆盖上层已给出的值。

**怎么跑**

（发版环境：本包已可导入。）

```bash
cd 00temp

python -m interpolation_station_grid key=value

python -m utils.nimm_cli interpolation_station_grid key=value
```

同包次入口在命令后加 `cli=脚本名`（去掉 `_cli`）。参数名与下面 `process` 签名一致，用 `key=value`。

`method` 省略则读 ini，预设 `idw`。`sta` 必填；`grid` / `background` 至少其一；`reprocess=true` 须 `background`。给出 `output` 则写格点 nc/m4（并打印 `写出 → 路径`），否则只 `print` 结果。包内相对路径按包根解析。Python 对外为 `process`，返回插值后的格点 `DataArray`。

| 子命令 | 脚本 | 说明 |
| --- | --- | --- |
| 无（`method=`） | `cli/interpolation_station_grid_cli.py` | `idw` / `gaussian` / `kriging` / `cressman`；`python -m cli` |

# interpolation_station_grid_cli

**调用插件**: `InterpSg`（按 `method` 选择 `InterpSgIdw` / `InterpSgGaussian` / `InterpSgKriging` / `InterpSgCressman`）

对外 Python 入口为 `process`（关键字与 key 同名）。参数名与统一入口 `InterpSg` 的形参一一对应（驼峰改蛇形：`effectR`→`effect_r`、`nearNum`→`near_num`、`halfR`→`half_r`），**不按方法加前缀**；多个方法共有的参数只有一个名字（如 `near_num`），其默认值因方法而异，见下表。与当前 `method` 无关的参数被忽略（取值仍会先校验）。

<div style="margin:8px 0;padding:10px 14px;background:#e8f3ff;border-left:4px solid #1677ff;border-radius:4px;overflow-x:auto;"><div style="margin:0;padding:0;background:transparent;border:none;color:#1677ff;font-weight:600;font-size:16px;line-height:1.55;font-family:Consolas,Menlo,Monaco,monospace;white-space:pre;">process(<br>&nbsp;&nbsp;&nbsp;&nbsp;method="idw",<br>&nbsp;&nbsp;&nbsp;&nbsp;reprocess=False,<br>&nbsp;&nbsp;&nbsp;&nbsp;outer&#95;value=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;sta=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;grid=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;background=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;sta&#95;type=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;grid&#95;type=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;background&#95;type=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;output=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;output&#95;type=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;near&#95;num=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;effect&#95;r=1000,<br>&nbsp;&nbsp;&nbsp;&nbsp;decrease=2,<br>&nbsp;&nbsp;&nbsp;&nbsp;gaussian=False,<br>&nbsp;&nbsp;&nbsp;&nbsp;half&#95;r=20,<br>&nbsp;&nbsp;&nbsp;&nbsp;model="spherical",<br>&nbsp;&nbsp;&nbsp;&nbsp;sill=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;range&#95;=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;nugget=0.0,<br>&nbsp;&nbsp;&nbsp;&nbsp;r&#95;list=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;rain&#95;limit=None,<br>&nbsp;&nbsp;&nbsp;&nbsp;num&#95;limit=1.0,<br>&nbsp;&nbsp;&nbsp;&nbsp;smooth=0.001,<br>&nbsp;&nbsp;&nbsp;&nbsp;power&#95;param=2.0,<br>&nbsp;&nbsp;&nbsp;&nbsp;r&#95;km&#95;scale=1.35,<br>&nbsp;&nbsp;&nbsp;&nbsp;innov&#95;gain=1.0,<br>&nbsp;&nbsp;&nbsp;&nbsp;residual&#95;passes=0,<br>&nbsp;&nbsp;&nbsp;&nbsp;residual&#95;degree&#95;polish=True,<br>&nbsp;&nbsp;&nbsp;&nbsp;residual&#95;polish&#95;rounds=1,<br>&nbsp;&nbsp;&nbsp;&nbsp;degree&#95;blend=0.85,<br>&nbsp;&nbsp;&nbsp;&nbsp;station&#95;anchor&#95;radius=0.35,<br>&nbsp;&nbsp;&nbsp;&nbsp;station&#95;anchor&#95;strength=0.0,<br>&nbsp;&nbsp;&nbsp;&nbsp;config=None,<br>)</div></div>

| 参数 | 说明 |
| --- | --- |
| <span style="color:#1677ff;font-weight:600;font-size:16px">method</span> | `str`，默认 `idw`。选择插值算法：`idw` / `gaussian` / `kriging` / `cressman`。省略读 ini；其它取值（含旧写法 `idw_delta`、`total`）报错。`idw_delta` 的等价写法是 `method=idw reprocess=true gaussian=true`，须 `background` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">sta</span> | `str`。输入**站点场**路径（csv/m3）。读入后交给插件作观测源；必填（或由 ini 提供） |
| <span style="color:#1677ff;font-weight:600;font-size:16px">grid</span> | `str`。输入格点文件路径（nc/m4）。CLI **只取网格信息**传给插件，场值不参与插值。可与 `background` 二选一以提供网格；两者都缺则报错 |
| <span style="color:#1677ff;font-weight:600;font-size:16px">background</span> | `str`。输入**背景格点场**路径（nc/m4）。`reprocess=true` 时必需。`false` 时：IDW/Gaussian/Cressman 作远点填充或初场，Kriging 仅在缺 `grid` 时取网格。无 `grid` 时也可单独提供网格 |
| <span style="color:#1677ff;font-weight:600;font-size:16px">reprocess</span> | `bool`，默认 `false`，各方法一致。`false`：直接用站点值插值；`true`：先算站点与背景场的偏差再对偏差插值并叠回背景（透传插件，须 `background`）。与 `gaussian` 相互独立 |
| <span style="color:#1677ff;font-weight:600;font-size:16px">outer&#95;value</span> | `float` 或 `None`，默认 `None`（不传），各方法一致。背景对齐越界时的填充值 |
| <span style="color:#1677ff;font-weight:600;font-size:16px">output</span> | `str`。可选输出格点路径；给出则写 nc/m4。省略则仅 `print`。无论是否写盘，`process` 都返回格点场 |
| <span style="color:#1677ff;font-weight:600;font-size:16px">near&#95;num</span> | `int` 或 `None`，默认 `None`。**共有参数**，`idw` / `kriging` / `cressman` 每个格点参与加权的近邻站点数，须 `≥ 1`；`gaussian` 不使用。`None` 时由插件按方法取默认：`idw` = `8`，`kriging` = `20`，`cressman` = `100`。显式给出则三种方法都用该值 |
| <span style="color:#1677ff;font-weight:600;font-size:16px">effect&#95;r</span> | `float`，默认 `1000`。仅 `idw`。`gaussian=false` 时为硬截断半径（超出的格点回退背景；`reprocess=true` 时偏差为 0，即保留背景）；`gaussian=true` 时为高斯衰减尺度。单位千米，须 `> 0`，可写小数，例如 `effect_r=150` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">decrease</span> | `int`，默认 `2`。仅 `idw`，距离衰减指数，须 `≥ 0` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">gaussian</span> | `bool`，默认 `false`。仅 `idw`，权重再乘高斯核，与 `reprocess` 无关，不会随 `reprocess` 自动开启 |
| <span style="color:#1677ff;font-weight:600;font-size:16px">half&#95;r</span> | `float`，默认 `20`。仅 `gaussian`，高斯半径，单位千米，须 `> 0`，可写小数 |
| <span style="color:#1677ff;font-weight:600;font-size:16px">model</span> | `str`，默认 `spherical`。仅 `kriging`，变异函数，`spherical` / `exponential` / `gaussian` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">sill</span> | `float` 或 `None`，默认 `None`。仅 `kriging`，基台值。留空则用站点方差自动估计；给出须 `> 0` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">range&#95;</span> | `float` 或 `None`，默认 `None`。仅 `kriging`，变程，与笛卡尔距离同单位（千米）。留空则自动估计；给出须 `> 0`。键名带下划线，避开 Python 内置 `range`，与插件一致 |
| <span style="color:#1677ff;font-weight:600;font-size:16px">nugget</span> | `float`，默认 `0`。仅 `kriging`，块金值，须 `≥ 0` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">r&#95;list</span> | `list[float]` 或 `None`，默认 `None`。仅 `cressman`，影响半径列表，命令行用逗号分隔，Python 里也可传列表。留空由插件按 `reprocess` 取默认：`reprocess=false` 为 `60,40,20`（千米），`reprocess=true` 为 `1.0,0.8,0.6,0.4`（度） |
| <span style="color:#1677ff;font-weight:600;font-size:16px">rain&#95;limit</span> | `float` 或 `None`，默认 `None`（不回退）。仅 `cressman` 且 `reprocess=true`，降水回退阈值：结果 ≤ 该值的格点回退（步内回退到该步之前的场值，结束时回退到背景场）。rain24 original 形态用 `0.01` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">num&#95;limit</span> | `float`，默认 `1.0`。仅 `cressman` 且 `reprocess=true`（度制步），格点影响圈内至少有几个站才更新，须 `≥ 0` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">smooth</span> | `float`，默认 `0.001`。仅 `cressman` 且 `reprocess=true`（度制步），幂权重 `1/(d+smooth)^power_param` 的平滑项，须 `≥ 0` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">power&#95;param</span> | `float`，默认 `2.0`。仅 `cressman` 且 `reprocess=true`（度制步），幂权重 `1/(d+smooth)^power_param` 的幂次，须 `> 0` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">r&#95;km&#95;scale</span> | `float`，默认 `1.35`。仅 `cressman` 且 `reprocess=true`，度制半径换成千米半径时的缩放（仅千米核创新量扫；`degree_blend=1.0` 时不用），须 `> 0` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">innov&#95;gain</span> | `float`，默认 `1.0`。仅 `cressman` 且 `reprocess=true`，创新量增益（仅千米核创新量扫；`degree_blend=1.0` 时不用），须 `≥ 0` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">residual&#95;passes</span> | `int`，默认 `0`。仅 `cressman` 且 `reprocess=true`，追加创新量再扫的次数，每次用最小的两级半径；`degree_blend=1.0` 时不用，须 `≥ 0` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">residual&#95;degree&#95;polish</span> | `bool`，默认 `true`。仅 `cressman` 且 `reprocess=true`，创新量扫之后是否做度制抛光；`degree_blend=1.0` 时不用 |
| <span style="color:#1677ff;font-weight:600;font-size:16px">residual&#95;polish&#95;rounds</span> | `int`，默认 `1`。仅 `cressman` 且 `reprocess=true`，度制抛光的轮数；`degree_blend=1.0` 时不用，须 `≥ 0` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">degree&#95;blend</span> | `float`，默认 `0.85`。仅 `cressman` 且 `reprocess=true`，创新量扫结果与纯度制 Cressman 结果的融合权重，范围 `[0,1]`：`1.0` 为纯度制（rain24 original，千米核相关参数都不起作用），`0` 为不融合，默认 `0.85` 对应 rain24 aligned |
| <span style="color:#1677ff;font-weight:600;font-size:16px">station&#95;anchor&#95;radius</span> | `float`，默认 `0.35`。仅 `cressman` 且 `reprocess=true`，站点锚定半径（度，经纬度平面距离），须 `> 0` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">station&#95;anchor&#95;strength</span> | `float`，默认 `0.0`。仅 `cressman` 且 `reprocess=true`，站点锚定强度，范围 `[0,1]`：把站点周围格点向观测值局部拉近，`0.0` 即不锚定 |
| <span style="color:#1677ff;font-weight:600;font-size:16px">sta&#95;type</span> | `str` 或 `None`，默认 `None`。站点文件格式 `csv` / `m3`；省略按扩展名：`.csv` → `csv`，否则 `m3` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">grid&#95;type</span> | `str` 或 `None`，默认 `None`。`grid` 文件格式 `nc` / `m4`；省略按扩展名：`.nc` → `nc`，否则 `m4` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">background&#95;type</span> | `str` 或 `None`，默认 `None`。`background` 文件格式 `nc` / `m4`；省略按扩展名：`.nc` → `nc`，否则 `m4` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">output&#95;type</span> | `str` 或 `None`，默认 `None`。输出文件格式 `nc` / `m4`；省略按 `output` 扩展名：`.nc` → `nc`，否则 `m4` |
| <span style="color:#1677ff;font-weight:600;font-size:16px">config</span> | `str` 或 `None`，默认 `None`。输入配置 ini 路径，优先级高于 `resource/conf.ini`、低于显式传入 |
| <span style="color:#1677ff;font-weight:400;font-size:16px">return</span> | 插值后的格点 `DataArray`；给出 `output` 时同时写盘。目标超出源网格且无 `background` / `outer_value` 时抛 `RuntimeError` |

说明：`resource/conf.ini` 的键名与上表参数名相同。普通 `idw` 是否偏差订正仅由 `reprocess` 控制，**不会**因有背景自动改成高斯×偏差。

**使用示例**

包内真实样例：站点 `resource/obs_gust_d24.csv`、目标网格 `resource/target_grid.nc`、背景 `resource/bg_fcst_idw.nc`。`process` 写盘并返回订正场；展示输入站点与 **订正前/订正后** 对照（共用 `wind_speed` 色标）。

```python
# --- 数据读取 ---
# 下列数据路径可换为本机已下载的真实业务数据路径（本页用包内真实样例）
# 本块指定：sta_path 阵风站点表（csv）、grid_path 目标网格（nc）、bg_path 背景格点场（nc，约 0.1°）、out_path 订正结果输出（nc）；并导入作图依赖
# CLI 内的相对路径按包根解析，这里先 resolve() 成绝对路径再传入
from pathlib import Path
import matplotlib.pyplot as plt
import meteva_base as meb
import numpy as np
from meteva_base.tool.color_tools import get_cmap_and_clevs_by_element_name
from interpolation_station_grid.cli.interpolation_station_grid_cli import process

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

PKG = Path("interpolation_station_grid/resource")
DEMO = PKG / "showdoc_demo"
sta_path = str((PKG / "obs_gust_d24.csv").resolve())  # 阵风站点表（csv）
grid_path = str((PKG / "target_grid.nc").resolve())  # 目标网格（nc，只取网格信息）
bg_path = str((PKG / "bg_fcst_idw.nc").resolve())  # 背景格点场（nc）
out_path = str((DEMO / "cli_idw_bg_out.nc").resolve())  # 订正结果输出（nc）
```

```python
# --- 算法调度 ---
# process：method="idw" 配合 reprocess="true"，先算站点与背景场的偏差，再对偏差做 IDW 插值并叠回背景；结果写入 output，同时返回订正后的格点场
# effect_r（千米，超出则保留背景）/ near_num（近邻站点数）/ decrease（距离衰减指数）为 IDW 参数；不写 near_num 时 idw 默认取 8
result = process(
    method="idw",
    sta=sta_path,
    grid=grid_path,
    background=bg_path,
    reprocess="true",
    output=out_path,
    effect_r=150,
    near_num=8,
    decrease=2,
    sta_type="csv",
    grid_type="nc",
    background_type="nc",
    output_type="nc",
)

# --- 结果展示 ---
# process 内部已打印一次「写出 → 路径」和订正场；这里读回写盘文件再打印一次作核对（输出见下方，同一场只列一次）
grd = meb.read_griddata_from_nc(out_path)
print(grd)
```

```
<xarray.DataArray 'data0' (member: 1, level: 1, time: 1, dtime: 1, lat: 71,
                           lon: 210)> Size: 60kB
array([[[[[[14.653, 13.959, 13.871, ..., 12.191, 12.223, 12.262],
           [14.89 , 14.231, 14.153, ..., 12.085, 12.125, 12.173],
           [15.166, 15.117, 14.501, ..., 11.965, 12.015, 12.073],
           ...,
           [14.582, 14.639, 14.711, ..., 15.565, 15.692, 15.815],
           [14.636, 15.338, 15.363, ..., 15.811, 15.893, 15.981],
           [15.458, 15.474, 15.503, ..., 16.033, 16.084, 16.142]]]]]],
      shape=(1, 1, 1, 1, 71, 210), dtype=float32)
Coordinates:
  * member   (member) <U5 20B 'data0'
  * level    (level) float32 4B 0.0
  * time     (time) datetime64[ns] 8B 2026-06-02
  * dtime    (dtime) int32 4B 24
  * lat      (lat) float64 568B 31.54 31.64 31.74 31.84 ... 38.34 38.44 38.54
  * lon      (lon) float64 2kB 99.6 99.7 99.8 99.9 ... 120.2 120.3 120.4 120.5
Attributes:
    units:               
    model_var:           
    dtime_units:         hour
    level_type:          isobaric
    time_type:           UT
    time_bounds:         [np.int64(0), np.int64(0)]
    data_start_columns:  6
```

```python
# --- 结果展示（画图）---
# 读回背景场与站点表作图：先画输入站点，再把订正前（背景）与订正后（CLI 结果）并排对照，共用 wind_speed 色标
bg = meb.read_griddata_from_nc(bg_path)
obs = meb.read_stadata_from_csv(sta_path)
cmap, clevs = get_cmap_and_clevs_by_element_name("wind_speed")
clevs = np.asarray(clevs, dtype=float)
map_extend = [float(bg.lon.min()), float(bg.lon.max()), float(bg.lat.min()), float(bg.lat.max())]

# 输入站点
axs = meb.creat_axs(1, map_extend, ncol=1, height=6.5, width=12, dpi=120,
                    title_list=["输入-站点阵风 obs_gust"])
meb.add_scatter(axs[0], obs, cmap=cmap, clevs=clevs, point_size=28, add_colorbar=True,
                title="输入-站点阵风 obs_gust", title_fontsize=12)
plt.savefig("cli_obs_sta.png", dpi=120, bbox_inches="tight"); plt.close("all")

# 订正前 / 订正后对照（同一色标）
axs = meb.creat_axs(
    2, map_extend, ncol=2, add_index=True, add_worldmap=False,
    title_list=["订正前-背景场", "订正后-CLI InterpSgIdw"],
)
meb.add_contourf(axs[0], bg, cmap=cmap, clevs=clevs, cut_colorbar=False, add_colorbar=True)
meb.add_contourf(axs[1], grd, cmap=cmap, clevs=clevs, cut_colorbar=False, add_colorbar=True)
axs[0].set_title("订正前-背景场")
axs[1].set_title("订正后-CLI InterpSgIdw")
plt.savefig("cli_compare.png", dpi=120, bbox_inches="tight"); plt.close("all")
```

![输入-站点阵风](https://www.showdoc.com.cn/server/api/attachment/visitFile?sign=3954ae98c0bf50869a8984a7c4f959bf&file=file.png)

![订正前-背景场 / 订正后-CLI](https://www.showdoc.com.cn/server/api/attachment/visitFile?sign=4f54fdcf926fc824bc596f12565411cf&file=file.png)

---

插件说明请见 [interpolation_station_grid](https://www.showdoc.com.cn/2598854776811541/11559060627552458)。
