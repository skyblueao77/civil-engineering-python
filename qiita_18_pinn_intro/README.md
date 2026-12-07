# 土木のためのPython入門 Vol.18

## Physics-Informed Neural Network（PINN）入門

Qiita記事: 準備中（第18回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_18_pinn_intro/qiita_doboku_18.ipynb)

## 内容

* PINN（Physics-Informed Neural Network）の基本概念と通常 NN との決定的な違い
* 損失関数の構造：Physics Loss・Boundary Loss・Initial Condition Loss・Data Loss
* Collocation Points（選点）の配置方法
* 実験1（1階初期値 ODE）：内部教師データゼロでも外挿領域まで正確に解ける PINN vs 外挿破綻する純データ駆動 NN
* 実験2（2階境界値 ODE）：現代的な PINN 実践テクニック（**Adam + L-BFGS 2段階最適化** と **Soft BC vs Hard BC 制約**）の比較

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
uv run python qiita_18_pinn_intro/qiita_doboku_18.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_18.ipynb` を開いて上から順番に実行してください。

> この教材は学習用のモデルです。実務上の設計や安全性の判断には使用しないでください。
