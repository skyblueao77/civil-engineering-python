# 土木のためのPython入門 Vol.17

## PyTorch の自動微分（Autograd）を理解する

Qiita記事: 準備中（第17回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_17_autograd/qiita_doboku_17.ipynb)

## 内容

* 計算グラフ（Computational Graph）と `requires_grad=True` の仕組み
* `.backward()` と `torch.autograd.grad()` の違いと `grad_outputs`
* `create_graph=True` による 1階・2階・3階・4階（高階）自動微分
* ニューラルネットワーク出力を座標 $x$ で微分し、解析的微分と比較する
* `ReLU` ネットワークが高階微分（2階以上）で破綻する理由（`Tanh` / `SiLU` との比較）
* 支配微分方程式（梁の曲げモーメント・せん断力・荷重関係）との対応と PINN への伏線
* PyTorch 2.x 系の関数型自動微分 `torch.func`（`grad` / `vmap`）の紹介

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
uv run python qiita_17_autograd/qiita_doboku_17.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_17.ipynb` を開いて上から順番に実行してください。

> この教材は学習用のモデルです。実務上の構造設計や安全性の判断には使用しないでください。
