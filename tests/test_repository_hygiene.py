"""Repository hygiene, supply-chain security, and 2026 GitHub invariants tests."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
ACTIONS_DIR = REPO_ROOT / ".github" / "actions"

UNTRUSTED_EXPR_RE = re.compile(
    r"\$\{\{\s*(github\.event\.|github\.head_ref\b|inputs\.)"
)


def _load_yaml(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict), f"{path} must parse as a YAML mapping"
    return data


def _iter_steps(data: dict) -> list[dict]:
    steps: list[dict] = []
    jobs = data.get("jobs", {})
    if isinstance(jobs, dict):
        for job in jobs.values():
            if isinstance(job, dict) and isinstance(job.get("steps"), list):
                steps.extend(s for s in job["steps"] if isinstance(s, dict))
    runs = data.get("runs", {})
    if isinstance(runs, dict) and isinstance(runs.get("steps"), list):
        steps.extend(s for s in runs["steps"] if isinstance(s, dict))
    return steps


def test_required_governance_and_ai_files_exist() -> None:
    expected = [
        REPO_ROOT / "AGENTS.md",
        REPO_ROOT / "CITATION.cff",
        REPO_ROOT / "CODE_OF_CONDUCT.md",
        REPO_ROOT / "CONTRIBUTING.md",
        REPO_ROOT / "LICENSE",
        REPO_ROOT / "SECURITY.md",
        REPO_ROOT / ".github" / "CODEOWNERS",
        REPO_ROOT / ".github" / "copilot-instructions.md",
        REPO_ROOT / ".github" / "PULL_REQUEST_TEMPLATE.md",
        REPO_ROOT / ".github" / "ISSUE_TEMPLATE" / "config.yml",
        REPO_ROOT / ".github" / "ISSUE_TEMPLATE" / "bug_report.yml",
        REPO_ROOT / ".github" / "ISSUE_TEMPLATE" / "content_request.yml",
        REPO_ROOT / ".github" / "ISSUE_TEMPLATE" / "docs_improvement.yml",
        REPO_ROOT / ".github" / "instructions" / "python-and-notebooks.instructions.md",
        REPO_ROOT / ".github" / "instructions" / "workflows-and-ci.instructions.md",
        REPO_ROOT / ".github" / "instructions" / "code-review.instructions.md",
        ACTIONS_DIR / "setup-uv" / "action.yml",
    ]
    missing = [str(p.relative_to(REPO_ROOT)) for p in expected if not p.is_file()]
    assert not missing, f"Missing expected repository files: {missing}"


def test_github_yaml_and_citation_are_valid() -> None:
    yaml_files = sorted((REPO_ROOT / ".github").rglob("*.yml")) + sorted(
        (REPO_ROOT / ".github").rglob("*.yaml")
    )
    assert yaml_files, "Expected YAML files under .github/"
    for path in yaml_files:
        _load_yaml(path)

    citation = _load_yaml(REPO_ROOT / "CITATION.cff")
    assert citation.get("cff-version") == "1.2.0"
    for key in ("message", "title", "authors"):
        assert citation.get(key), f"CITATION.cff missing required key: {key}"


def test_workflows_enforce_local_only_and_security_hardening() -> None:
    workflows = sorted(WORKFLOWS_DIR.glob("*.yml"))
    assert workflows, "Expected at least one GitHub Actions workflow"

    for wf_path in workflows:
        wf = _load_yaml(wf_path)
        # Note: PyYAML (YAML 1.1) parses unquoted `on:` as boolean True
        triggers = wf.get("on") if "on" in wf else wf.get(True)
        assert triggers is not None, f"{wf_path.name} missing triggers"
        if isinstance(triggers, str):
            trigger_names = [triggers]
        elif isinstance(triggers, list):
            trigger_names = [str(item) for item in triggers]
        elif isinstance(triggers, dict):
            trigger_names = [str(key) for key in triggers]
        else:
            raise AssertionError(
                f"{wf_path.name} has unsupported triggers type: {type(triggers)}"
            )
        assert "pull_request_target" not in trigger_names, (
            f"{wf_path.name} must not use pull_request_target on a public repo"
        )

        assert wf.get("permissions") == {"contents": "read"}, (
            f"{wf_path.name} must declare read-only top-level permissions"
        )
        assert "concurrency" in wf, f"{wf_path.name} must declare concurrency"

        jobs = wf.get("jobs", {})
        assert isinstance(jobs, dict) and jobs
        for job_name, job in jobs.items():
            assert isinstance(job, dict)
            assert "timeout-minutes" in job, (
                f"{wf_path.name}:{job_name} missing timeout-minutes"
            )

        for step in _iter_steps(wf):
            uses = step.get("uses")
            if uses is not None:
                assert isinstance(uses, str) and uses.startswith("./.github/"), (
                    f"{wf_path.name} violates local_only policy with uses: {uses}"
                )
            run_cmd = step.get("run")
            if isinstance(run_cmd, str):
                match = UNTRUSTED_EXPR_RE.search(run_cmd)
                assert match is None, (
                    f"{wf_path.name} interpolates untrusted expression "
                    f"{match.group(0)} directly in run:; bind via env: instead"
                )


def test_setup_uv_local_action_is_pinned_with_sha256() -> None:
    action_path = ACTIONS_DIR / "setup-uv" / "action.yml"
    action = _load_yaml(action_path)
    inputs = action.get("inputs", {})
    version_default = inputs.get("version", {}).get("default", "")
    sha_default = inputs.get("sha256", {}).get("default", "")
    assert re.fullmatch(r"\d+\.\d+\.\d+", str(version_default))
    assert re.fullmatch(r"[0-9a-f]{64}", str(sha_default))

    for step in _iter_steps(action):
        assert "uses" not in step, (
            "Local setup-uv action must not call external actions"
        )
        run_cmd = step.get("run")
        if isinstance(run_cmd, str):
            match = UNTRUSTED_EXPR_RE.search(run_cmd)
            assert match is None, (
                f"setup-uv action interpolates {match.group(0)} directly in run:"
            )


def test_dependabot_uses_cooldown_and_groups() -> None:
    cfg = _load_yaml(REPO_ROOT / ".github" / "dependabot.yml")
    updates = cfg.get("updates", [])
    assert isinstance(updates, list) and updates
    uv_entries = [u for u in updates if u.get("package-ecosystem") == "uv"]
    assert uv_entries, "dependabot.yml must configure uv ecosystem"
    uv_cfg = uv_entries[0]
    assert uv_cfg.get("cooldown", {}).get("default-days", 0) >= 3
    assert uv_cfg.get("groups"), "dependabot.yml should group version updates"
