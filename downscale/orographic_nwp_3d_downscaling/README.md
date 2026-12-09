# 地形精细化插值规范副本

本目录独立复制自服务器回传版本，原版本不变。当前已验证产品为EC温度站点和5km格点；新NC输出通过独立转换测试，完整新流程需服务器复测。

## 目录

- `src/`：插件和核心算法，源码统一小写下划线命名。
- `cli/fast_refine_interp_main.py`：标准入口；旧CLI及固定时间测试入口保留。
- `resource/config/`：当前生效的模式、路径、网格配置。
- `resource/Fast_refine_interp_5km.ini`：当前生效的运行开关和模式时效范围。
- `resource/terrain/`：部署时从服务器资源包提供地形与分区。
- `resource/maps/`：使用绘图功能时从服务器资源包提供地图。
- `resource/legacy_pylib/`：旧功能按需使用的编译库，由部署环境提供。
- `resource/sample*/`：历史配置样例，不是当前运行配置。
- `test/`：独立测试；`nbs/`：调用示例；`docs/`：说明与整理记录。

## 运行

在本目录执行，选择已有相应输入数据的业务时间：

```bash
python cli/fast_refine_interp_main.py --begin-date 2026111813 --operation i --debug 1 --update 1
```

默认EC、5km，资源路径自动跟随项目位置。数据和输出配置仍保留服务器绝对路径，不会自动改为本机路径。部署前修改 `resource/config` 内的配置。

不要直接运行旧 `server_minimal_runner.py` 进行实时业务：其时间固定为2026032213。

验证命令为 `python -m pytest test -q`。详见 [配置运行说明](docs/配置运行说明.md) 和 [整理日志](../../00log/orographic_nwp_3d_downscaling.md)。
