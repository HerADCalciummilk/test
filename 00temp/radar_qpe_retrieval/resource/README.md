# resource

- `conf.ini`：默认运行配置（`[process]` QPE、`[qc]`、`[grid]`）。
- `sample/`：ShowDoc 示例使用的数据（**不入库**，体量约 200 MB；数据放 `NIMM_pip_testdata`，使用时拷到此目录）。测试数据不在这里，统一放 `test_data/qpe/`（Z9010 基数据、DEM 等，同样不入库；缺数据时对应测试自动跳过）。
  - `radar/`：Z9010 样例基数据（`*.bin.bz2`，2025-07-24 19:00–20:00 共 11 个体扫）。
  - `HGT_M_1KM_CHINA.nc`：1 km 中国 DEM（meteva 高度网格，米），波束遮挡用。
  - `CMPAS_APCP/`：CMPAS 逐小时降水，检验用。
  - `single/`、`batch/`、`cli_output/`、`cli_batch_output/`、`grid_demo/`：运行 ShowDoc 示例时写出的结果。
