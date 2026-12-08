---
applyTo: "**/*.py,**/*.ipynb"
---

# Python & Jupyter Notebook Instructions

- Target Python 3.13+ and follow Ruff rules (`E`, `F`, `I`, `S`) defined in `pyproject.toml`.
- Keep tutorial code in `qiita_*/*.py` and `qiita_*/*.ipynb` aligned when updating examples, and verify all notebooks execute cleanly via `uv run pytest --nbmake`.
- Avoid non-deterministic flakiness in notebooks and tests: set explicit random seeds (e.g., `np.random.default_rng(...)`, `torch.manual_seed(...)`) where reproducibility matters.
- For tests importing tutorial scripts (`tests/`), configure `MPLBACKEND=Agg` and isolate working directories with `tmp_path` so generated `.png`/`.csv` artifacts do not pollute the repository root.
- Do not introduce network calls, telemetry, or credential access into educational scripts or notebooks.
