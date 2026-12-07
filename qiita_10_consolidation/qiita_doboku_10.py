# ruff: noqa: E501, E402, E741
#
# このファイルは、Terzaghiの一次元圧密理論の解析解をPythonで計算・可視化する教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_10_consolidation/qiita_doboku_10.py
#
# ※ 学習用の簡略モデルです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * Pythonの基本文法、NumPy・Matplotlib・pandasの基礎を学んだ方
# * 土質力学の「一次元圧密」をPythonでシミュレーションしてみたい方
# * 数値計算や機械学習・PINN（物理法則を組み込んだニューラルネットワーク）の比較対象となる理論解を作りたい方
# :::
# :::note warn
# **この記事を読む前に**
#
# * 本記事は筆者個人の学習記録であり、所属する大学や特定の団体の公式見解ではありません。
# * 本記事の内容には十分注意を払っていますが、正確性や完全性を保証するものではありません。
# * 本記事を参考にする場合は、必ずご自身でも教科書、設計基準、最新の公式資料等をご確認ください。
# * 本記事で扱う計算は学習を目的とした簡略化されたモデルです。実務上の地盤解析・沈下設計・安全性の判断には使用しないでください。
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_10_consolidation/qiita_doboku_10.ipynb)
#
# # はじめに
#
# 第8回では「単純梁」、第9回では「2次元トラス」と構造力学の題材をPythonで解いてきました。
#
# 今回（第10回）からは、**地盤工学（土質力学）** の代表問題である **Terzaghi（テルツァーギ）の一次元圧密** に取り組みます。
#
# 軟弱粘土地盤の上に盛土や構造物を造ると、地盤内の間隙水が少しずつ排水され、時間をかけて沈下が進行します。この現象が **圧密（Consolidation）** です。
#
# 圧密は時間 $t$ と深さ $z$ の両方に依存する **偏微分方程式（PDE）** で表されるため、
#
# * 理論解（今回：Vol.10）
# * 有限差分法 FDM（Vol.11）
# * 機械学習・ニューラルネットワーク（Vol.14・16）
# * Physics-Informed Neural Network: PINN（Vol.20・21・22）
#
# へとつながる連載後半の「共通ベンチマーク問題」になります。

# %% [markdown]
# # 1. 圧密問題の設定と物理モデル
#
# 次のように、透水性の良い砂層に上下を挟まれた粘土層（**両面排水**）を考えます。
#
# ```text
# ─────────── 地表面・上部排水層（砂層：u = 0） ─────────── z = 0
#                     ↑ 排水
#     粘土層（層厚 H = 10 m, 最大排水距離 Hd = H/2 = 5 m）
#     圧密係数 cv, 初期過剰間隙水圧 u0 = 100 kPa
#                     ↓ 排水
# ─────────── 下部排水層（砂層：u = 0） ───────────────── z = H = 2Hd
# ```
#
# | 記号 | 意味 | 今回の設定値 |
# | --- | --- | ---: |
# | $H$ | 粘土層の全層厚 | $10.0\ \mathrm{m}$ |
# | $H_d$ | 最大排水距離（両面排水なら $H/2$、片面排水なら $H$） | $5.0\ \mathrm{m}$ |
# | $c_v$ | 圧密係数 | $1.0 \times 10^{-6}\ \mathrm{m^2/s}$ |
# | $u_0$ | 初期過剰間隙水圧（載荷直後の増分応力 $\Delta\sigma$ に相当） | $100\ \mathrm{kPa}$ |
#
# 単位系は計算ミスを防ぐため、基本単位（メートル $\mathrm{m}$、秒 $\mathrm{s}$、パスカル $\mathrm{Pa}$）に統一して計算し、表示やグラフ化の際に $\mathrm{day}$（日）や $\mathrm{kPa}$ に換算します。

