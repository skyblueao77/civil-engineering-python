---
applyTo: "**/*"
excludeAgent: "coding-agent"
---

# Copilot Code Review Guidelines

Focus PR review comments on high-signal issues:

1. **Engineering & Numerical Correctness**:
   - Check physical units, sign conventions, boundary conditions, equilibrium, and numerical stability (e.g., FDM Courant/diffusion stability condition, FEM stiffness symmetry/positive semi-definiteness, PINN loss/autograd derivatives).
2. **CI & Supply-Chain Security**:
   - Flag any external `uses:` added to `.github/workflows/` (violates `local_only` policy).
   - Flag unpinned downloads without SHA-256 verification, missing `permissions:`, `pull_request_target`, or unescaped `${{ ... }}` inside `run:`.
   - Flag changes to `pyproject.toml` that are not reflected in `uv.lock`.
3. **Notebook & Test Integrity**:
   - Ensure new or modified `.ipynb` cells can execute cleanly under `pytest --nbmake` without requiring interactive input or missing local files.
4. **Low-Noise Review Style**:
   - Avoid nitpicking Japanese educational prose, comments, or formatting in existing untouched `qiita_*` tutorial files.
