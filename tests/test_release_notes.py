"""Unit tests for automatic release diff summarization."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

MODULE_PATH = (
    Path(__file__).resolve().parent.parent
    / ".github"
    / "scripts"
    / "generate_release_notes.py"
)
SPEC = importlib.util.spec_from_file_location("generate_release_notes", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
grn = importlib.util.module_from_spec(SPEC)
sys.modules["generate_release_notes"] = grn
SPEC.loader.exec_module(grn)


def test_find_previous_tag_semver_and_prerelease_rules() -> None:
    tags = ["v1.0.0", "v1.3.0", "v1.4.0", "v1.4.1", "v1.5.0-rc.1", "v1.5.0"]
    assert grn.find_previous_tag("v1.5.0", tags) == "v1.4.1"
    assert grn.find_previous_tag("v1.5.0-rc.2", [*tags, "v1.5.0-rc.2"]) == "v1.5.0-rc.1"
    assert grn.find_previous_tag("v1.0.0", tags) is None


def test_parse_direct_deps_and_uv_lock_diff() -> None:
    old_py = """
[project]
dependencies = ["numpy>=2.5.2", "pandas>=3.0.5"]
[dependency-groups]
dev = ["ruff==0.17.5"]
"""
    new_py = """
[project]
dependencies = ["numpy>=2.5.2", "pandas>=3.0.5", "torch>=2.10.0"]
[dependency-groups]
dev = ["ruff==0.17.6"]
"""
    added, updated, removed = grn.diff_mapping(
        grn.parse_direct_deps(old_py), grn.parse_direct_deps(new_py)
    )
    assert added == [("torch (main)", "torch>=2.10.0")]
    assert updated == [("ruff (dev)", "ruff==0.17.5", "ruff==0.17.6")]
    assert removed == []

    old_lock = """
[[package]]
name = "civil-engineering-python"
version = "0.1.0"
[[package]]
name = "numpy"
version = "2.5.4"
"""
    new_lock = """
[[package]]
name = "civil-engineering-python"
version = "0.1.0"
[[package]]
name = "numpy"
version = "2.5.5"
[[package]]
name = "torch"
version = "2.15.0+cpu"
"""
    l_add, l_upd, l_rem = grn.diff_mapping(
        grn.parse_uv_lock_versions(old_lock), grn.parse_uv_lock_versions(new_lock)
    )
    assert l_add == [("torch", "2.15.0+cpu")]
    assert l_upd == [("numpy", "2.5.4", "2.5.5")]
    assert l_rem == []


def test_categorize_commits_and_diff_stats() -> None:
    commits = [
        "b47e27a\tfeat(content): Vol.10〜22教材を追加 (#41)",
        "1d1f3d4\tchore(deps): bump geopandas from 1.2.0 to 1.2.1 (#38)",
        "abcdef1\tfix: handle edge case",
        "1234567\tci: add timeout",
    ]
    grouped = grn.categorize_commits(commits)
    assert len(grouped["feat"]) == 1
    assert len(grouped["deps"]) == 1
    assert len(grouped["fix"]) == 1
    assert len(grouped["ci_test"]) == 1

    entries = grn.parse_name_status("A\tqiita_10_consolidation/README.md\nM\tREADME.md")
    assert entries == [("A", "qiita_10_consolidation/README.md"), ("M", "README.md")]
    ins, dels = grn.parse_numstat("120\t5\tREADME.md\n-\t-\tbinary.png")
    assert (ins, dels) == (120, 5)