# %% [markdown]
# # 2. Terzaghiの一次元圧密理論の整理
#
# Terzaghiの一次元圧密方程式は、深さ $z$・時間 $t$ における過剰間隙水圧 $u(z, t)$ について次の偏微分方程式（1次元拡散方程式と同じ形）で表されます。
#
# $$\frac{\partial u}{\partial t} = c_v \frac{\partial^2 u}{\partial z^2}$$
#
# ここで、境界条件と初期条件は次の通りです（両面排水、$z \in [0, 2H_d]$）。
#
# * **初期条件（IC）**: $u(z, 0) = u_0 \quad (0 < z < 2H_d)$
# * **境界条件（BC）**: $u(0, t) = 0, \quad u(2H_d, t) = 0 \quad (t > 0)$
#
# さらに、粘土層の厚さや土の透水性の違いをまとめて無次元化するために、**時間係数（Time factor）** $T_v$ を導入します。
#
# $$T_v = \frac{c_v t}{H_d^2}$$
#
# 無次元深さ $Z = z / H_d \in [0, 2]$ を使うと、圧密方程式はパラメータのない普遍的な形になります。
#
# $$\frac{\partial u}{\partial T_v} = \frac{\partial^2 u}{\partial Z^2}$$
#
# 変数分離法とフーリエ正弦級数展開によって得られる理論解は次の通りです。
#
# $$u(z, t) = \sum_{m=0}^{\infty} \frac{4 u_0}{(2m+1)\pi} \sin\!\left(\frac{(2m+1)\pi z}{2 H_d}\right) \exp\!\left(-\left(\frac{(2m+1)\pi}{2}\right)^2 T_v\right)$$
#
# また、粘土層全体の平均圧密度 $U(T_v)$ は次のように表されます。
#
# $$U(T_v) = 1 - \frac{\int_0^{2H_d} u(z, t)\,dz}{2 H_d u_0} = 1 - \sum_{m=0}^{\infty} \frac{8}{(2m+1)^2 \pi^2} \exp\!\left(-\left(\frac{(2m+1)\pi}{2}\right)^2 T_v\right)$$
#
# ※ **片面排水（底面非排水 $\frac{\partial u}{\partial z}(H_d, t) = 0$）** の場合も、$H_d = H$ として同じ式を $z \in [0, H_d]$ に適用すればそのまま一致します（$z = H_d$ で $\cos(\frac{(2m+1)\pi}{2}) = 0$ となるため）。

# %% [markdown]
# # 3. 理論解をPython関数として実装する

# %%
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def time_factor(t_sec, cv, Hd):
    """経過時間 t [s] から無次元時間係数 Tv を計算する。"""
    return cv * np.asarray(t_sec, dtype=float) / (Hd**2)


def terzaghi_pore_pressure(z, t_sec, u0, cv, Hd, n_terms=200):
    """Terzaghi一次元圧密の過剰間隙水圧 u(z, t) をフーリエ級数で計算する。

    Parameters
    ----------
    z : float or numpy.ndarray
        深さ [m]（両面排水なら 0 <= z <= 2*Hd、片面排水なら 0 <= z <= Hd）
    t_sec : float or numpy.ndarray
        経過時間 [s]
    u0 : float
        初期過剰間隙水圧 [Pa]（または [kPa]）
    cv : float
        圧密係数 [m^2/s]
    Hd : float
        最大排水距離 [m]
    n_terms : int
        フーリエ級数の打ち切り項数

    Returns
    -------
    u : numpy.ndarray
        過剰間隙水圧（入力 z, t_sec のブロードキャスト形状）
    """
    z_arr = np.asarray(z, dtype=float)
    tv_arr = time_factor(t_sec, cv, Hd)

    u = np.zeros(np.broadcast_shapes(z_arr.shape, tv_arr.shape), dtype=float)
    for k in range(n_terms):
        lam = (2 * k + 1) * np.pi / 2.0
        u += (
            (4.0 * u0 / ((2 * k + 1) * np.pi))
            * np.sin(lam * z_arr / Hd)
            * np.exp(-(lam**2) * tv_arr)
        )
    return float(u) if u.ndim == 0 else u


def terzaghi_consolidation_degree(tv, n_terms=200):
    """平均圧密度 U(Tv) をフーリエ級数で計算する（0 <= U <= 1）。"""
    tv_arr = np.asarray(tv, dtype=float)
    remaining = np.zeros_like(tv_arr, dtype=float)
    for k in range(n_terms):
        lam = (2 * k + 1) * np.pi / 2.0
        remaining += (8.0 / ((2 * k + 1) ** 2 * np.pi**2)) * np.exp(-(lam**2) * tv_arr)
    return 1.0 - remaining


# 動作テスト（Tv = 0.197 で U ≈ 0.50, Tv = 0.848 で U ≈ 0.90 になるか確認）
print(f"U(Tv=0.197) = {terzaghi_consolidation_degree(0.197):.4f} (理論目安: 0.50)")
print(f"U(Tv=0.848) = {terzaghi_consolidation_degree(0.848):.4f} (理論目安: 0.90)")

# %% [markdown]
# 土質力学の教科書でおなじみの「$U = 50\%$ のとき $T_v \approx 0.197$」「$U = 90\%$ のとき $T_v \approx 0.848$」が見事に再現できました！
#
# ※ 上記の `terzaghi_pore_pressure` 関数は、可読性を重視してループ実装にしています（項数 `n_terms=200` 程度であれば NumPy 配列演算で一瞬で計算できます）。

