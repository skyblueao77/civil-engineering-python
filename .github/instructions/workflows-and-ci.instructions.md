---
applyTo: ".github/workflows/**,.github/actions/**,.github/scripts/**"
---

# GitHub Actions & CI/CD Security Instructions

- **Strict `local_only` policy**: Never add third-party or marketplace `uses:` references (including `actions/*`). Only local `./.github/actions/*` composite actions or runner-installed tools (`git`, `curl`, `gh`, `python3`, `sha256sum`) are allowed.
- **Least privilege**: Set `permissions: contents: read` at the workflow top level. Grant write scopes (`contents: write`, etc.) only on the specific job that requires them.
- **No `pull_request_target`**: Never use `pull_request_target` on this public repository.
- **Script injection prevention**: Never interpolate `${{ github.event.* }}`, `${{ github.head_ref }}`, or `${{ inputs.* }}` directly in `run:` blocks. Always bind them to `env:` variables and quote `"$VAR"` in shell commands.
- **Binary integrity**: When downloading tools (such as `uv`), pin an explicit release version and verify its `sha256sum` checksum before executing.
- **Immutable Releases compatibility**: In `release.yml`, create releases as drafts with assets attached before publishing so workflows remain compatible with GitHub Immutable Releases.
- **Resource bounds**: Always set `timeout-minutes` on every job and `concurrency` at the workflow level.
