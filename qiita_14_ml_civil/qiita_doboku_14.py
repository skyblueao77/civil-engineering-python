# ruff: noqa: E501, E402, E741
#
# このファイルは、Vol.8（単純梁）と Vol.10（一次元圧密）の解析結果を
# scikit-learn で学習させ、内挿性能・外挿性能・物理モデルとの違いを比較する教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_14_ml_civil/qiita_doboku_14.py
#
# ※ 学習用の簡略モデルです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * Vol.8（単純梁）、Vol.10（一次元圧密）、Vol.13（scikit-learn入門）を読んだ方
# * 物理シミュレーションの結果を機械学習（サロゲートモデル）で近似するとどうなるか試してみたい方
# * 「物理モデル vs 機械学習」の本質的な違いを、内挿・外挿実験を通して理解したい方
# :::
# :::note warn
# **この記事を読む前に**
#
# * 本記事は筆者個人の学習記録であり、所属する大学や特定の団体の公式見解ではありません。
# * 本記事の内容には十分注意を払っていますが、正確性や完全性を保証するものではありません。
# * 本記事で扱う計算は学習を目的とした簡略化されたモデルです。実務上の構造・地盤設計には使用しないでください。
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_14_ml_civil/qiita_doboku_14.ipynb)
#
# # はじめに
#
# Vol.8 の最後で予告した通り、今回は **「物理シミュレーションで生成した大量のデータ」を機械学習で学習する** ことに挑戦します。
#
# 高度な FEM や CFD（数値流体解析）では 1 ケースの計算に数時間かかることもあります。そこで、事前に物理シミュレーションで作ったデータで機械学習モデル（**サロゲートモデル／代理モデル**）を訓練しておけば、新しい条件に対する予測を **数ミリ秒** で返せるようになります。
#
# ただし、そこには必ず「精度の限界」や「外挿時の破綻」が存在します。今回は、正解（解析解）が分かっている **Vol.8 の単純梁** と **Vol.10 の一次元圧密** を使って、機械学習の得意・不得意を徹底的に検証しましょう。

# %% [markdown]
# # 1. Vol.8（梁）と Vol.10（圧密）の物理モデルを準備する
#
# Google Colab でも単体でそのまま実行できるよう、Vol.8 と Vol.10 の理論式関数を定義します。

# %%
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler


# --- Vol.8: 単純支持梁・等分布荷重の最大たわみ ---
def max_deflection(L, q, E, I_inertia):
    """最大たわみ delta_max [m] を計算する（Vol.8 準拠）。"""
    return 5.0 * q * (L**4) / (384.0 * E * I_inertia)


# --- Vol.10: Terzaghi一次元圧密の過剰間隙水圧 ---
def terzaghi_pore_pressure(z, t_sec, u0, cv, Hd, n_terms=200):
    """過剰間隙水圧 u(z, t) をフーリエ級数で計算する（Vol.10 準拠）。"""
    z_arr = np.asarray(z, dtype=float)
    tv_arr = cv * np.asarray(t_sec, dtype=float) / (Hd**2)
    u = np.zeros(np.broadcast_shapes(z_arr.shape, tv_arr.shape), dtype=float)
    for k in range(n_terms):
        lam = (2 * k + 1) * np.pi / 2.0
        u += (
            (4.0 * u0 / ((2 * k + 1) * np.pi))
            * np.sin(lam * z_arr / Hd)
            * np.exp(-(lam**2) * tv_arr)
        )
    return u


def generate_beam_dataset(n_samples=600, L_min=5.0, L_max=15.0, seed=42):
    """梁の長さ L・荷重 q・ヤング係数 E・断面二次モーメントから最大たわみを生成。"""
    rng = np.random.default_rng(seed)
    L = rng.uniform(L_min, L_max, size=n_samples)
    q_kN_m = rng.uniform(5.0, 30.0, size=n_samples)
    E_GPa = rng.uniform(150.0, 250.0, size=n_samples)
    I_1e5 = rng.uniform(4.0, 20.0, size=n_samples)  # 10^-5 m^4 単位

    delta_mm = max_deflection(L, q_kN_m * 1000.0, E_GPa * 1e9, I_1e5 * 1e-5) * 1000.0
    return pd.DataFrame(
        {
            "L_m": L,
            "q_kN_m": q_kN_m,
            "E_GPa": E_GPa,
            "I_1e5_m4": I_1e5,
            "delta_max_mm": delta_mm,
        }
    )


