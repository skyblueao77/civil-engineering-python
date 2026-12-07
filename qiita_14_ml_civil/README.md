# 土木のためのPython入門 Vol.14

## 梁・圧密の計算結果を機械学習する

Qiita記事: 準備中（第14回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_14_ml_civil/qiita_doboku_14.ipynb)

## 内容

* Vol.8（単純梁の最大たわみ）および Vol.10（Terzaghi一次元圧密）の計算モデルを再利用したデータセット生成
* 学習・検証データ分割（内挿テスト vs 外挿テストの明確な分離）
* 線形回帰（`Ridge`）・`HistGradientBoostingRegressor`・`RandomForestRegressor` の精度比較
* 解析解との比較（MAE・RMSE・$R^2$）と予測分布の可視化
* 次元解析・対数変換（物理法則を踏まえた特徴量エンジニアリング）の効果
* 「物理モデル vs 機械学習（サロゲートモデル）」のメリット・限界の考察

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
uv run python qiita_14_ml_civil/qiita_doboku_14.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_14.ipynb` を開いて上から順番に実行してください。

> この教材は学習用の簡略化されたモデルです。実構造物・実地盤の設計や安全性の判断には使用しないでください。