# %% [markdown]
# # 4. 打ち切り項数 $N$ とギブス現象の確認
#
# フーリエ級数は無限級数ですが、コンピュータ上では有限項 $N$ で打ち切ります。
#
# 特に $t = 0$（$T_v = 0$）付近では、境界 $z = 0$ で $u = 0$ なのに内部で $u = u_0$ という不連続があるため、項数 $N$ が少ないと波打つ **ギブス現象（Gibbs phenomenon）** が現れます。これを実際にプロットして確認しましょう。

# %%
H = 10.0  # 粘土層厚 [m]
Hd = H / 2.0  # 両面排水の最大排水距離 [m]
cv = 1.0e-6  # 圧密係数 [m^2/s]
u0 = 100_000.0  # 初期過剰間隙水圧 [Pa] (= 100 kPa)

z_grid = np.linspace(0.0, H, 201)
t_very_early = 0.5 * 86_400.0  # 0.5日後（Tv ≈ 0.0017）

fig, ax = plt.subplots(figsize=(8, 4.5))
for n_t in [5, 20, 200]:
    u_test = terzaghi_pore_pressure(z_grid, t_very_early, u0, cv, Hd, n_terms=n_t)
    ax.plot(u_test / 1000.0, z_grid, label=f"n_terms = {n_t}")

ax.invert_yaxis()
ax.set_xlabel("Excess Pore Water Pressure u [kPa]")
ax.set_ylabel("Depth z [m]")
ax.set_title("Effect of Fourier Series Truncation at Early Time (t = 0.5 day)")
ax.grid(True)
ax.legend()
plt.tight_layout()
plt.show()

# %% [markdown]
# `n_terms = 5` では中央付近が大きく波打っていますが、`n_terms = 200` にすると滑らかで正確な初期分布が得られています。以降の計算では十分な精度が得られる `n_terms = 200` を基準とします。

# %% [markdown]
# # 5. 深さ方向の過剰間隙水圧分布（等時曲線）を可視化する
#
# 経過時間 $t$ ごとに深さ方向の過剰間隙水圧 $u(z, t)$ を描いたグラフを **等時曲線（Isochrone）** と呼びます。排水面（$z = 0\ \mathrm{m}$ と $z = 10\ \mathrm{m}$）から水が抜けていく様子を確認しましょう。

# %%
days_list = [1, 10, 30, 100, 365, 730]
SEC_PER_DAY = 86_400.0

fig, ax = plt.subplots(figsize=(7.5, 5.5))
ax.axvline(
    u0 / 1000.0,
    color="black",
    linestyle="--",
    linewidth=1.2,
    label="t = 0 day (u0 = 100 kPa)",
)

for day in days_list:
    t_sec = day * SEC_PER_DAY
    tv = time_factor(t_sec, cv, Hd)
    u_prof = terzaghi_pore_pressure(z_grid, t_sec, u0, cv, Hd, n_terms=200)
    ax.plot(u_prof / 1000.0, z_grid, linewidth=2, label=f"t = {day} d (Tv = {tv:.3f})")

ax.invert_yaxis()
ax.set_xlabel("Excess Pore Water Pressure u [kPa]")
ax.set_ylabel("Depth z [m]")
ax.set_title("1D Consolidation Isochrones (Double Drainage, Hd = 5 m)")
ax.set_xlim(-2, 105)
ax.grid(True)
ax.legend(loc="lower left", fontsize=9)
plt.tight_layout()
plt.show()

# %% [markdown]
# 上下の排水境界（$z = 0\ \mathrm{m}, 10\ \mathrm{m}$）では常に $u = 0$ となり、層中央（$z = 5\ \mathrm{m}$）の過剰間隙水圧が最も遅くまで残ることが分かります。

# %% [markdown]
# # 6. 時間変化と圧密度曲線（$U - T_v$ 曲線）を可視化する
#
# 次に、層中央（$z = H_d = 5\ \mathrm{m}$）での過剰間隙水圧の時間変化と、粘土層全体の平均圧密度 $U(T_v)$ の推移を計算します。
#
# 実務や教科書でよく使われる **近似式**（Terzaghi の近似式）とも比較してみましょう。
#
# * $U < 0.60$ の範囲：$T_v \approx \frac{\pi}{4} U^2 \iff U \approx \sqrt{\frac{4 T_v}{\pi}}$
# * $U \ge 0.60$ の範囲：$T_v \approx -0.9332 \log_{10}(1 - U) - 0.0851$

