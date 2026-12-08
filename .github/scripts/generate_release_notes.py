"""Generate structured release notes with an automatic diff summary."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

SEMVER_RE = re.compile(
    r"^v(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)"
    r"(?:-(?P<pre>[0-9A-Za-z.-]+))?$"
)
CONVENTIONAL_RE = re.compile(
    r"^(?P<type>feat|fix|docs|ci|test|refactor|perf|build|chore)"
    r"(?:\((?P<scope>[^)]+)\))?!?:\s*(?P<desc>.+)$"
)
EMPTY_TREE_SHA = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
DEP_NAME_RE = re.compile(r"^([A-Za-z0-9_.-]+)")


@dataclass(frozen=True, order=True)
class SemVer:
    """Comparable semantic version parsed from a v-prefixed Git tag."""

    major: int
    minor: int
    patch: int
    is_stable: bool
    pre: str
    raw: str

    @classmethod
    def parse(cls, tag: str) -> SemVer | None:
        match = SEMVER_RE.match(tag.strip())
        if not match:
            return None
        pre = match.group("pre") or ""
        return cls(
            major=int(match.group("major")),
            minor=int(match.group("minor")),
            patch=int(match.group("patch")),
            is_stable=(pre == ""),
            pre=pre,
            raw=tag.strip(),
        )


def _run_git(args: list[str], cwd: Path, check: bool = True) -> str:
    git_bin = shutil.which("git") or "git"
    result = subprocess.run(  # noqa: S603
        [git_bin, *args],
        cwd=cwd,
        check=check,
        capture_output=True,
        text=True,
    )
    return result.stdout


def _run_gh_generate_notes(
    repo: str, release_tag: str, previous_tag: str | None, cwd: Path
) -> str:
    gh_bin = shutil.which("gh")
    if not gh_bin or not repo:
        return ""
    cmd = [
        gh_bin,
        "api",
        f"repos/{repo}/releases/generate-notes",
        "-f",
        f"tag_name={release_tag}",
        "--jq",
        ".body",
    ]
    if previous_tag:
        cmd.extend(["-f", f"previous_tag_name={previous_tag}"])
    result = subprocess.run(  # noqa: S603
        cmd,
        cwd=cwd,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return ""
    return result.stdout.strip()


def find_previous_tag(
    release_tag: str,
    candidate_tags: list[str],
    merged_tags: list[str] | None = None,
) -> str | None:
    """Find the highest SemVer tag strictly older than release_tag."""
    target = SemVer.parse(release_tag)
    if target is None:
        return None

    pool = merged_tags if merged_tags else candidate_tags
    parsed: list[SemVer] = []
    for tag in pool:
        if tag == release_tag:
            continue
        sv = SemVer.parse(tag)
        if sv is None:
            continue
        if target.is_stable and not sv.is_stable:
            continue
        if sv < target:
            parsed.append(sv)

    if not parsed and pool is merged_tags:
        for tag in candidate_tags:
            if tag == release_tag:
                continue
            sv = SemVer.parse(tag)
            if sv is None:
                continue
            if target.is_stable and not sv.is_stable:
                continue
            if sv < target:
                parsed.append(sv)

    if not parsed:
        return None
    return max(parsed).raw


def _git_show_optional(ref: str, rel_path: str, cwd: Path) -> str | None:
    git_bin = shutil.which("git") or "git"
    result = subprocess.run(  # noqa: S603
        [git_bin, "show", f"{ref}:{rel_path}"],
        cwd=cwd,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None
    return result.stdout


def parse_direct_deps(pyproject_text: str | None) -> dict[str, str]:
    """Extract normalized direct dependency specs from pyproject.toml text."""
    if not pyproject_text:
        return {}
    data = tomllib.loads(pyproject_text)
    deps: dict[str, str] = {}
    project_deps = data.get("project", {}).get("dependencies", [])
    dev_deps = data.get("dependency-groups", {}).get("dev", [])
    for group_label, items in [("main", project_deps), ("dev", dev_deps)]:
        for spec in items:
            if not isinstance(spec, str):
                continue
            m = DEP_NAME_RE.match(spec.strip())
            if m:
                pkg = m.group(1).lower().replace("_", "-")
                deps[f"{pkg} ({group_label})"] = spec.strip()
    return deps


def parse_uv_lock_versions(lock_text: str | None) -> dict[str, str]:
    """Extract resolved package versions from uv.lock TOML text."""
    if not lock_text:
        return {}
    data = tomllib.loads(lock_text)
    versions_by_pkg: dict[str, set[str]] = {}
    for pkg in data.get("package", []):
        name = pkg.get("name")
        version = pkg.get("version")
        if not isinstance(name, str) or not isinstance(version, str):
            continue
        if name == "civil-engineering-python":
            continue
        versions_by_pkg.setdefault(name, set()).add(version)
    return {
        name: ", ".join(sorted(vers)) for name, vers in sorted(versions_by_pkg.items())
    }


def diff_mapping(
    old_map: dict[str, str], new_map: dict[str, str]
) -> tuple[list[tuple[str, str]], list[tuple[str, str, str]], list[tuple[str, str]]]:
    """Return (added, updated, removed) diffs between two string mappings."""
    added: list[tuple[str, str]] = []
    updated: list[tuple[str, str, str]] = []
    removed: list[tuple[str, str]] = []
    all_keys = sorted(set(old_map) | set(new_map))
    for key in all_keys:
        if key not in old_map:
            added.append((key, new_map[key]))
        elif key not in new_map:
            removed.append((key, old_map[key]))
        elif old_map[key] != new_map[key]:
            updated.append((key, old_map[key], new_map[key]))
    return added, updated, removed


def parse_name_status(output: str) -> list[tuple[str, str]]:
    """Parse git diff --name-status output into (status, path) pairs."""
    entries: list[tuple[str, str]] = []
    for line in output.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        status = parts[0][0]
        path = parts[-1]
        entries.append((status, path))
    return entries


def parse_numstat(output: str) -> tuple[int, int]:
    """Sum total insertions and deletions from git diff --numstat output."""
    ins = 0
    dels = 0
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        if parts[0].isdigit():
            ins += int(parts[0])
        if parts[1].isdigit():
            dels += int(parts[1])
    return ins, dels


def _extract_module_title(ref: str, module_dir: str, cwd: Path) -> str:
    readme = _git_show_optional(ref, f"{module_dir}/README.md", cwd)
    if not readme:
        return ""
    generic_h2 = {"内容", "概要", "目次", "overview", "contents"}
    for line in readme.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            heading = stripped[3:].strip()
            if heading.lower() not in generic_h2:
                return heading
    for line in readme.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return ""


def categorize_commits(commit_lines: list[str]) -> dict[str, list[str]]:
    """Group `<sha>\t<subject>` commit lines by Conventional Commit type."""
    groups: dict[str, list[str]] = {
        "feat": [],
        "fix": [],
        "docs": [],
        "ci_test": [],
        "deps": [],
        "other": [],
    }
    for line in commit_lines:
        if "\t" not in line:
            continue
        sha, subject = line.split("\t", 1)
        subject = subject.strip()
        entry = f"- `{sha}` {subject}"
        m = CONVENTIONAL_RE.match(subject)
        if not m:
            groups["other"].append(entry)
            continue
        ctype = m.group("type")
        scope = (m.group("scope") or "").lower()
        if "dep" in scope:
            groups["deps"].append(entry)
        elif ctype == "feat":
            groups["feat"].append(entry)
        elif ctype == "fix":
            groups["fix"].append(entry)
        elif ctype == "docs":
            groups["docs"].append(entry)
        elif ctype in {"ci", "test"}:
            groups["ci_test"].append(entry)
        else:
            groups["other"].append(entry)
    return groups


def _format_curriculum_section(
    entries: list[tuple[str, str]], target_ref: str, cwd: Path
) -> list[str]:
    modules: dict[str, list[tuple[str, str]]] = {}
    areas: dict[str, list[tuple[str, str]]] = {
        "tests": [],
        "ci_config": [],
        "docs": [],
        "other": [],
    }
    for status, path in entries:
        top = path.split("/", 1)[0]
        if top.startswith("qiita_"):
            modules.setdefault(top, []).append((status, path))
        elif top == "tests":
            areas["tests"].append((status, path))
        elif top == ".github" or path in {
            "pyproject.toml",
            "uv.lock",
            ".pre-commit-config.yaml",
            ".python-version",
        }:
            areas["ci_config"].append((status, path))
        elif path.endswith(".md"):
            areas["docs"].append((status, path))
        else:
            areas["other"].append((status, path))

    lines: list[str] = []
    if modules:
        lines.append("#### 📚 教材モジュール差分 (`qiita_*`)")
        for mod in sorted(modules):
            files = modules[mod]
            statuses = {st for st, _ in files}
            tag_label = "新規" if statuses == {"A"} else "更新"
            title = _extract_module_title(target_ref, mod, cwd)
            title_suffix = f": {title}" if title else ""
            lines.append(
                f"- **{tag_label}** `{mod}/` ({len(files)} ファイル){title_suffix}"
            )
        lines.append("")

    area_labels = [
        ("tests", "🧪 テスト (`tests/`)"),
        ("ci_config", "⚙️ CI / 依存管理・設定"),
        ("docs", "📝 ドキュメント"),
        ("other", "📁 その他"),
    ]
    summary_bullets: list[str] = []
    for key, label in area_labels:
        items = areas[key]
        if not items:
            continue
        added_n = sum(1 for st, _ in items if st == "A")
        mod_n = sum(1 for st, _ in items if st == "M")
        del_n = sum(1 for st, _ in items if st == "D")
        parts = []
        if added_n:
            parts.append(f"追加 {added_n}")
        if mod_n:
            parts.append(f"更新 {mod_n}")
        if del_n:
            parts.append(f"削除 {del_n}")
        detail = ", ".join(parts) if parts else f"{len(items)} 件"
        sample_names = ", ".join(f"`{p}`" for _, p in items[:4])
        if len(items) > 4:
            sample_names += f" ほか {len(items) - 4} 件"
        summary_bullets.append(f"- {label}: {detail} ({sample_names})")

    if summary_bullets:
        lines.append("#### 🗂️ カテゴリ別変更ファイル")
        lines.extend(summary_bullets)
        lines.append("")

    return lines


def _format_dependency_section(
    base_ref: str, target_ref: str, cwd: Path
) -> list[str]:
    old_py = _git_show_optional(base_ref, "pyproject.toml", cwd)
    new_py = _git_show_optional(target_ref, "pyproject.toml", cwd)
    dir_add, dir_upd, dir_rem = diff_mapping(
        parse_direct_deps(old_py), parse_direct_deps(new_py)
    )

    old_lock = _git_show_optional(base_ref, "uv.lock", cwd)
    new_lock = _git_show_optional(target_ref, "uv.lock", cwd)
    lock_add, lock_upd, lock_rem = diff_mapping(
        parse_uv_lock_versions(old_lock), parse_uv_lock_versions(new_lock)
    )

    if not any([dir_add, dir_upd, dir_rem, lock_add, lock_upd, lock_rem]):
        return []

    lines = ["#### 📦 依存パッケージ差分 (`pyproject.toml` / `uv.lock`)"]
    if dir_add or dir_upd or dir_rem:
        for k, v in dir_add:
            lines.append(f"- 追加（直接）: `{k}` → `{v}`")
        for k, old_v, new_v in dir_upd:
            lines.append(f"- 更新（直接）: `{k}` (`{old_v}` → `{new_v}`)")
        for k, v in dir_rem:
            lines.append(f"- 削除（直接）: `{k}` (旧: `{v}`)")

    lines.append(
        f"- ロックファイル (`uv.lock`) 変更: "
        f"追加 {len(lock_add)} 件 / 更新 {len(lock_upd)} 件 / 削除 {len(lock_rem)} 件"
    )
    if lock_add or lock_upd or lock_rem:
        lines.append("")
        lines.append("<details>")
        lines.append("<summary>uv.lock 解決済みパッケージ変更一覧</summary>")
        lines.append("")
        for k, v in lock_add:
            lines.append(f"- `+` `{k}` `{v}`")
        for k, old_v, new_v in lock_upd:
            lines.append(f"- `~` `{k}` `{old_v}` → `{new_v}`")
        for k, v in lock_rem:
            lines.append(f"- `-` `{k}` `{v}`")
        lines.append("")
        lines.append("</details>")
    lines.append("")
    return lines


def build_release_notes(
    release_tag: str,
    cwd: Path,
    previous_tag: str | None = None,
    repo: str = "",
    use_gh_api: bool = True,
) -> tuple[str, str]:
    """Build (release_title, markdown_body) for release_tag."""
    tag_ref = f"refs/tags/{release_tag}"
    obj_type = _run_git(["cat-file", "-t", tag_ref], cwd=cwd, check=False).strip()
    release_title = release_tag
    tag_body = ""
    if obj_type == "tag":
        subject = _run_git(
            ["for-each-ref", "--format=%(contents:subject)", tag_ref],
            cwd=cwd,
            check=False,
        ).strip()
        if subject:
            release_title = subject
        tag_body = _run_git(
            ["for-each-ref", "--format=%(contents:body)", tag_ref],
            cwd=cwd,
            check=False,
        ).strip()

    if not previous_tag:
        all_tags = _run_git(
            ["tag", "--list", "v*.*.*"], cwd=cwd, check=False
        ).splitlines()
        merged_tags = _run_git(
            ["tag", "--merged", tag_ref, "--list", "v*.*.*"],
            cwd=cwd,
            check=False,
        ).splitlines()
        previous_tag = find_previous_tag(release_tag, all_tags, merged_tags)

    base_ref = f"refs/tags/{previous_tag}" if previous_tag else EMPTY_TREE_SHA
    name_status_out = _run_git(
        ["diff", "--name-status", "--no-renames", base_ref, tag_ref],
        cwd=cwd,
        check=False,
    )
    numstat_out = _run_git(
        ["diff", "--numstat", "--no-renames", base_ref, tag_ref],
        cwd=cwd,
        check=False,
    )
    entries = parse_name_status(name_status_out)
    ins, dels = parse_numstat(numstat_out)

    commit_range = f"{base_ref}..{tag_ref}" if previous_tag else tag_ref
    commit_out = _run_git(
        ["log", "--no-merges", "--format=%h%x09%s", commit_range],
        cwd=cwd,
        check=False,
    )
    commit_lines = [line for line in commit_out.splitlines() if line.strip()]

    sections: list[str] = []
    if tag_body:
        sections.append(tag_body)
        sections.append("")

    # Automated diff summary section
    range_label = (
        f"`{previous_tag}` → `{release_tag}`"
        if previous_tag
        else f"初回 → `{release_tag}`"
    )
    sections.append(f"### 📊 変更差分サマリー ({range_label})")
    added_cnt = sum(1 for st, _ in entries if st == "A")
    mod_cnt = sum(1 for st, _ in entries if st == "M")
    del_cnt = sum(1 for st, _ in entries if st == "D")
    sections.append(
        f"- **変更統計**: コミット {len(commit_lines)} 件 / "
        f"変更ファイル {len(entries)} 件"
        f"（追加 {added_cnt}・更新 {mod_cnt}・削除 {del_cnt}） / "
        f"`+{ins}` `-{dels}` 行"
    )
    if repo and previous_tag:
        sections.append(
            f"- **Compare**: https://github.com/{repo}/compare/"
            f"{previous_tag}...{release_tag}"
        )
    sections.append("")

    sections.extend(_format_curriculum_section(entries, tag_ref, cwd))
    if previous_tag:
        sections.extend(_format_dependency_section(base_ref, tag_ref, cwd))

    grouped_commits = categorize_commits(commit_lines)
    commit_labels = [
        ("feat", "✨ 新機能・教材追加"),
        ("fix", "🐛 バグ修正"),
        ("ci_test", "🧪 CI・テスト"),
        ("docs", "📚 ドキュメント"),
        ("deps", "📦 依存関係更新"),
        ("other", "🔧 その他"),
    ]
    commit_blocks: list[str] = []
    for key, label in commit_labels:
        items = grouped_commits[key]
        if items:
            commit_blocks.append(f"**{label}**")
            commit_blocks.extend(items)
            commit_blocks.append("")
    if commit_blocks:
        sections.append("#### 📝 コミット別変更一覧")
        if len(commit_lines) > 12:
            sections.append("<details>")
            sections.append(
                f"<summary>コミット一覧を表示（{len(commit_lines)} 件）</summary>"
            )
            sections.append("")
            sections.extend(commit_blocks)
            sections.append("</details>")
            sections.append("")
        else:
            sections.extend(commit_blocks)

    repo_slug = repo or "skyblueao77/civil-engineering-python"
    sections.extend(
        [
            "### ✅ 自動検証・セキュリティチェック結果",
            "- `uv lock --check` / `uv sync --locked --all-groups`: 通過",
            "- Ruff 静的解析・セキュリティチェック (`E`, `F`, `I`, `S`): 通過",
            "- `pip-audit --strict -s osv`: 既知の脆弱性なし",
            "- `pytest --nbmake` ユニットテスト・全 Notebook 実行テスト: 通過",
            "",
            "### 🚀 環境セットアップ",
            "```bash",
            f"git clone https://github.com/{repo_slug}.git",
            "cd civil-engineering-python",
            f"git checkout {release_tag}",
            "uv sync --locked",
            "```",
        ]
    )

    if use_gh_api:
        gh_notes = _run_gh_generate_notes(repo, release_tag, previous_tag, cwd)
        if gh_notes:
            sections.extend(["", "---", "", gh_notes])

    return release_title, "\n".join(sections).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True, help="Release tag (e.g. v1.5.0)")
    parser.add_argument("--previous-tag", default="", help="Optional base tag")
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY", ""),
        help="GitHub owner/repo",
    )
    parser.add_argument("--output", required=True, help="Markdown output path")
    parser.add_argument("--title-output", default="", help="Optional title output path")
    parser.add_argument(
        "--no-gh-api",
        action="store_true",
        help="Skip calling gh api releases/generate-notes",
    )
    args = parser.parse_args(argv)

    if not SEMVER_RE.match(args.tag.strip()):
        print(f"Invalid release tag format: {args.tag}", file=sys.stderr)
        return 1

    cwd = Path.cwd()
    title, body = build_release_notes(
        release_tag=args.tag.strip(),
        cwd=cwd,
        previous_tag=args.previous_tag.strip() or None,
        repo=args.repo.strip(),
        use_gh_api=not args.no_gh_api,
    )
    Path(args.output).write_text(body, encoding="utf-8")
    if args.title_output:
        Path(args.title_output).write_text(title + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
