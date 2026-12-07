# 土木のためのPython入門 Vol.13

## 土木のための scikit-learn 入門

Qiita記事: 準備中（第13回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_13_sklearn/qiita_doboku_13.ipynb)

## 内容

* 機械学習（ML）とは何か：物理モデルとの違いと教師あり学習の基本
* 特徴量 `X`・目的変数 `y` と `train_test_split` の考え方
* `Pipeline` と `StandardScaler` によるデータリークを防ぐ正しい前処理
* 線形回帰（`Ridge`）と非線形モデル（`RandomForestRegressor` / 多項式回帰）の比較
* 回帰評価指標：MAE・RMSE（`root_mean_squared_error`）・$R^2$
* 過学習（Overfitting）と交差検証（Cross-Validation）
* 土木工学で特に注意すべき「内挿（Interpolation）」と「外挿（Extrapolation）」

## 題材

水セメント比 $W/C$・材齢・単位セメント量・混和材（フライアッシュ）置換率などからコンクリート圧縮強度を予測する土木材料データを例に、scikit-learn の標準的なワークフローと外挿時の挙動を学びます。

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
uv run python qiita_13_sklearn/qiita_doboku_13.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_13.ipynb` を開いて上から順番に実行してください。

> この教材は学習用のモデル・合成データです。実構造物の配合設計や強度判定には使用しないでください。
