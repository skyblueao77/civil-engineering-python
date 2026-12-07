# 土木のためのPython入門 Vol.10

## Terzaghi一次元圧密をPythonで解析してみよう

Qiita記事: 準備中（第10回記事は未作成） / [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_10_consolidation/qiita_doboku_10.ipynb)

## 内容

* 土質力学における一次元圧密問題の設定（両面排水・片面排水と排水距離 $H_d$）
* Terzaghiの一次元圧密方程式と時間係数 $T_v$ の整理
* フーリエ級数による過剰間隙水圧 $u(z, t)$ と平均圧密度 $U(T_v)$ の理論解実装
* 級数の打ち切り項数 $N$ による収束性の確認（初期時刻 $t \approx 0$ 付近のギブス現象）
* 深さ方向の過剰間隙水圧分布（等時曲線）と圧密度曲線（$U - T_v$ 曲線）の可視化
* 圧密係数 $c_v$ や排水距離 $H_d$ を変えたパラメータスタディ
* 次回以降のFDM・機械学習・PINNで比較するための基準解析結果の保存

## 解析モデル

粘土層厚 $H = 10.0\ \mathrm{m}$（両面排水のため最大排水距離 $H_d = H/2 = 5.0\ \mathrm{m}$）に一様な初期過剰間隙水圧 $u_0 = 100\ \mathrm{kPa}$ が作用する一次元圧密モデルを扱います。

| 項目 | 値 |
| --- | ---: |
| 粘土層厚 `H` | 10.0 m |
| 排水条件 | 両面排水（`Hd = 5.0 m`） |
| 圧密係数 `cv` | 1.0×10⁻⁶ m²/s（約 0.0864 m²/day） |
| 初期過剰間隙水圧 `u0` | 100 kPa |

## 仮定

* 土は飽和しており、土粒子と間隙水は非圧縮性とする
* ダルシーの法則が成立し、透水係数 $k$・体積圧縮係数 $m_v$・圧密係数 $c_v$ は一定とする
* 圧縮と排水は鉛直方向（1次元）のみに生じるものとする
* 微小ひずみ理論に基づく線形圧密問題として扱う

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
uv run python qiita_10_consolidation/qiita_doboku_10.py
```

Notebookを使用する場合は、上の **Open in Colab** バッジから開くか、Jupyterで `qiita_doboku_10.ipynb` を開いて上から順番に実行してください。

> この教材は学習用の簡略化されたモデルです。実地盤の設計や沈下予測・安全性の判断には使用しないでください。
