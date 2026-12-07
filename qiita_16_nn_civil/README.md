# 土木のためのPython入門 Vol.16

## ニューラルネットワーク（NN）で土木現象を近似する

Qiita記事: 準備中（第16回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_16_nn_civil/qiita_doboku_16.ipynb)

## 内容

* Vol.8（単純梁の最大たわみ）および Vol.10（Terzaghi一次元圧密）のデータを再利用
* PyTorch による多層パーセプトロン（MLP）の設計と標準化
* Train / Validation 分割と学習曲線の確認
* 解析解・scikit-learn（`RandomForestRegressor` 等）との精度比較（MAE・RMSE・$R^2$）
* 学習範囲外に対する外挿実験（Beam $L > 15\ \mathrm{m}$・圧密 $t = 550\ \mathrm{days}$）と可視化
* 古典的機械学習（ML）とディープラーニング（DL/NN）の違いの整理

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
uv run python qiita_16_nn_civil/qiita_doboku_16.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_16.ipynb` を開いて上から順番に実行してください。

> この教材は学習用の簡略化されたモデルです。実構造物・実地盤の設計や安全性の判断には使用しないでください。