df_beam = generate_beam_dataset(n_samples=600, L_min=5.0, L_max=15.0)
print(df_beam.head())
d_min, d_max = df_beam["delta_max_mm"].min(), df_beam["delta_max_mm"].max()
print(f"梁データ件数: {len(df_beam)}, delta_max範囲: {d_min:.2f} ~ {d_max:.2f} mm")

# %% [markdown]
# # 2. 梁データの学習と「内挿性能」の評価
#
# $L \in [5, 15]\ \mathrm{m}$ の範囲で生成した 600 件のデータを訓練（80%）と検証（20%）に分割し、以下 3 モデルを学習させます。
#
# * `Ridge`（線形回帰）
# * `Poly(deg=3)+Ridge`（3次多項式回帰）
# * `HistGradientBoostingRegressor`（scikit-learn の高速な勾配ブースティング木）

# %%
beam_features = ["L_m", "q_kN_m", "E_GPa", "I_1e5_m4"]
Xb = df_beam[beam_features]
yb = df_beam["delta_max_mm"]

Xb_train, Xb_val, yb_train, yb_val = train_test_split(
    Xb, yb, test_size=0.2, random_state=42
)

beam_models = {
    "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
    "Poly(deg=3)+Ridge": make_pipeline(
        StandardScaler(), PolynomialFeatures(degree=3), Ridge(alpha=1.0)
    ),
    "HistGBT": HistGradientBoostingRegressor(max_depth=6, random_state=42),
}

rows_beam = []
for name, model in beam_models.items():
    model.fit(Xb_train, yb_train)
    pred = model.predict(Xb_val)
    rows_beam.append(
        {
            "Model": name,
            "MAE [mm]": mean_absolute_error(yb_val, pred),
            "RMSE [mm]": root_mean_squared_error(yb_val, pred),
            "R2": r2_score(yb_val, pred),
        }
    )

print("=== 梁データ（内挿領域 L in [5, 15] m）の評価 ===")
print(pd.DataFrame(rows_beam).round(4))

# %% [markdown]
# # 3. 梁データの「外挿実験」と物理的特徴量エンジニアリングの威力
#
# 次に、学習に使っていない長スパン領域 $L \in [15, 22]\ \mathrm{m}$ でどうなるか確認しましょう。
#
# さらに、ここで面白い実験を行います。理論式 $\delta_{\max} = \frac{5 q L^4}{384 E I}$ の両辺の **対数** をとると、
#
# $$\log(\delta_{\max}) = \log\!\left(\frac{5}{384}\right) + \log q + 4\log L - \log E - \log I$$
#
# と **完全な線形関係** になります！ 特徴量と目的変数を対数変換して線形回帰に与えたモデル（`Log-Space Ridge`）も同時に比較してみましょう。

# %%
# 対数空間で線形回帰を学習する物理知識活用モデル
log_ridge = Ridge(alpha=1e-6)
log_ridge.fit(np.log(Xb_train), np.log(yb_train))

L_sweep = np.linspace(5.0, 22.0, 171)
q_fix, E_fix, I_fix = 10.0, 200.0, 8.0
X_sweep_beam = pd.DataFrame(
    {
        "L_m": L_sweep,
        "q_kN_m": q_fix,
        "E_GPa": E_fix,
        "I_1e5_m4": I_fix,
    }
)
y_sweep_beam_true = (
    max_deflection(L_sweep, q_fix * 1000.0, E_fix * 1e9, I_fix * 1e-5) * 1000.0
)

fig, ax = plt.subplots(figsize=(9, 5))
ax.axvspan(5.0, 15.0, color="green", alpha=0.08, label="Training Domain (L <= 15 m)")
ax.plot(L_sweep, y_sweep_beam_true, "k-", linewidth=2.8, label="Analytical (Vol.8)")

for name, model in beam_models.items():
    ax.plot(L_sweep, model.predict(X_sweep_beam), "--", linewidth=1.8, label=name)