# %%
tv_curve = np.logspace(-4, 0.5, 300)
U_exact = terzaghi_consolidation_degree(tv_curve, n_terms=200)

# 近似式による逆算・比較
U_approx_low = np.sqrt(4.0 * tv_curve / np.pi)
U_approx_high = 1.0 - 10.0 ** (-(tv_curve + 0.0851) / 0.9332)

fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))

# 左図：経過日数 vs 層中央の水圧 & 平均圧密度
days_dense = np.linspace(0.0, 1000.0, 201)
t_dense_sec = days_dense * SEC_PER_DAY
u_mid = terzaghi_pore_pressure(Hd, t_dense_sec, u0, cv, Hd, n_terms=200)
U_time = terzaghi_consolidation_degree(time_factor(t_dense_sec, cv, Hd), n_terms=200)

axes[0].plot(
    days_dense, u_mid / 1000.0, color="tab:blue", linewidth=2, label="u(z=Hd, t) [kPa]"
)
axes[0].set_xlabel("Time [days]")
axes[0].set_ylabel("Mid-plane Pore Pressure [kPa]", color="tab:blue")
axes[0].grid(True)

ax0_r = axes[0].twinx()
ax0_r.plot(
    days_dense,
    U_time * 100.0,
    color="tab:red",
    linestyle="--",
    linewidth=2,
    label="Average U [%]",
)
ax0_r.set_ylabel("Degree of Consolidation U [%]", color="tab:red")
axes[0].set_title("Mid-plane Pore Pressure & Degree of Consolidation")

# 右図：対数時間係数 Tv vs 平均圧密度 U（近似式との比較）
axes[1].semilogx(
    tv_curve,
    U_exact * 100.0,
    color="black",
    linewidth=2.5,
    label="Exact (Fourier Series)",
)
mask_low = U_approx_low <= 0.65
axes[1].semilogx(
    tv_curve[mask_low],
    U_approx_low[mask_low] * 100.0,
    ":",
    color="tab:green",
    linewidth=2,
    label="Approx (U < 60%)",
)
mask_high = U_approx_high >= 0.55
axes[1].semilogx(
    tv_curve[mask_high],
    U_approx_high[mask_high] * 100.0,
    "-.",
    color="tab:orange",
    linewidth=2,
    label="Approx (U >= 60%)",
)
axes[1].invert_yaxis()
axes[1].set_xlabel("Time Factor Tv [-]")
axes[1].set_ylabel("Degree of Consolidation U [%]")
axes[1].set_title("Consolidation Curve (U vs. log Tv)")
axes[1].grid(True, which="both")
axes[1].legend()

plt.tight_layout()
plt.show()

# %% [markdown]
# # 7. パラメータスタディ（$c_v$ と排水条件の影響）
#
# 圧密に要する時間は、$t = \frac{T_v H_d^2}{c_v}$ により、**圧密係数 $c_v$ に反比例** し、**排水距離 $H_d$ の2乗に比例** します。
#
# すなわち、排水距離を半分にできる（例：バーチカルドレーン工法で排水間隔を縮める、または片面排水を両面排水にする）と、圧密時間は **$1/4$** になります。これをPythonで計算・可視化して確認しましょう。

# %%
t_study_days = np.linspace(0.0, 1500.0, 300)
t_study_sec = t_study_days * SEC_PER_DAY

cases = [
    ("Base: Double (Hd=5m, cv=1e-6)", 5.0, 1.0e-6, "-"),
    ("Single Drainage (Hd=10m, cv=1e-6)", 10.0, 1.0e-6, "--"),
    ("High cv (Hd=5m, cv=2e-6)", 5.0, 2.0e-6, "-."),
    ("Drain Spacing (Hd=2.5m, cv=1e-6)", 2.5, 1.0e-6, ":"),
]

fig, ax = plt.subplots(figsize=(8.5, 5))
summary_rows = []

for label, hd_c, cv_c, ls in cases:
    tv_c = time_factor(t_study_sec, cv_c, hd_c)
    u_deg = terzaghi_consolidation_degree(tv_c, n_terms=200)
    ax.plot(t_study_days, u_deg * 100.0, linestyle=ls, linewidth=2.2, label=label)

    # U = 90% 到達日数（Tv90 ≈ 0.8481）
    t90_days = (0.8481 * hd_c**2 / cv_c) / SEC_PER_DAY
    summary_rows.append(
        {
            "Case": label,
            "Hd [m]": hd_c,
            "cv [m^2/s]": cv_c,
            "t90 [days]": round(t90_days, 1),
        }
    )

