# 土木のためのPython入門 Vol.12

## Pythonで理解する有限要素法（FEM）入門

Qiita記事: 準備中（第12回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_12_fem/qiita_doboku_12.ipynb)

## 内容

* 有限要素法（FEM）の基本概念：強形式・弱形式・ガラーキン法
* 1次元線形形状関数 $N_1, N_2$ の定義と空間微分の確認
* 要素剛性行列 $\mathbf{k}^{(e)}$ と分布荷重に対する等価節点荷重ベクトル $\mathbf{f}^{(e)}$ の導出
* 全体剛性行列への組み立て（Assembly）と境界条件（ディリクレ境界条件）の適用
* 自重＋先端荷重を受ける1次元弾性棒（杭の軸方向圧縮モデル）のNumPy実装
* 解析解（2次関数変位・線形軸力）との比較とメッシュ分割数 $N_e$ による収束性（$h$-refinement）
* Vol.9（2次元トラス解析）との数学的なつながりの整理

## 解析モデル

一端固定（$u(0) = 0$）、長さ $L = 10.0\ \mathrm{m}$、軸剛性 $EA$ が一様な弾性棒（鉛直杭・柱を想定）に、一様な分布軸力 $b$（自重に相当）と先端集中荷重 $P$ が作用する1次元境界値問題：

$$-\frac{d}{dx}\left(EA\frac{du}{dx}\right) = b, \qquad u(0) = 0, \qquad EA\frac{du}{dx}(L) = P$$

を 1 次元線形要素で離散化して解き、厳密解と比較します。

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
uv run python qiita_12_fem/qiita_doboku_12.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_12.ipynb` を開いて上から順番に実行してください。

> この教材は学習用の簡略化されたモデルです。実構造物の設計や安全性の判断には使用しないでください。
