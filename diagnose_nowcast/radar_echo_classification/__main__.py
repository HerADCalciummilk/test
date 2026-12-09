# -*- coding: utf-8 -*-
"""``python -m diagnose_nowcast.radar_echo_classification``：经 ``utils.nimm_cli`` 运行，支持命令名选择入口。

在所属类别目录执行（或 ``python -m ancillary.utils.nimm_cli``）::

    python -m diagnose_nowcast.radar_echo_classification refl_path=PATH [output_path=PATH]          # 默认：Steiner 分类
    python -m diagnose_nowcast.radar_echo_classification elevation_to_cappi volume_path=PATH heights=1000,2000
    python -m diagnose_nowcast.radar_echo_classification feature_detection field_data_path=PATH
    python -m diagnose_nowcast.radar_echo_classification conv_strat_raut refl_path=PATH

首个参数是命令名（见 ``_COMMANDS``）时，转成 ``nimm_cli`` 的 ``cli=<入口>`` 次入口参数；
否则全部参数交给默认入口 ``cli/radar_echo_classification_cli.py``。

路径参数（名字以 ``path`` 结尾的 ``key=value``）中的相对路径相对于本包根目录解析，绝对路径原样使用。
这样在所属类别目录 或包目录下运行，同一相对路径指向同一文件（与 ``gust_factor``、``interpolation_*`` 等 CLI 的约定一致）。
"""
import importlib, os, sys
from pathlib import Path
_ROOT = Path(__file__).resolve().parent
_TEMP = _ROOT.parent
_REPO_ROOT = _TEMP.parent
for _path in (str(_REPO_ROOT), str(_ROOT)):
    if _path in sys.path:
        sys.path.remove(_path)
sys.path.insert(0, str(_ROOT))
importlib.import_module("cli.%s_cli" % _ROOT.name)
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(1, str(_REPO_ROOT))
from ancillary.utils.nimm_cli import nimm_cli

# 命令名 → cli 入口主干（与 cli/__main__.py 保持一致）
_COMMANDS = {
    "elevation_to_cappi": "elevation_to_cappi_cli",
    "steiner_conv_strat": "radar_echo_classification_cli",
    "radar_echo_classification": "radar_echo_classification_cli",
    "feature_detection": "feature_detection_cli",
    "conv_strat_raut": "conv_strat_raut_cli",
    "hydroclass_semisupervised": "hydroclass_semisupervised_cli",
}


def _abs_path_arg(token: str) -> str:
    """``*path=相对路径`` 按包根解析为绝对路径；绝对路径、非路径参数原样返回。

    与项目内 ``gust_factor``、``interpolation_*`` 等 CLI 的约定一致：相对路径相对于包根，
    不依赖运行时的当前目录，因此在所属类别目录 或包目录下运行结果相同。
    """
    if "=" not in token:
        return token
    key, value = token.split("=", 1)
    name = key.lstrip("-").replace("-", "_")
    text = value.strip()
    if not name.endswith("path") or not text:
        return token
    raw = Path(text).expanduser()
    if raw.is_absolute():
        return token
    return "%s=%s" % (key, os.path.normpath(str(_ROOT / raw)))


def _to_nimm_argv(argv):
    """把 ``[命令名] key=value ...`` 转成 ``nimm_cli`` 的参数列表。"""
    argv = list(argv)
    if argv and "=" not in argv[0] and not argv[0].startswith("-"):
        command = argv.pop(0)
        if command not in _COMMANDS:
            raise SystemExit("未知命令: %s。可选: %s" % (command, ", ".join(_COMMANDS)))
        return [_ROOT.name, "cli=%s" % _COMMANDS[command], *[_abs_path_arg(t) for t in argv]]
    return [_ROOT.name, *[_abs_path_arg(t) for t in argv]]


if __name__ == "__main__":
    raise SystemExit(nimm_cli(_to_nimm_argv(sys.argv[1:])))
