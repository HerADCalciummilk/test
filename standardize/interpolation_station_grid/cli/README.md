# CLI

详细说明与示例见 [`docs/interpolation_station_grid.md`](../docs/interpolation_station_grid.md) 第 8 节。

在 `<仓库根>` 目录执行（包根入口，解析命令行 `key=value`）：

```bash
python -m standardize.interpolation_station_grid method=idw sta=resource/obs_gust_d24.csv grid=resource/target_grid.nc
python -m standardize.interpolation_station_grid method=idw sta=resource/obs_gust_d24.csv grid=resource/target_grid.nc output=resource/out_idw.nc
python -m standardize.interpolation_station_grid method=cressman sta=resource/obs_gust_d24.csv grid=resource/target_grid.nc r_list=60,40,20
# Cressman 度制路径（须 background）；degree_blend=1.0 + rain_limit=0.01 即 rain24 original 形态
python -m standardize.interpolation_station_grid method=cressman sta=resource/obs_gust_d24.csv background=resource/bg_fcst_idw.nc reprocess=true degree_blend=1.0 rain_limit=0.01
```

- `effect_r`、`half_r` 单位为千米，可写小数。
- 参数名与统一入口 `InterpSg` 一致（`effectR`→`effect_r`、`nearNum`→`near_num`、`halfR`→`half_r`），不按方法加前缀；`near_num` 为 idw / kriging / cressman 共用，留空时按方法取默认（8 / 20 / 100）。
- Cressman 高级参数（`rain_limit`、`degree_blend`、`num_limit` 等）只在 `method=cressman reprocess=true` 时生效，键名与预设见 `resource/conf.ini`。

- 算法实现与 `process` 形参在 `interpolation_station_grid_cli.py`；默认值在 `resource/conf.ini`。
- `cli/__main__.py` 也支持在本包目录执行 `python -m cli key=value ...`（无参数时读 `conf.ini` 与签名预设）。

站点：`csv` / `m3`；格点与输出：`nc` / `m4`（可用 `sta_type` / `grid_type` / `output_type` 显式指定）。