y_pred_log = np.exp(log_ridge.predict(np.log(X_sweep_beam)))
ax.plot(
    L_sweep,
    y_pred_log,
    ":",
    color="tab:red",
    linewidth=2.5,
    label="Log-Space Ridge (Physics-Aware)",
)

ax.set_xlabel("Beam Length L [m]")
ax.set_ylabel("Maximum Deflection delta_max [mm]")
ax.set_title("Beam Deflection: Interpolation vs. Extrapolation (L > 15 m)")
ax.grid(True)
ax.legend()
plt.tight_layout()
plt.show()

# 外挿領域 (L > 15 m) だけの RMSE を数値で確認
mask_extrap = L_sweep > 15.0
for name, model in beam_models.items():
    rmse_ex = root_mean_squared_error(
        y_sweep_beam_true[mask_extrap], model.predict(X_sweep_beam[mask_extrap])
    )
    print(f"[外挿 L>15m] {name:<18s} RMSE = {rmse_ex:.3f} mm")
rmse_ex_log = root_mean_squared_error(
    y_sweep_beam_true[mask_extrap], y_pred_log[mask_extrap]
)
print(f"[外挿 L>15m] {'Log-Space Ridge':<18s} RMSE = {rmse_ex_log:.6f} mm")

# %% [markdown]
# **結果の意味は明白です！**
#
# * `HistGBT`（木モデル）は $L > 15\ \mathrm{m}$ で定数になり、外挿で完全に大外れします
# * `Ridge`（生の線形回帰）は $L^4$ の急上昇に追いつけません
# * `Poly(deg=3)+Ridge` は 3 次までしか持たないため 4 次曲線から徐々に離れます
# * 一方、次元解析・対数変換という **土木工学の物理知識** を入れた `Log-Space Ridge` は、$L = 22\ \mathrm{m}$ の外挿域でも理論解と完全に一致します！

# %% [markdown]
# # 4. Vol.10（一次元圧密）の計算結果を機械学習する
#
# 次に、時間 $t$ と深さ $z$ の 2 変数から過剰間隙水圧 $u(z, t)$ を予測するタスクを考えます（$H = 10\ \mathrm{m}, H_d = 5\ \mathrm{m}, c_v = 1.0 \times 10^{-6}\ \mathrm{m^2/s}, u_0 = 100\ \mathrm{kPa}$）。
#
# ここでは **$0 \le t \le 365\ \mathrm{days}$** の範囲のデータを使ってモデルを学習し、
#
# * 内挿性能：$0 \le t \le 365\ \mathrm{days}$ 内のランダムな検証点
# * 外挿性能：**将来時刻 $t = 550\ \mathrm{days}$** の過剰間隙水圧分布
#
# がどう予測されるかを確認します。

# %%
H = 10.0
Hd = H / 2.0
cv = 1.0e-6
u0 = 100_000.0
SEC_PER_DAY = 86_400.0

z_pts = np.linspace(0.0, H, 41)
t_pts_train = np.linspace(1.0, 365.0, 50)  # t=0 の初期不連続を避け 1〜365日
Z_m, T_m = np.meshgrid(z_pts, t_pts_train, indexing="ij")
U_m = terzaghi_pore_pressure(Z_m, T_m * SEC_PER_DAY, u0, cv, Hd) / 1000.0

X_consol = np.column_stack([Z_m.ravel(), T_m.ravel()])
y_consol = U_m.ravel()

Xc_tr, Xc_val, yc_tr, yc_val = train_test_split(
    X_consol, y_consol, test_size=0.2, random_state=42
)

rf_consol = RandomForestRegressor(n_estimators=150, max_depth=12, random_state=42)
poly_consol = make_pipeline(
    StandardScaler(), PolynomialFeatures(degree=4), Ridge(alpha=1.0)
)

rf_consol.fit(Xc_tr, yc_tr)
poly_consol.fit(Xc_tr, yc_tr)

