# resource

## sample/

ShowDoc / 本地演示用样例。

| 文件 | 说明 |
| --- | --- |
| `velocity_sweep0.nc` | 方法输入：极坐标套壳单层径向速度。拷贝自 `test_data/region_dealias/cli_input/velocity_sweep0.nc`（官方示例转套壳；Nyquist≈16.5 m/s，`lat/lon`=ray/gate）。 |

### 输入约定

退模糊吃的是 **极坐标套壳** 六维 `grid_data`，不是规则经纬网格。详见 `docs/radar_wind_dealiasing.md` §2.0。

### 最小试跑

```python
from radar_wind_dealiasing.cli.polar_volume_cli import read_polar_volume
from radar_wind_dealiasing.src.region_dealias import RegionDealiasPlugin

vel = read_polar_volume(
    "radar_wind_dealiasing/resource/sample/velocity_sweep0.nc",
    value_name="velocity",
)
corr = RegionDealiasPlugin(gatefilter=False).process(velocity=vel)
```

CLI：`velocity_path=radar_wind_dealiasing/resource/sample/velocity_sweep0.nc`。

作图：套壳需先 `attach_gate_lonlat`，再用门点经纬 `pcolormesh`（与 notebook 一致）。
