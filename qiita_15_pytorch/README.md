# 土木のためのPython入門 Vol.15

## 土木のための PyTorch 入門

Qiita記事: 準備中（第15回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_15_pytorch/qiita_doboku_15.ipynb)

## 内容

* PyTorch の基本：`Tensor`、NumPy 配列との相互変換、デバイス管理（CPU / GPU / MPS）と再現性シード
* `TensorDataset` と `DataLoader` を使ったミニバッチ学習
* `nn.Module` によるニューラルネットワーク（MLP）の定義
* 活性化関数（`ReLU`・`Tanh`・`SiLU`）の役割と今後の自動微分（PINN）に向けた選び方
* 損失関数（`nn.MSELoss`）と最適化手法（`AdamW`）
* `model.train()` / `model.eval()` と学習ループ（`zero_grad` → `backward` → `step`）
* 土木材料データ（水セメント比・材齢によるコンクリート圧縮強度予測）での回帰実装

## 環境

* Python 3.13
* uv
* Jupyter Notebook

このリポジトリでは、プロジェクト全体で1つのPython環境を使用しています。

## セットアップ

リポジトリのルートディレクトリ（`civil-engineering-python`）で以下を実行してください。

```bash
uv sync
```

## 実行方法

Pythonスクリプトを実行する場合は、リポジトリのルートディレクトリで以下を実行してください。

```bash
uv run python qiita_15_pytorch/qiita_doboku_15.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_15.ipynb` を開いて上から順番に実行してください。

> この教材は学習用のモデル・合成データです。実構造物の設計や強度判定には使用しないでください。
