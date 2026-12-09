"""Standard command-line entry for terrain-aware grid interpolation."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.fast_refine_interp_plugin import FastRefineInterpPlugin
from cli.fast_refine_interp import build_parser


def main(argv=None):
    parser = build_parser()
    # Work paths follow the copied project rather than a particular server.
    parser.set_defaults(
        work_dir=str(PROJECT_ROOT / "resource"), root_path=str(PROJECT_ROOT),
        para_file="Fast_refine_interp_5km.ini", resolution="5km",
    )
    args = parser.parse_args(argv)
    return FastRefineInterpPlugin(**vars(args)).process()


if __name__ == "__main__":
    main()
