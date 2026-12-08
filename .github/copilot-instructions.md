# GitHub Copilot Repository Instructions

This repository (`civil-engineering-python`) provides bilingual (Japanese & English) Python educational materials for civil, environmental, and urban engineering.

## Environment & Validation

- Package manager: `uv` with strict `uv.lock` (`requires-python = ">=3.13"`).
- Always verify changes locally before finalizing:
  - `uv lock --check`
  - `uv run ruff check .`
  - `uv run pytest tests/ -v`
  - `uv run pytest --nbmake` (executes unit tests and all `.ipynb` notebooks)

## Coding & Content Conventions

- **Educational clarity**: `qiita_02_*` through `qiita_22_*` are beginner-friendly tutorials paired with Qiita articles. Keep explanations and comments clear; avoid introducing unnecessary abstractions into tutorial files.
- **Lint & security**: Follow Ruff rules `E`, `F`, `I`, and `S` configured in `pyproject.toml` (`line-length = 88`, `target-version = "py313"`).
- **Tests**: Place new unit tests under `tests/`. Use `MPLBACKEND=Agg` when importing scripts that plot with `matplotlib`, and clean up temporary files via `tmp_path`.
- **Docs**: Keep `README.md` and `README_ja.md` synchronized when adding volumes, tools, or workflow changes.

## GitHub Actions & Security Constraints

- The repository uses `allowed_actions: "local_only"`. **Never** reference external actions (such as `actions/checkout` or third-party marketplace actions) in `.github/workflows/*.yml`. Use local actions under `./.github/actions/` or standard shell tools.
- Keep top-level `permissions: contents: read` on workflows, declare `concurrency` and `timeout-minutes`, never use `pull_request_target`, and bind `${{ ... }}` expressions through `env:` instead of inline shell interpolation.
- Never commit secrets, `.env` files, or generated `.png`/`.csv` outputs.
