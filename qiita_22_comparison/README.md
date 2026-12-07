# 土木のためのPython入門 Vol.22

## 解析解・数値解析（FDM/FEM）・ML・PINN を比較する（総まとめ）

Qiita記事: 準備中（第22回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_22_comparison/qiita_doboku_22.ipynb)

## 内容

* **完全同一条件** での 6 手法ベンチマーク（題材：Terzaghi 一次元圧密問題）
  1. 解析解（フーリエ級数）
  2. 有限差分法（FDM：Crank-Nicolson 法）
  3. 有限要素法（FEM：1次元線形ガラーキン法＋Crank-Nicolson 時間積分）
  4. 機械学習（ML：scikit-learn `RandomForestRegressor`）
  5. ニューラルネットワーク（NN：PyTorch MLP）
  6. Physics-Informed Neural Network（PINN）
* 定量評価：MAE・RMSE・相対 $L_2$ 誤差・学習時間・実行/推論時間
* **内挿性能（$t \in [10, 300]\ \mathrm{days}$）** vs **外挿性能（$t \in [320, 600]\ \mathrm{days}$）** の直接比較
* データ要求量・パラメータ変更への対応・逆解析への適性・メリットとデメリットの整理
* 「新しい手法ほど優れているのか？」に対する工学的考察と連載全体のまとめ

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
uv run python qiita_22_comparison/qiita_doboku_22.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_22.ipynb` を開いて上から順番に実行してください。

> この教材は学習用の簡略化されたモデルです。実務上の設計・安全性の判断には使用しないでください。
