# multi_optimize_tp_24h

24 小时降水频率匹配订正算法，目录结构与 `mait_24h` 一致。

## 目录结构

```
multi_optimize_tp_24h/
├── cli/          # 命令行入口 (python -m cli)
├── docs/         # 程序说明文档
├── nbs/          # Jupyter 说明笔记本
├── resource/     # 配置文件、站点模板、掩码等
├── src/          # 核心算法与主程序
│   ├── interpolation.py           # 原 Cressman 与原双线性
│   └── utils/                     # 本算法工具：config / data_proc / data_save / verify / logger / util_env
├── test/         # 测试
└── utils/        # 仅 __init__：合并 ancillary/utils 共享插件 + src/utils（无本地副本）
```

## 快速开始

1. 安装依赖：`pip install -r requirements-cli.txt`
2. 修改 `resource/conf.ini` 运行参数（含 `rpt_times` 起报；`python -m cli` 读这个文件，`optimize_tp_24.ini` 是原主程序 `src/` 的配置）
3. 修改 `resource/*.json` 数据路径
4. 将 `mask010.nc` 放入 `resource/` 目录
5. 运行：

```bash
# 命令行：原主程序 correct_tp_24h（cal_optical_flow + interpolation）
python -m cli --help
python -m cli plugin=resource/ecmwf.json
python -m cli rpt_times=2025100100,2025100112 pro_count=8

# 模块调用
# from calibrate.frequency_matching_rain24.src.correct_tp_24h import process
# process(plugin="resource/ecmwf.json", is_multi=True, pro_count=8)
```

整理登记见仓库根 `NIMM_list.md`、`00log/`。详细说明见 [docs/frequency_matching_rain24.md](docs/frequency_matching_rain24.md)。
