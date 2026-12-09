# 资源目录

`db_trans.ini` 是命令行运行配置。

源码主模块 `db_trans_plugin.DbTransPlugin` 对应 `cli/db_trans_cli.py`。在 `<仓库根>` 下执行 `python -m ancillary.db_trans key=value`，或 `python -m ancillary.utils.nimm_cli db_trans key=value`。没写的参数先读配置，没有再用代码预设。`method=summary` 只列出可用变换。
