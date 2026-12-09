import importlib.util
from pathlib import Path
import tempfile

spec = importlib.util.spec_from_file_location(
    "resource_paths", Path(__file__).resolve().parents[1] / "src/core/resource_paths.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_standard_layout(tmp_path):
    project = tmp_path
    (project / "resource/config").mkdir(parents=True)
    (project / "resource/terrain").mkdir()
    root, name, terrain = module.resolve_resources(project)
    assert root == project / "resource"
    assert name == "config"
    assert terrain == project / "resource/terrain"


def test_legacy_layout():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "Parameter").mkdir()
        (root / "lib/terrain").mkdir(parents=True)
        assert module.resolve_resources(root) == (root, "Parameter", root / "lib/terrain")
