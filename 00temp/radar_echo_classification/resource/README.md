# resource

## sample/

水凝物分类（`hydroclass_semisupervised`）ShowDoc 用经纬网格样例。

| 文件 | 说明 |
| --- | --- |
| `MLL_202206280721_REF_lonlat.nc` | 订正后反射率 |
| `MLL_202206280721_ZDR_COR_lonlat.nc` | 订正后差分反射率 |
| `MLL_202206280721_KDP_lonlat.nc` | 比差分相位 |
| `MLL_202206280721_RHO_lonlat.nc` | 互相关系数 |
| `MLL_202206280721_TMP_lonlat.nc` | 与库点对齐的温度（℃） |
| `MLL_202206280721_hydroclass.nc` | 上述输入跑分类的冒烟结果 |

来源：`test_data/echo_class/cli_input/hydro_*.nc`（方位角/斜距被误标成 lat/lon），
站点信息取自 `MLL2217907250U.003.nc`（Monte Lema，2022-06-28 07:21 UTC，仰角约 1°，C 波段）。
由 `scripts/prepare_hydro_lonlat_sample.py` 转到真经纬网格（约 400×400）。

几何类算法（Steiner / feature_detection / conv_strat_raut）的样例不在本目录；ShowDoc 已用既有基数据完成。

重新生成：

```bash
python radar_echo_classification/scripts/prepare_hydro_lonlat_sample.py
```

工作目录为 `00temp`。