ax.axhline(90.0, color="gray", linestyle="--", linewidth=1, alpha=0.7)
ax.set_xlabel("Time [days]")
ax.set_ylabel("Degree of Consolidation U [%]")
ax.set_title("Parameter Study: Effect of Drainage Path Hd and cv")
ax.set_ylim(0, 102)
ax.grid(True)
ax.legend()
plt.tight_layout()
plt.show()

df_summary = pd.DataFrame(summary_rows)
print(df_summary)

# %% [markdown]
# 両面排水（$H_d = 5\ \mathrm{m}$）で $90\%$ 圧密に約 245 日かかるところ、片面排水（$H_d = 10\ \mathrm{m}$）になると 4 倍の約 982 日かかることが数値でもはっきりと確認できます。

# %% [markdown]
# # 8. 基準となる解析結果を生成・保存する
#
# 第11回（有限差分法）・第14回・第16回・第20〜22回で同じ問題を再利用できるよう、基準解析結果（`z`, `t_days`, `Tv`, `u_kPa`, `U_avg`）を `DataFrame` として整理し、CSVファイル（`consolidation_baseline.csv`）へ保存する手順を確認します。
#
# ※ 後の回を Google Colab で単体実行する場合も、同じ理論解関数を用いてその場でデータを生成できるよう設計しています。


# %%
def generate_consolidation_dataset(
    H=10.0,
    cv=1.0e-6,
    u0=100_000.0,
    nz=21,
    nt=25,
    t_max_days=730.0,
):
    """基準モデルの (z, t) グリッド解析結果を DataFrame として生成する。"""
    Hd = H / 2.0
    z_vals = np.linspace(0.0, H, nz)
    t_days = np.linspace(0.0, t_max_days, nt)
    t_secs = t_days * SEC_PER_DAY

    Z_mesh, T_sec_mesh = np.meshgrid(z_vals, t_secs, indexing="ij")
    T_day_mesh = T_sec_mesh / SEC_PER_DAY
    Tv_mesh = time_factor(T_sec_mesh, cv, Hd)
    u_mesh = terzaghi_pore_pressure(Z_mesh, T_sec_mesh, u0, cv, Hd, n_terms=200)
    # 初期時刻 t=0 では境界を除き厳密に u0 とする（数値上のギブス誤差回避）
    u_mesh[:, 0] = u0
    u_mesh[0, :] = 0.0
    u_mesh[-1, :] = 0.0
    U_mesh = terzaghi_consolidation_degree(Tv_mesh, n_terms=200)
    U_mesh[:, 0] = 0.0

    return pd.DataFrame(
        {
            "z_m": Z_mesh.ravel(),
            "t_days": T_day_mesh.ravel(),
            "Tv": Tv_mesh.ravel(),
            "u_kPa": u_mesh.ravel() / 1000.0,
            "U_avg": U_mesh.ravel(),
        }
    )


df_baseline = generate_consolidation_dataset()
print(df_baseline.head(10))
print(f"生成データ件数: {len(df_baseline)} 行")

# CSV へ保存（.gitignore によりリポジトリ自体は汚さない設定）
df_baseline.to_csv("consolidation_baseline.csv", index=False)
print("consolidation_baseline.csv に保存しました。")

# %% [markdown]
# # まとめ
#
# 今回は、土質力学の基本である **Terzaghiの一次元圧密理論** を Python で実装しました。
#
# * 過剰間隙水圧 $u(z, t)$ と平均圧密度 $U(T_v)$ のフーリエ級数解を実装し、教科書値（$U=50\% \to T_v \approx 0.197$, $U=90\% \to T_v \approx 0.848$）と一致することを確認しました
# * 打ち切り項数 $N$ が小さい場合に $t \approx 0$ でギブス現象が生じることを可視化しました
# * 等時曲線と圧密度曲線を描画し、排水距離 $H_d$ の 2 乗が圧密時間に大きく効くことを定量的に確認しました
# * 次回以降で有限差分法や機械学習・PINNと精度比較するための基準データセットを構築しました
#
# 次回（Vol.11）は、この一次元圧密方程式を解析解を使わずに **有限差分法（FDM）** で数値的に解いてみます。
#
# ---
#
# ## 参考
#
# * 石原研而（著）『土質力学』丸善出版
# * 地盤工学会（編）『地盤工学入門』
# * NumPy Documentation: https://numpy.org/doc/
# * Matplotlib Documentation: https://matplotlib.org/stable/
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
