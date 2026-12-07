# 土木のためのPython入門 Vol.21

## PINN で逆解析する（未知の圧密係数 $c_v$ の同定）

Qiita記事: 準備中（第21回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_21_pinn_inverse/qiita_doboku_21.ipynb)

## 内容

* 順解析（Forward Problem）と逆解析（Inverse Problem）の違い
* 現場のまばらな間隙水圧計データから未知の圧密係数 $c_v$ を逆算する問題設定
* 物理パラメータの正値保証パラメータ化（$c_v = \exp(\theta)$）と損失関数（Data Loss + Physics Loss + BC/IC Loss）
* 実験1：ノイズなしの少数観測データからの $c_v$ 同定
* 実験2：実務を想定した観測ノイズ（ガウス雑音）入りデータからの $c_v$ 同定
* 真値との比較・誤差評価と、全時空場・将来予測の再構築
* 地盤工学（情報化施工）において逆解析で PINN を使う本質的な意味の考察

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
uv run python qiita_21_pinn_inverse/qiita_doboku_21.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_21.ipynb` を開いて上から順番に実行してください。

> この教材は学習用のモデル・模擬観測データです。実地盤のパラメータ同定や設計判断には使用しないでください。