pred_rf_c = rf_consol.predict(Xc_val)
pred_poly_c = poly_consol.predict(Xc_val)
print(
    f"[圧密内挿] RandomForest "
    f"RMSE = {root_mean_squared_error(yc_val, pred_rf_c):.3f} kPa, "
    f"R2 = {r2_score(yc_val, pred_rf_c):.5f}"
)
print(
    f"[圧密内挿] Poly(deg=4)  "
    f"RMSE = {root_mean_squared_error(yc_val, pred_poly_c):.3f} kPa, "
    f"R2 = {r2_score(yc_val, pred_poly_c):.5f}"
)

# 内挿 (t=100日) と外挿 (t=550日) の比較プロット
fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
for ax, day, title in [
    (axes[0], 100.0, "Interpolation (t = 100 days <= 365 d)"),
    (axes[1], 550.0, "Extrapolation (t = 550 days > 365 d)"),
]:
    X_eval = np.column_stack([z_pts, np.full_like(z_pts, day)])
    u_true_day = terzaghi_pore_pressure(z_pts, day * SEC_PER_DAY, u0, cv, Hd) / 1000.0
    ax.plot(u_true_day, z_pts, "k-", linewidth=2.5, label="Analytical (Vol.10)")
    ax.plot(rf_consol.predict(X_eval), z_pts, "--", linewidth=2, label="RandomForest")
    ax.plot(
        poly_consol.predict(X_eval),
        z_pts,
        ":",
        linewidth=2.2,
        label="Poly(deg=4)+Ridge",
    )
    ax.invert_yaxis()
    ax.set_xlabel("Excess Pore Water Pressure u [kPa]")
    ax.set_ylabel("Depth z [m]")
    ax.set_title(title)
    ax.grid(True)
    ax.legend()

plt.tight_layout()
plt.show()

# %% [markdown]
# 外挿側（右図 $t = 550\ \mathrm{days}$）に注目してください！
#
# * **RandomForest**: $t = 365\ \mathrm{days}$ 時点の値のままとどまり、それ以上圧密が進まない
# * **Poly(deg=4)+Ridge**: 4次多項式が外挿側で暴れて **負の過剰間隙水圧（$u < 0$）** や **排水境界条件（$u(0)=u(10)=0$）の破綻** を起こしている
#
# つまり、通常の機械学習は **「境界条件」も「時間発展の支配方程式 $\partial u/\partial t = c_v \partial^2 u/\partial z^2$」も知らない** ため、観測範囲外へ出ると平気で物理法則に反する値を出力してしまいます。

# %% [markdown]
# # 5. 「物理モデル vs 機械学習」を整理する
#
# | 比較軸 | 物理モデル（解析解・FDM・FEM） | 機械学習（scikit-learn サロゲート） |
# | --- | --- | --- |
# | 根拠 | 支配方程式・境界条件・保存則 | 入力と出力の統計的相関・パターン |
# | 大量データ | 不要（パラメータのみで解ける） | 必要（学習データの生成・収集が必要） |
# | 内挿精度 | 非常に高い | データが十分にあれば非常に高い |
# | 外挿性能 | 物理法則が成り立つ限り高い | **原則として低い（定数化・発散のリスク）** |
# | 推論速度 | 大規模FEM/CFDは遅い | 学習後は数ミリ秒で超高速 |
# | 物理法則との整合 | 自動的に満たす | 保証されない（負の水圧・境界条件違反など） |
#
# # まとめ
#
# 今回は、Vol.8（梁）と Vol.10（圧密）の計算結果を scikit-learn で機械学習し、内挿性能と外挿性能を検証しました。
#
# * 学習データ範囲内（内挿）では $R^2 > 0.99$ の高精度なサロゲートモデルが作れることを確認しました
# * 梁の例では、物理的な対数変換を使うことで外挿誤差を劇的に抑えられることを確かめました
# * 一方、圧密の時間外挿では、物理方程式を知らない通常の機械学習モデルが「排水進まず」や「負の過剰間隙水圧」という物理破綻を起こすことを確認しました
#
# 次回（Vol.15）からは、**PyTorch を用いたディープラーニング（ニューラルネットワーク）** に入り、最終的には「物理法則そのものをニューラルネットワークの損失関数に組み込む **PINN**」へと進んでいきます。
#
# ---
#
# ## 参考
#
# * scikit-learn Documentation: https://scikit-learn.org/stable/
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
