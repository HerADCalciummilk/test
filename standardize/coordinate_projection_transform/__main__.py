# -*- coding: utf-8 -*-
"""在所属类别目录执行（或 ``python -m ancillary.utils.nimm_cli``） ``python -m standardize.coordinate_projection_transform``。"""
import importlib
import sys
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


if __name__ == "__main__":
    raise SystemExit(nimm_cli([_ROOT.name, *sys.argv[1:]]))
