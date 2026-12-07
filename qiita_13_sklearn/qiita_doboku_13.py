# ruff: noqa: E501, E402, E741
#
# このファイルは、scikit-learn を用いた機械学習の基礎を
# 土木工学の回帰問題（コンクリート強度の予測）を通して学ぶ教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_13_sklearn/qiita_doboku_13.py
#
# ※ 学習用の簡略モデル・合成データです。実務上の配合設計や品質判定には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * pandas、NumPy、Matplotlibの基本を理解している方
# * 機械学習（scikit-learn）を土木工学のデータ分析・予測に活かしてみたい方
# * 機械学習モデルを評価するときの指標や「外挿の危険性」を正しく理解したい方
# :::
# :::note warn
# **この記事を読む前に**
#
# * 本記事は筆者個人の学習記録であり、所属する大学や特定の団体の公式見解ではありません。
# * 本記事の内容には十分注意を払っていますが、正確性や完全性を保証するものではありません。
# * 本記事で扱うデータとモデルは学習目的のサンプルです。実務上の設計・施工管理には適用法令・示方書等をご確認ください。
# :::
#
# これまでの記事一覧はこちらから
#
# [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)
#
# この連載のGitHubリポジトリはこちら
#
# [https://github.com/skyblueao77/civil-engineering-python](https://github.com/skyblueao77/civil-engineering-python)
#
# 今回の記事の内容を気軽に実行したい方は、Google ColabからNotebookを実行できます。
#
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_13_sklearn/qiita_doboku_13.ipynb)
#
# # はじめに
#
# これまで（Vol.8〜12）は、支配方程式や理論式という「物理ルール」をプログラムに書いて答えを求める手法を学んできました。
#
# しかし、実際の土木の現場では、
#
# * 材料配合や地盤条件が複雑で、きれいな理論式だけでは表せない
# * 過去の計測データや配合試験データが大量に蓄積されている
#
# という場面も多くあります。そこで登場するのが、**大量のデータから入力と出力のルール（関係式）を自動で学習する「機械学習（Machine Learning）」** です。
#
# 今回は Python の標準的な機械学習ライブラリ **scikit-learn** を使い、基礎から正しい評価・注意点までを一気に整理します。

# %% [markdown]
# # 1. 機械学習と教師あり学習の基本用語
#
# 物理シミュレーションと機械学習（教師あり学習の回帰）の対比は次の通りです。
#
# ```text
# 物理モデル： 入力 (条件) + 物理式 (人間が与える)  ──→ 出力 (応答)
# 教師ありML： 入力 (X)    + 出力 (y) のペア         ──→ モデルが近似ルールを学習
# ```
#
# * **特徴量（Features, `X`）**: 予測の手がかりとなる入力データ（例：水セメント比、材齢、セメント量）
# * **目的変数（Target, `y`）**: 予測したい数値（例：コンクリート圧縮強度 $f'_c\ [\mathrm{MPa}]$）
# * **訓練データ / テストデータ（`train_test_split`）**: 学習に使うデータと、未知データへの汎用性（汎化性能）を測る評価用データを必ず分けます

# %% [markdown]
# # 2. 土木データの準備（コンクリート圧縮強度の模擬データ）
#
# コンクリート工学の基本法則である「**水セメント比則（W/C が小さいほど強度は高い）**」と「**材齢による強度発現（対数的に伸びる）**」をベースに、実験ばらつき（ノイズ）を含んだ 300 件の模擬試験データを作成します。

# %%
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler


def create_concrete_dataset(n_samples=300, seed=42):
    """土木材料学習用の模擬コンクリート圧縮強度データセットを生成する。"""
    rng = np.random.default_rng(seed)
    wc_ratio = rng.uniform(0.35, 0.65, size=n_samples)  # 水セメント比 W/C [-]
    age_days = rng.choice([7, 14, 28, 56, 91], size=n_samples)  # 材齢 [日]
    cement = rng.uniform(280.0, 460.0, size=n_samples)  # 単位セメント量 [kg/m^3]
    fly_ash = rng.uniform(0.0, 80.0, size=n_samples)  # フライアッシュ [kg/m^3]

    # Abrams型の非線形関係 + 材齢効果 + 誤差ノイズ
    strength_true = (
        95.0 * np.exp(-2.3 * wc_ratio)
        + 6.5 * np.log1p(age_days)
        + 0.015 * (cement - 350.0)
        + 0.03 * fly_ash
    )
    noise = rng.normal(0.0, 1.8, size=n_samples)
    strength = strength_true + noise

    return pd.DataFrame(
        {
            "wc_ratio": wc_ratio,
            "age_days": age_days.astype(float),
            "cement_kg_m3": cement,
            "fly_ash_kg_m3": fly_ash,
            "strength_MPa": strength,
        }
    )


