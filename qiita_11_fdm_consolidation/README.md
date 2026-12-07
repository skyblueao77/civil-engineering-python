# 土木のためのPython入門 Vol.11

## 有限差分法（FDM）で一次元圧密を解く

Qiita記事: 準備中（第11回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_11_fdm_consolidation/qiita_doboku_11.ipynb)

## 内容

* 有限差分法（FDM）の基本アイデア：連続な偏微分方程式を格子点上の代数式へ離散化する
* 空間の2階中心差分と時間の前進差分による陽解法（FTCS法）の導出
* 初期条件（$u(z, 0) = u_0$）と境界条件（両面排水 $u(0, t) = u(H, t) = 0$）の実装
* 陽解法の安定条件 $r = c_v \Delta t / \Delta z^2 \le 0.5$ の理論と発散実験（$r = 0.4$ vs $r = 0.55$）
* 実用的な無条件安定手法である Crank-Nicolson 法（陰解法・`scipy.linalg.solve_banded`）の実装
* Vol.10 のフーリエ級数理論解との比較および誤差評価（MAE・RMSE・格子収束性）

## 解析モデル

Vol.10 と同一の両面排水粘土層モデル（$H = 10.0\ \mathrm{m}$, $H_d = 5.0\ \mathrm{m}$, $c_v = 1.0 \times 10^{-6}\ \mathrm{m^2/s}$, $u_0 = 100\ \mathrm{kPa}$）を有限差分法で解析し、Vol.10 の理論解で精度を検証します。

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
uv run python qiita_11_fdm_consolidation/qiita_doboku_11.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_11.ipynb` を開いて上から順番に実行してください。

> この教材は学習用の簡略化されたモデルです。実地盤の設計や安全性の判断には使用しないでください。
