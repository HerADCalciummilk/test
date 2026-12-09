# utils

参数合并由 CLI `process` 上的 `@merge_params`（`ancillary/ncillary.utils.merge_params.py`）完成，本目录不再读 ini。

本包 `src/` 现有插件：`TimeSplitLinearPlugin`。  
多时效读拼在上一级共用目录 `ancillary/utils/grid_combine.py`（经本目录并入后以 `utils.grid_combine` 导入）：

- `read_multi_griddata`：同一起报，沿 `dtime`（`TimeSplitLinearPlugin` CLI 读数）
- `concat_griddata`：通用拼接