df = create_concrete_dataset()
print(df.head())
print(df.describe().round(2))

# %% [markdown]
# # 3. データ分割と `Pipeline`（データリーク防止のベストプラクティス）
#
# scikit-learn では、標準化（`StandardScaler`）などの前処理とモデルを **`Pipeline`（`make_pipeline`）** にまとめるのが現代の標準ベストプラクティスです。
#
# もし分割前に全データで `StandardScaler` を適用すると、テストデータの平均・分散の情報が学習側へ漏れる **データリーク（Data Leakage）** が起きてしまいます。`Pipeline` を使えば、学習データの統計量だけでスケーリングし、テストデータにはその変換をそのまま適用してくれます。

# %%
feature_cols = ["wc_ratio", "age_days", "cement_kg_m3", "fly_ash_kg_m3"]
X = df[feature_cols]
y = df["strength_MPa"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

print(f"訓練データ: {len(X_train)} 件, テストデータ: {len(X_test)} 件")

# %% [markdown]
# # 4. 線形モデルと非線形モデルを比較する
#
# ここでは次の 3 つのモデルを比較します。
#
# 1. **線形回帰（`LinearRegression`）**: 特徴量の一次結合で予測
# 2. **多項式＋Ridge回帰（`PolynomialFeatures(degree=2)` + `Ridge`）**: 特徴量の2乗・交差項も使う正則化線形モデル
# 3. **ランダムフォレスト（`RandomForestRegressor`）**: 多数の決定木を組み合わせた代表的な非線形モデル
#
# 評価指標には以下の 3 つを使用します（scikit-learn 1.4 以降では `root_mean_squared_error` を直接使うのが推奨されており、`mean_squared_error(..., squared=False)` は 1.6 で廃止されました）。
#
# * **MAE**: 誤差の絶対値の平均（外れ値に強く、元の単位 [MPa] で解釈しやすい）
# * **RMSE**: 二乗平均平方根誤差（大きな外れ値を強く罰する）
# * **$R^2$（決定係数）**: 1.0 に近いほどデータのばらつきをよく説明できている

# %%
models = {
    "LinearRegression": make_pipeline(StandardScaler(), LinearRegression()),
    "Poly(deg=2)+Ridge": make_pipeline(
        StandardScaler(), PolynomialFeatures(degree=2), Ridge(alpha=1.0)
    ),
    "RandomForest": RandomForestRegressor(
        n_estimators=200, max_depth=8, random_state=42
    ),
}


def evaluate_regression(model, X_tr, y_tr, X_te, y_te):
    model.fit(X_tr, y_tr)
    pred_tr = model.predict(X_tr)
    pred_te = model.predict(X_te)
    return {
        "Train RMSE": root_mean_squared_error(y_tr, pred_tr),
        "Test MAE": mean_absolute_error(y_te, pred_te),
        "Test RMSE": root_mean_squared_error(y_te, pred_te),
        "Test R2": r2_score(y_te, pred_te),
    }, pred_te


metrics_rows = []
preds_test = {}
for name, model in models.items():
    m, p_te = evaluate_regression(model, X_train, y_train, X_test, y_test)
    m["Model"] = name
    metrics_rows.append(m)
    preds_test[name] = p_te

df_metrics = pd.DataFrame(metrics_rows)[
    ["Model", "Train RMSE", "Test MAE", "Test RMSE", "Test R2"]
]
print(df_metrics.round(3))

# %% [markdown]
# # 5. 過学習（Overfitting）と交差検証
#
# 決定木系モデルで `max_depth` を無制限（`None`）にすると、訓練データのノイズまで丸暗記してしまい、訓練誤差はほぼゼロなのにテスト誤差が悪化する **過学習（Overfitting）** が起きます。
#
# 木の深さ `max_depth` を変えながら訓練誤差・テスト誤差および 5-fold 交差検証スコアを比較してみましょう。

# %%
depths = [2, 4, 6, 8, 12, None]
train_rmses, test_rmses, cv_rmses = [], [], []

for d in depths:
    rf = RandomForestRegressor(n_estimators=100, max_depth=d, random_state=42)
    rf.fit(X_train, y_train)
    train_rmses.append(root_mean_squared_error(y_train, rf.predict(X_train)))
    test_rmses.append(root_mean_squared_error(y_test, rf.predict(X_test)))
    scores = cross_val_score(
        rf, X_train, y_train, cv=5, scoring="neg_root_mean_squared_error"
    )
    cv_rmses.append(-scores.mean())

depth_labels = [str(d) if d is not None else "None" for d in depths]
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(depth_labels, train_rmses, "o-", label="Train RMSE")
ax.plot(depth_labels, test_rmses, "s-", label="Test RMSE")
ax.plot(depth_labels, cv_rmses, "^--", label="5-Fold CV RMSE")
ax.set_xlabel("RandomForest max_depth")
ax.set_ylabel("RMSE [MPa]")
ax.set_title("Bias-Variance Tradeoff & Overfitting Check")
ax.grid(True)
ax.legend()
plt.tight_layout()
plt.show()

# %% [markdown]
# `max_depth=None` に向かうほど `Train RMSE` だけが急激に下がり、`Test / CV RMSE` との乖離（過学習の兆候）が大きくなることが確認できます。

# %% [markdown]
# # 6. 土木問題で最重要の注意点：「内挿」と「外挿」
#
# テストデータで高い $R^2$ が出ても、それで安心してはいけません。
#
# 今回は学習データを $W/C \in [0.35, 0.65]$ の範囲で作りましたが、もし学習範囲を超えた高強度コンクリート（$W/C = 0.25$）や低強度領域（$W/C = 0.80$）を予測（**外挿: Extrapolation**）したらどうなるでしょうか？
#
# 特に **RandomForest などの決定木ベースモデルは、訓練データの最小値・最大値の外側で予測値が完全に水平（定数）に張り付く** という決定的な性質があります。実験で確認しましょう。

# %%
wc_sweep = np.linspace(0.20, 0.85, 200)
X_sweep = pd.DataFrame(
    {
        "wc_ratio": wc_sweep,
        "age_days": 28.0,
        "cement_kg_m3": 360.0,
        "fly_ash_kg_m3": 30.0,
    }
)

# ノイズなしの真の理論傾向
y_sweep_true = (
    95.0 * np.exp(-2.3 * wc_sweep)
    + 6.5 * np.log1p(28.0)
    + 0.015 * (360.0 - 350.0)
    + 0.03 * 30.0
)

fig, ax = plt.subplots(figsize=(9, 5))
ax.axvspan(
    0.35, 0.65, color="green", alpha=0.08, label="Training Domain (Interpolation)"
)
ax.plot(wc_sweep, y_sweep_true, "k-", linewidth=2.5, label="True Underlying Trend")

for name, model in models.items():
    ax.plot(wc_sweep, model.predict(X_sweep), "--", linewidth=2, label=name)

ax.set_xlabel("Water-Cement Ratio W/C [-]")
ax.set_ylabel("Compressive Strength [MPa]")
ax.set_title("Interpolation vs. Extrapolation Behavior Across ML Models")
ax.grid(True)
ax.legend()
plt.tight_layout()
plt.show()

# %% [markdown]
# 緑色の帯（**内挿領域** $0.35 \le W/C \le 0.65$）では RandomForest も多項式回帰も真の曲線に非常に良く合っています。
#
# しかし帯の外側（**外挿領域**）を見ると：
#
# * **RandomForest**: 訓練範囲外の傾きを一切表現できず、完全に横ばいになっている
# * **LinearRegression**: 指数関数的な湾曲を追えず、直線のまま外れていく
# * **Poly(deg=2)+Ridge**: 比較的うまく追従しているが、さらに遠くへ外挿すると2次関数が反転するリスクがある
#
# 土木工学の設計・照査では「過去の試験データにない極端な条件（大地震、異常豪雨、大スパン）」が最も重要になります。**機械学習モデルの「内挿精度」だけを見て外挿領域に適用するのは非常に危険** です。

# %% [markdown]
# # まとめ
#
# 今回は、土木工学のための **scikit-learn 入門** として機械学習の基本ワークフローを実装しました。
#
# * `train_test_split` と `Pipeline` + `StandardScaler` を使ってデータリークを防ぎながら前処理・学習を行う方法を確認しました
# * `LinearRegression`・多項式＋`Ridge`・`RandomForestRegressor` を MAE / RMSE（`root_mean_squared_error`）/ $R^2$ で比較しました
# * 過学習のチェック方法（訓練誤差 vs テスト・交差検証誤差）と、**決定木モデルの「外挿で定数化する」弱点** を可視化して理解しました
#
# 次回（Vol.14）は、Vol.8（単純梁）と Vol.10（Terzaghi一次元圧密）の計算データを使って、**物理シミュレーション結果を機械学習で近似したときの内挿・外挿性能** をさらに深く検証します。
#
# ---
#
# ## 参考
#
# * scikit-learn Documentation: https://scikit-learn.org/stable/
# * scikit-learn `root_mean_squared_error`: https://scikit-learn.org/stable/modules/generated/sklearn.metrics.root_mean_squared_error.html
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
