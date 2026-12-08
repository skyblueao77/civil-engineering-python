# AGENTS.md

This file provides repository guidance for AI coding agents (GitHub Copilot coding agent, Codex, Claude Code, Cursor, etc.).

## Repository Overview

- **Project**: `civil-engineering-python` (Python for Civil Engineering / 土木のためのPython入門)
- **Purpose**: Educational Python scripts, Jupyter Notebooks, and unit tests for civil, environmental, and urban engineering students, paired with Qiita articles.
- **Python & Toolchain**: Python `>=3.13` (pinned in `.python-version`), package & lockfile management via `uv` (`pyproject.toml`, `uv.lock`), linting/security via `ruff`, testing via `pytest` + `nbmake`.

## Repository Layout

- `qiita_02_*` .. `qiita_22_*`: Per-volume learning modules containing `README.md`, `*.py` scripts, and `*.ipynb` notebooks.
- `tests/`: Automated unit tests (`test_structural_analysis.py`, `test_geotech_and_fem.py`, `test_pinn_invariants.py`, `test_release_notes.py`, `test_repository_hygiene.py`, `test_sample.py`).
- `.github/actions/`: Local composite GitHub Actions (`setup-uv`).
- `.github/workflows/`: CI (`ci.yml`) and Release Automation (`release.yml`).
- `.github/scripts/`: Release diff summary generator (`generate_release_notes.py`).
- `.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/CODEOWNERS`: Governance and contribution templates.
- `README.md` / `README_ja.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CITATION.cff`: Project documentation.

## Setup and Verification Commands

Always use `uv` so the environment matches `uv.lock`:

```bash
uv sync --locked --all-groups
uv lock --check
uv run ruff check .
uv run pytest tests/ -v
uv run pytest --nbmake
uv run pip-audit --strict -s osv
```

Notes:
- When running scripts or tests that call `matplotlib`, run headless (`MPLBACKEND=Agg` is handled inside test fixtures; avoid GUI backends).
- `.ipynb` notebooks are executed end-to-end in CI via `pytest --nbmake`. Keep notebook execution fast and deterministic.

## Critical Invariants & Policies

1. **GitHub Actions `local_only` Policy**:
   - This repository enforces `allowed_actions: "local_only"` in GitHub repository settings.
   - **NEVER** add external third-party `uses:` references (not even `actions/checkout` or `astral-sh/setup-uv`) to `.github/workflows/*.yml` or `.github/actions/**`.
   - Only local `./.github/actions/...` composite actions and shell commands are permitted.
   - Never use `pull_request_target`, never interpolate `${{ github.event.* }}` or `${{ inputs.* }}` directly inside `run:` (bind through `env:` instead), and keep top-level `permissions: contents: read`.
2. **Code Quality & Security**:
   - Ruff enforces `select = ["E", "F", "I", "S"]` (including Bandit security rules `S`). Do not suppress `S` rules without a justified `# noqa` comment.
   - Do not reformat existing untouched `qiita_*` educational notebooks/scripts unnecessarily; keep diffs focused on your task.
   - Never commit `.env`, credentials, generated `.png` plots, or `.csv` output artifacts (`.gitignore` excludes them).
3. **Documentation & Bilingual Consistency**:
   - Root documentation (`README.md` / `README_ja.md`, `CONTRIBUTING.md`, `SECURITY.md`) is bilingual (English & Japanese). Update both languages when changing documented workflows or structure.
4. **Engineering Accuracy**:
   - Verify physical units, boundary conditions, equilibrium, and numerical stability with unit tests in `tests/` whenever modifying structural, geotechnical, FEM, or PINN code.
