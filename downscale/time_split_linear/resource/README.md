# 资源目录

`conf.ini` 是命令行运行配置，读取其中 `[process]` 节的非空项。

每个源码主模块对应 `cli/<模块名>_cli.py`。在本包目录执行，例如 `python -m cli input_fh=0,72,3 output_fh=0,72,1 input_fmt=<预报模板> time=2023070100`。没写的参数先读 `config=` 指定的 ini，再读这里，都没有再用 `process` 签名上的默认值。
