## 概要 / Summary

<!-- この Pull Request の目的と変更内容を簡潔に記載してください / Describe what this PR changes and why. -->

## 関連 Issue / Related Issue

<!-- Closes #123 など -->

## 変更種別 / Type of Change

- [ ] 📚 教材追加・コンテンツ改善 (`feature` / `content`)
- [ ] 🐛 バグ修正 (`bug`)
- [ ] 📝 ドキュメント修正 (`documentation`)
- [ ] 🧪 テスト・CI / セキュリティ改善 (`ci` / `security`)
- [ ] 📦 依存関係更新 (`dependencies`)

## 確認チェックリスト / Verification Checklist

- [ ] `uv lock --check` が通る（`pyproject.toml` を変更した場合は `uv.lock` も更新済み）
- [ ] `uv run ruff check .` がエラーなしで通る
- [ ] `uv run pytest tests/ -v` および `uv run pytest --nbmake` が通る
- [ ] 生成された一時ファイル（`.png` / `.csv` / `.env` 等）や機密情報が含まれていない
- [ ] 必要に応じて `README.md` / `README_ja.md` / 各巻 `README.md` を更新した
