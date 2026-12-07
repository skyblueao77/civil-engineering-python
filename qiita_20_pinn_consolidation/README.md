# 土木のためのPython入門 Vol.20

## PINN で一次元圧密を解く（時間・空間 PDE）

Qiita記事: 準備中（第20回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_20_pinn_consolidation/qiita_doboku_20.ipynb)

## 内容

* Vol.10（理論解）および Vol.11（FDM）と同一の Terzaghi 一次元圧密問題を再利用
* 時間・空間の 2 変数 $(z, t)$ を入力とする PINN の構築と無次元化
* 自動微分（$\partial u / \partial t, \partial^2 u / \partial z^2$）による Terzaghi PDE 残差の計算
* 初期条件（$t = 0$）と境界条件（$z = 0, H$）の実装とコーナー不連続点への配慮
* Adam + L-BFGS による学習と学習時間の記録
* Vol.10 の理論解および Vol.11 の FDM（Crank-Nicolson 法）との精度・計算時間比較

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
uv run python qiita_20_pinn_consolidation/qiita_doboku_20.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_20.ipynb` を開いて上から順番に実行してください。

> この教材は学習用の簡略化されたモデルです。実地盤の設計や安全性の判断には使用しないでください。
