"""L1/L2 共用的仓库扫描与包发现工具。

职责：路径规范化、文件遍历、git 变更列表、算法包解析（类别目录 / 中间目录）。
不含审核规则本身（规则在 rules.py；检查在 l1_review / l2_review）。
"""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal

from rules import MAX_TEXT_FILE_BYTES, SKIP_DIR_NAMES, SKIP_FILE_SUFFIXES

# 类别目录在仓库根下：<category>/<pkg>。
ALGORITHM_CATEGORY_TOPS = frozenset({
    "ancillary",
    "calibrate",
    "consistency",
    "diagnose_nowcast",
    "downscale",
    "multi_blend",
    "probability",
    "seamless",
    "standardize",
})
CATEGORY_SKIP_PKGS = frozenset({"utils"})


@dataclass(frozen=True)
class PackageRef:
    """一次审核识别到的算法包。

    当前算法包是仓库根下的 <category>/<pkg>，整理期是 00temp/<pkg>。
    两者都把 src、cli、test、docs、nbs、resource 放在包内。
    """

    layout: Literal["mid"]
    # 稳定 ID：<category>/<pkg> 或 00temp/<pkg>
    package_id: str
    mid_root: Path
    kind: str | None = None
    pkg: str | None = None

    def source_dir(self, repo: Path) -> Path:
        """插件/源码扫描根。"""
        return repo / self.mid_root / "src"

    def docs_dir(self, repo: Path) -> Path:
        """说明文档目录。"""
        return repo / self.mid_root / "docs"

    def cli_dir(self, repo: Path) -> Path:
        """调度入口目录。"""
        return repo / self.mid_root / "cli"

    def required_tree_paths(self) -> dict[str, Path]:
        """结构门禁用的逻辑名 → 相对仓库路径。"""
        return {name: self.mid_root / name for name in (
            "src", "cli", "test", "docs", "nbs", "resource"
        )}

    def iter_scan_roots(self, repo: Path) -> list[Path]:
        """整包内容扫描应覆盖的目录（已存在的）。"""
        roots: list[Path] = []
        for rel in self.required_tree_paths().values():
            abs_dir = repo / rel
            if abs_dir.is_dir():
                roots.append(abs_dir)
        return roots


def repo_rel(root: Path, path: Path) -> str:
    """把绝对路径收成仓库内 posix 相对路径，便于报告跨平台一致。"""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def iter_files(root: Path) -> Iterable[Path]:
    """递归列出待扫描文件，跳过缓存目录与大体积数据后缀。"""
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        if path.suffix.lower() in SKIP_FILE_SUFFIXES:
            continue
        yield path


def read_text(path: Path) -> str | None:
    """读取 UTF-8 文本；超大或非文本则返回 None（跳过内容规则）。"""
    if path.stat().st_size > MAX_TEXT_FILE_BYTES:
        return None
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None


def path_is_under(path: Path, root: Path) -> bool:
    """path 是否位于 root 目录树内（解析符号链接后再比）。"""
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _mid_ref(pkg: str) -> PackageRef:
    """构造中间包引用。"""
    root = Path("00temp") / pkg
    return PackageRef(layout="mid", package_id=root.as_posix(), mid_root=root)


def _category_ref(kind: str, pkg: str) -> PackageRef:
    """仓库根下的算法包：<category>/<pkg>。包内目录与 00temp/<pkg> 相同。"""
    root = Path(kind) / pkg
    return PackageRef(
        layout="mid",
        package_id=root.as_posix(),
        mid_root=root,
        kind=kind,
        pkg=pkg,
    )


def parse_package_ref(rel: Path) -> PackageRef | None:
    """从变更/路径解析算法包身份；无法识别则 None。"""
    parts = rel.parts
    if not parts:
        return None

    if parts[0] == "00temp" and len(parts) >= 2 and parts[1] not in SKIP_DIR_NAMES:
        return _mid_ref(parts[1])

    # <category>/<pkg>：类别在仓库根，src/cli 等目录在包内
    if parts[0] in ALGORITHM_CATEGORY_TOPS and len(parts) >= 2:
        pkg = parts[1]
        if pkg in SKIP_DIR_NAMES or pkg in CATEGORY_SKIP_PKGS:
            return None
        return _category_ref(parts[0], pkg)

    return None


def changed_paths(repo: Path, base: str) -> list[Path]:
    """相对 base 的变更文件列表（Added/Copied/Modified/Renamed）。"""
    # 先解析为 commit SHA，避免 base 以「-」开头时被 git 当成选项
    verified = subprocess.run(
        ["git", "rev-parse", "--verify", f"{base}^{{commit}}"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    if verified.returncode != 0:
        print((verified.stderr or "").strip() or f"无效的 git 基准: {base}", file=sys.stderr)
        return []
    sha = verified.stdout.strip()
    result = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=ACMR", sha, "--"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        print(result.stderr.strip() or "git diff 失败", file=sys.stderr)
        return []
    paths = []
    for line in result.stdout.splitlines():
        line = line.strip()
        if line:
            paths.append(Path(line))
    return paths


def mid_has_entry_dirs(repo: Path, ref: PackageRef) -> bool:
    """包内有 src/ 或 cli/。"""
    root = repo / ref.mid_root
    return (root / "src").is_dir() or (root / "cli").is_dir()


def discover_packages(repo: Path, rel_files: list[Path]) -> list[PackageRef]:
    """由变更文件聚合算法包。须包内有 src/ 或 cli/。"""
    found: dict[str, PackageRef] = {}
    for rel in rel_files:
        ref = parse_package_ref(rel)
        if ref is None:
            continue
        if not mid_has_entry_dirs(repo, ref):
            continue
        found[ref.package_id] = ref
    return sorted(found.values(), key=lambda r: r.package_id)


def packages_missing_entry_dirs(repo: Path, rel_files: list[Path]) -> list[PackageRef]:
    """路径能解析成包，但包内同时缺少 src/ 与 cli/。"""
    missing: dict[str, PackageRef] = {}
    for rel in rel_files:
        ref = parse_package_ref(rel)
        if ref is None:
            continue
        if mid_has_entry_dirs(repo, ref):
            continue
        missing[ref.package_id] = ref
    return sorted(missing.values(), key=lambda r: r.package_id)


def resolve_path_arg(repo: Path, raw: str) -> PackageRef | None:
    """解析 --path 参数为 PackageRef（不要求目录已存在）。"""
    parts = Path(raw).parts
    if not parts:
        return None
    if parts[0] == "00temp" and len(parts) >= 2:
        return _mid_ref(parts[1])
    if parts[0] in ALGORITHM_CATEGORY_TOPS and len(parts) >= 2:
        if parts[1] in CATEGORY_SKIP_PKGS:
            return None
        return _category_ref(parts[0], parts[1])
    return None
