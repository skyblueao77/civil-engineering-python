# 土木のためのPython入門 Vol.19

## PINN で梁のたわみを解く（Euler-Bernoulli 梁方程式）

Qiita記事: 準備中（第19回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_19_pinn_beam/qiita_doboku_19.ipynb)

## 内容

* Vol.8 の単純支持梁（$L=10\ \mathrm{m}, q=10\ \mathrm{kN/m}, E=200\ \mathrm{GPa}, I=8.0\times 10^{-5}\ \mathrm{m^4}$）を完全に再利用
* Euler-Bernoulli 梁の 4 階微分方程式 $EI \frac{d^4 w}{dx^4} = q$
* **無次元化（Non-dimensionalization）** による 4 階自動微分の数値安定化（$\xi = x/L$, $\tilde{w} = \frac{EI}{qL^4}w$）
* Hard BC（$\tilde{w}(0)=\tilde{w}(1)=0$ の厳密満足）+ モーメント境界条件（$\tilde{w}''(0)=\tilde{w}''(1)=0$）+ 4階自動微分 Physics Loss
* Adam + L-BFGS による学習と学習時間の記録
* Vol.8 の解析解（たわみ $w(x)$・曲げモーメント $M(x)$・せん断力 $V(x)$）との比較および誤差分布の可視化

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
uv run python qiita_19_pinn_beam/qiita_doboku_19.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_19.ipynb` を開いて上から順番に実行してください。

> この教材は学習用の簡略化されたモデルです。実構造物の設計や安全性の判断には使用しないでください。
