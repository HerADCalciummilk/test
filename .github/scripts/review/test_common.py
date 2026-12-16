"""包发现与路径解析。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from common import (
    discover_packages,
    parse_package_ref,
    path_is_under,
    resolve_path_arg,
)


class ParsePackageRefTests(unittest.TestCase):
    def test_mid_package(self) -> None:
        mid = parse_package_ref(Path("00temp/demo/src/a.py"))
        self.assertIsNotNone(mid)
        assert mid is not None
        self.assertEqual(mid.layout, "mid")
        self.assertEqual(mid.package_id, "00temp/demo")
        self.assertEqual(mid.source_dir(Path(".")).as_posix(), "00temp/demo/src")

    def test_not_a_package(self) -> None:
        self.assertIsNone(parse_package_ref(Path("docs/README.md")))
        self.assertIsNone(parse_package_ref(Path("cli/02diagnostic/demo/run.py")))
        self.assertIsNone(parse_package_ref(Path("docs/02diagnostic/demo/README.md")))
        self.assertIsNone(parse_package_ref(Path("")))

    def test_category_package_sits_under_repo_root(self) -> None:
        ref = parse_package_ref(
            Path("downscale/orographic_temperature_downscaling/src/lapse_rate.py")
        )
        self.assertIsNotNone(ref)
        assert ref is not None
        self.assertEqual(ref.layout, "mid")
        self.assertEqual(ref.package_id, "downscale/orographic_temperature_downscaling")
        self.assertEqual(
            ref.required_tree_paths()["src"].as_posix(),
            "downscale/orographic_temperature_downscaling/src",
        )
        self.assertIsNone(parse_package_ref(Path("downscale/utils/helper.py")))
        resolved = resolve_path_arg(Path("."), "seamless/linear_scd_multi_time_fusion")
        self.assertIsNotNone(resolved)
        assert resolved is not None
        self.assertEqual(resolved.package_id, "seamless/linear_scd_multi_time_fusion")


class ResolvePathArgTests(unittest.TestCase):
    def test_resolve_path_arg(self) -> None:
        repo = Path(".")
        mid = resolve_path_arg(repo, "00temp/demo")
        self.assertIsNotNone(mid)
        assert mid is not None
        self.assertEqual(mid.package_id, "00temp/demo")

        self.assertIsNone(resolve_path_arg(repo, "docs/02diagnostic/demo"))
        self.assertIsNone(resolve_path_arg(repo, "README.md"))


class DiscoverPackagesTests(unittest.TestCase):
    def test_mid_needs_src_or_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            pkg = repo / "00temp" / "demo"
            pkg.mkdir(parents=True)
            files = [Path("00temp/demo/docs/a.md")]
            self.assertEqual(discover_packages(repo, files), [])

            (pkg / "src").mkdir()
            found = discover_packages(repo, files)
            self.assertEqual([p.package_id for p in found], ["00temp/demo"])

    def test_repo_docs_are_not_a_package(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            files = [Path("docs/02diagnostic/demo/README.md")]
            self.assertEqual(discover_packages(repo, files), [])


class PathIsUnderTests(unittest.TestCase):
    def test_nested(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "src"
            child = root / "pkg" / "a.py"
            child.parent.mkdir(parents=True)
            child.write_text("x", encoding="utf-8")
            self.assertTrue(path_is_under(child, root))
            self.assertFalse(path_is_under(root, child))


if __name__ == "__main__":
    unittest.main()
