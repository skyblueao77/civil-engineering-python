# ruff: noqa: E501, E402, E741
#
# このファイルは、Terzaghiの一次元圧密方程式を有限差分法（FDM）で解き、
# Vol.10 の理論解と比較・誤差評価する教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_11_fdm_consolidation/qiita_doboku_11.py
#
# ※ 学習用の簡略モデルです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * Vol.10（Terzaghi一次元圧密の理論解）を読んだ方
# * 偏微分方程式（PDE）をプログラムで数値的に解く「有限差分法（FDM）」を基礎から学びたい方
# * 数値計算における「安定条件」や「陽解法と陰解法の使い分け」を理解したい方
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_11_fdm_consolidation/qiita_doboku_11.ipynb)
#
# # はじめに
#
# 前回（Vol.10）は、Terzaghiの一次元圧密方程式をフーリエ級数の **理論解** として求めました。
#
# しかし、実務の地盤問題では、
#
# * 粘土層が多層に分かれている（$c_v$ が深さによって変わる）
# * 初期過剰間隙水圧の分布が複雑である
# * 荷重が時間とともに段階的に増える
#
# といったケースが多く、きれいな理論解が得られない場合がほとんどです。
#
# そこで活躍するのが **有限差分法（FDM: Finite Difference Method）** などの数値解析手法です。今回は Vol.10 と同じ両面排水モデルを FDM で解き、理論解とどこまで一致するかを検証します。

# %% [markdown]
# # 1. 有限差分法（FDM）の考え方とPDEの差分化
#
# 支配方程式（Terzaghiの一次元圧密方程式）を再確認します。
#
# $$\frac{\partial u}{\partial t} = c_v \frac{\partial^2 u}{\partial z^2}$$
#
# 空間 $z \in [0, H]$ を幅 $\Delta z$ で等間隔に $N_z$ 点（$i = 0, 1, \dots, N_z-1$）に区切り、時間 $t$ を刻み幅 $\Delta t$ でステップ $n = 0, 1, \dots, N_t$ に区切ります。格子点 $(z_i, t_n)$ における水圧を $u_i^n$ と書きます。
#
# ## 空間・時間の離散化（陽解法：FTCS）
#
# * **時間微分（前進差分）**:
#   $$\frac{\partial u}{\partial t}(z_i, t_n) \approx \frac{u_i^{n+1} - u_i^n}{\Delta t}$$
# * **空間2階微分（中心差分）**:
#   $$\frac{\partial^2 u}{\partial z^2}(z_i, t_n) \approx \frac{u_{i+1}^n - 2u_i^n + u_{i-1}^n}{\Delta z^2}$$
#
# これらを PDE に代入して $u_i^{n+1}$ について解くと、次の更新式が得られます。
#
# $$u_i^{n+1} = u_i^n + r \left( u_{i+1}^n - 2u_i^n + u_{i-1}^n \right), \qquad r = \frac{c_v \Delta t}{\Delta z^2}$$
#
# この無次元数 $r$ が、FDM の精度と安定性を支配する非常に重要なパラメータです。

# %% [markdown]
# # 2. 安定条件（CFL条件・拡散数の上限）
#
# 陽解法（FTCS法）は各ステップを足し算・掛け算だけで計算できて実装が簡単ですが、時間刻み $\Delta t$ を大きくしすぎると数値振動を起こして発散してしまいます。
#
# フォン・ノイマンの安定性解析から、1次元拡散方程式の陽解法が安定に解ける必要十分条件は次の通りです。
#
# $$r = \frac{c_v \Delta t}{\Delta z^2} \le \frac{1}{2} = 0.5$$
#
# 直感的には、更新式を $u_i^{n+1} = r u_{i-1}^n + (1 - 2r) u_i^n + r u_{i+1}^n$ と書き換えたとき、$r > 0.5$ になると中央の係数 $(1 - 2r)$ が負になり、「隣の点より水圧が高いのに次の時刻で急激にマイナスへ反転する」という非物理的な振動が起きるためです。

# %% [markdown]
# # 3. NumPyで陽解法（FTCS）を実装する

# %%
import matplotlib.pyplot as plt
import numpy as np
from scipy.linalg import solve_banded


def terzaghi_analytical_grid(z, t_sec, u0, cv, Hd, n_terms=200):
    """比較基準となる Vol.10 の理論解を (len(z), len(t_sec)) グリッドで計算する。"""
    Z, T = np.meshgrid(z, t_sec, indexing="ij")
    Tv = cv * T / (Hd**2)
    u = np.zeros_like(Z, dtype=float)
    for k in range(n_terms):
        lam = (2 * k + 1) * np.pi / 2.0
        u += (
            (4.0 * u0 / ((2 * k + 1) * np.pi))
            * np.sin(lam * Z / Hd)
            * np.exp(-(lam**2) * Tv)
        )
    u[:, np.asarray(t_sec) == 0] = u0
    u[0, :] = 0.0
    u[-1, :] = 0.0
    return u


def solve_consolidation_fdm_explicit(H, cv, u0, t_end_sec, nz=41, r_target=0.4):
    """陽解法（FTCS法）で両面排水1次元圧密方程式を解く。

    Parameters
    ----------
    H : float
        粘土層厚 [m]（両面排水のため u(0,t)=u(H,t)=0）
    cv : float
        圧密係数 [m^2/s]
    u0 : float
        初期過剰間隙水圧 [Pa]
    t_end_sec : float
        解析終了時刻 [s]
    nz : int
        空間格子点数
    r_target : float
        拡散数 r = cv * dt / dz^2（<= 0.5 で安定）

    Returns
    -------
    z : numpy.ndarray, shape (nz,)
    t_sec : numpy.ndarray, shape (nt,)
    u_hist : numpy.ndarray, shape (nz, nt)
    r_actual : float
    """
    z = np.linspace(0.0, H, nz)
    dz = z[1] - z[0]

    # r_target から時間刻み dt を決定し、t_end_sec を整数ステップで割り切る
    dt_raw = r_target * (dz**2) / cv
    n_steps = max(1, int(np.ceil(t_end_sec / dt_raw)))
    dt = t_end_sec / n_steps
    r_actual = cv * dt / (dz**2)

    t_sec = np.linspace(0.0, t_end_sec, n_steps + 1)
    u_hist = np.zeros((nz, n_steps + 1), dtype=float)

    # 初期条件（境界点を除く内部で u0）
    u = np.full(nz, u0, dtype=float)
    u[0] = 0.0
    u[-1] = 0.0
    u_hist[:, 0] = u

    # 時間ステップを前進させる（NumPy スライスで高速化）
    for n in range(n_steps):
        u_next = u.copy()
        u_next[1:-1] = u[1:-1] + r_actual * (u[2:] - 2.0 * u[1:-1] + u[:-2])
        # 境界条件（両面排水）
        u_next[0] = 0.0
        u_next[-1] = 0.0
        u = u_next
        u_hist[:, n + 1] = u

    return z, t_sec, u_hist, r_actual


# Vol.10 と同一条件で実行
H = 10.0
Hd = H / 2.0
cv = 1.0e-6
u0 = 100_000.0
SEC_PER_DAY = 86_400.0
t_end_sec = 365.0 * SEC_PER_DAY

z_fdm, t_fdm, u_fdm_exp, r_exp = solve_consolidation_fdm_explicit(
    H=H, cv=cv, u0=u0, t_end_sec=t_end_sec, nz=41, r_target=0.4
)
print(
    f"格子間隔 dz = {z_fdm[1] - z_fdm[0]:.3f} m, "
    f"ステップ数 = {len(t_fdm) - 1}, 実際の r = {r_exp:.4f}"
)
print(
    f"365日後の層中央水圧（陽解法）: {u_fdm_exp[len(z_fdm) // 2, -1] / 1000.0:.3f} kPa"
)

# %% [markdown]
# # 4. 安定条件を破ったときの数値発散を確認する
#
# 理論通り $r \le 0.5$ を少しだけ超えた $r = 0.55$ に設定すると、計算結果がどう壊れるかを実際に見てみましょう。

# %%
_, t_unstable, u_unstable, r_bad = solve_consolidation_fdm_explicit(
    H=H, cv=cv, u0=u0, t_end_sec=30.0 * SEC_PER_DAY, nz=41, r_target=0.55
)
_, t_stable, u_stable, r_ok = solve_consolidation_fdm_explicit(
    H=H, cv=cv, u0=u0, t_end_sec=30.0 * SEC_PER_DAY, nz=41, r_target=0.45
)

fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))

axes[0].plot(u_stable[:, -1] / 1000.0, z_fdm, color="tab:blue", linewidth=2)
axes[0].invert_yaxis()
axes[0].set_title(f"Stable FTCS (r = {r_ok:.2f} <= 0.5, t = 30 d)")
axes[0].set_xlabel("u [kPa]")
axes[0].set_ylabel("Depth z [m]")
axes[0].grid(True)

axes[1].plot(u_unstable[:, -1] / 1000.0, z_fdm, color="tab:red", linewidth=2)
axes[1].invert_yaxis()
axes[1].set_title(f"Unstable FTCS (r = {r_bad:.2f} > 0.5, t = 30 d)")
axes[1].set_xlabel("u [kPa]")
axes[1].set_ylabel("Depth z [m]")
axes[1].grid(True)

plt.tight_layout()
plt.show()

# %% [markdown]
# 左図（$r = 0.45$）は滑らかな物理分布ですが、右図（$r = 0.55$）では激しいギザギザの振動と数桁規模の発散が起きています。**「エラーなく実行が終わった＝正しい計算」ではない** 好例です。

# %% [markdown]
# # 5. 実務で使われる Crank-Nicolson 法（陰解法・無条件安定）
#
# 陽解法には「空間分割を2倍細かくする（$\Delta z \to \Delta z / 2$）と、安定条件のため時間刻みを $1/4$ にしなければならず計算回数が4倍に増える」という弱点があります。
#
# そこで現代の科学技術計算や地盤FEM/FDMソフトでは、時刻 $n$ と $n+1$ の平均で空間差分をとる **Crank-Nicolson（クランク・ニコルソン）法** が広く使われます。
#
# $$\frac{u_i^{n+1} - u_i^n}{\Delta t} = \frac{c_v}{2} \left( \frac{u_{i+1}^{n+1} - 2u_i^{n+1} + u_{i-1}^{n+1}}{\Delta z^2} + \frac{u_{i+1}^n - 2u_i^n + u_{i-1}^n}{\Delta z^2} \right)$$
#
# 未知数 $u^{n+1}$ が三重対角行列（対角とその上下1本のみ非ゼロ）の連立一次方程式になりますが、SciPy の `scipy.linalg.solve_banded()` を使うと計算量 $O(N_z)$ で高速に解け、しかも **$r$ の値によらず無条件安定・時間2次精度** になります！


# %%
def solve_consolidation_fdm_crank_nicolson(H, cv, u0, t_end_sec, nz=41, n_steps=100):
    """Crank-Nicolson法（陰解法・無条件安定）で両面排水1次元圧密を解く。"""
    z = np.linspace(0.0, H, nz)
    dz = z[1] - z[0]
    dt = t_end_sec / n_steps
    r = cv * dt / (dz**2)

    t_sec = np.linspace(0.0, t_end_sec, n_steps + 1)
    u_hist = np.zeros((nz, n_steps + 1), dtype=float)

    u = np.full(nz, u0, dtype=float)
    u[0] = 0.0
    u[-1] = 0.0
    u_hist[:, 0] = u

    # 内部点 (1 .. nz-2) に対する三重対角行列 A (サイズ m x m, m = nz - 2)
    m = nz - 2
    alpha = r / 2.0
    # solve_banded((1, 1), ab, b) 用の帯行列形式 (3行: 上対角, 主対角, 下対角)
    ab = np.zeros((3, m), dtype=float)
    ab[0, 1:] = -alpha
    ab[1, :] = 1.0 + 2.0 * alpha
    ab[2, :-1] = -alpha

    for n in range(n_steps):
        u_int = u[1:-1]
        # 右辺ベクトル b = alpha * u_{i-1}^n + (1 - 2*alpha) * u_i^n + alpha * u_{i+1}^n
        # 境界 u_0 = u_{nz-1} = 0 なので境界からの寄与は 0
        rhs = (1.0 - 2.0 * alpha) * u_int.copy()
        rhs[1:] += alpha * u_int[:-1]
        rhs[:-1] += alpha * u_int[1:]

        u_next_int = solve_banded((1, 1), ab, rhs)
        u_next = np.zeros(nz, dtype=float)
        u_next[1:-1] = u_next_int
        u = u_next
        u_hist[:, n + 1] = u

    return z, t_sec, u_hist, r


# 陽解法なら発散する大きな時間刻み (r ≈ 1.4 > 0.5) でも安定して解けるか確認
z_cn, t_cn, u_cn, r_cn = solve_consolidation_fdm_crank_nicolson(
    H=H, cv=cv, u0=u0, t_end_sec=t_end_sec, nz=41, n_steps=365
)
u_mid_cn = u_cn[len(z_cn) // 2, -1] / 1000.0
print(
    f"Crank-Nicolson法 (n_steps=365, r={r_cn:.2f}): "
    f"365日後中央水圧 = {u_mid_cn:.3f} kPa"
)

# %% [markdown]
# # 6. Vol.10 の理論解と比較し、誤差を評価する
#
# 陽解法（FTCS）と Crank-Nicolson 法の結果を、Vol.10 のフーリエ級数理論解と重ねてプロットし、**MAE（平均絶対誤差）** と **RMSE（二乗平均平方根誤差）** を計算します。

# %%
u_exact_exp = terzaghi_analytical_grid(z_fdm, t_fdm, u0, cv, Hd)
u_exact_cn = terzaghi_analytical_grid(z_cn, t_cn, u0, cv, Hd)


def error_metrics(y_pred, y_true):
    diff = y_pred - y_true
    mae = np.mean(np.abs(diff))
    rmse = np.sqrt(np.mean(diff**2))
    max_err = np.max(np.abs(diff))
    return mae, rmse, max_err


mae_exp, rmse_exp, max_exp = error_metrics(u_fdm_exp / 1000.0, u_exact_exp / 1000.0)
mae_cn, rmse_cn, max_cn = error_metrics(u_cn / 1000.0, u_exact_cn / 1000.0)

print(
    f"[陽解法 FTCS]         MAE = {mae_exp:.4f} kPa, "
    f"RMSE = {rmse_exp:.4f} kPa, Max = {max_exp:.4f} kPa"
)
print(
    f"[陰解法 Crank-Nicolson] MAE = {mae_cn:.4f} kPa, "
    f"RMSE = {rmse_cn:.4f} kPa, Max = {max_cn:.4f} kPa"
)

# 特定時刻（10日, 60日, 180日, 365日）の等時曲線を比較
target_days = [10, 60, 180, 365]
fig, axes = plt.subplots(1, 2, figsize=(12, 5))

for day in target_days:
    idx_e = int(np.argmin(np.abs(t_fdm / SEC_PER_DAY - day)))
    idx_c = int(np.argmin(np.abs(t_cn / SEC_PER_DAY - day)))
    axes[0].plot(
        u_exact_cn[:, idx_c] / 1000.0,
        z_cn,
        "k-",
        linewidth=2.5,
        alpha=0.35,
        label="Analytical" if day == 10 else None,
    )
    axes[0].plot(
        u_fdm_exp[:, idx_e] / 1000.0, z_fdm, "--", linewidth=1.8, label=f"FTCS t={day}d"
    )
    axes[0].plot(
        u_cn[:, idx_c] / 1000.0,
        z_cn,
        ":",
        linewidth=2.0,
        label=f"CN t={day}d" if day in (10, 365) else None,
    )

axes[0].invert_yaxis()
axes[0].set_xlabel("Excess Pore Water Pressure u [kPa]")
axes[0].set_ylabel("Depth z [m]")
axes[0].set_title("FDM vs. Analytical Solution (Isochrones)")
axes[0].grid(True)
axes[0].legend(fontsize=8)

# 右図：空間格子分割数 nz による誤差の収束性（格子収束テスト）
nz_list = [11, 21, 41, 81]
rmse_list = []
for nz_test in nz_list:
    stride_t = ((nz_test - 1) // 10) ** 2
    n_steps_t = 365 * stride_t
    z_t, t_t, u_t, _ = solve_consolidation_fdm_crank_nicolson(
        H=H, cv=cv, u0=u0, t_end_sec=t_end_sec, nz=nz_test, n_steps=n_steps_t
    )
    u_ref = terzaghi_analytical_grid(z_t, t_t, u0, cv, Hd)
    # 初期不連続のある t=0 を除き、共通の時刻（1日刻み）で誤差を評価
    _, rmse_t, _ = error_metrics(
        u_t[:, stride_t::stride_t] / 1000.0,
        u_ref[:, stride_t::stride_t] / 1000.0,
    )
    rmse_list.append(rmse_t)

dz_list = [H / (n - 1) for n in nz_list]
axes[1].loglog(dz_list, rmse_list, "o-", linewidth=2, markersize=7)
axes[1].set_xlabel("Grid Spacing dz [m]")
axes[1].set_ylabel("RMSE [kPa] (t > 0)")
axes[1].set_title("Spatial Convergence of Crank-Nicolson FDM")
axes[1].grid(True, which="both")

plt.tight_layout()
plt.show()

# %% [markdown]
# # まとめ
#
# 今回は、Terzaghiの一次元圧密方程式を **有限差分法（FDM）** で数値解析しました。
#
# * 空間2階中心差分・時間前進差分による **陽解法（FTCS法）** を実装し、安定条件 $r = c_v \Delta t / \Delta z^2 \le 0.5$ を超えると数値振動・発散が起きることを確認しました
# * 無条件安定かつ高精度な **Crank-Nicolson 法（陰解法）** を `scipy.linalg.solve_banded` で実装しました
# * Vol.10 の理論解と比較し、格子間隔 $\Delta z$ を小さくするにつれて誤差が着実に減少する（格子収束する）ことを検証しました
#
# 次回（Vol.12）は、もう一つの代表的な数値解析手法である **有限要素法（FEM）** を 1 次元連続体問題で一から実装し、Vol.9 のトラス解析とのつながりを整理します。
#
# ---
#
# ## 参考
#
# * 石原研而（著）『土質力学』丸善出版
# * SciPy Documentation (`scipy.linalg.solve_banded`): https://docs.scipy.org/doc/scipy/reference/generated/scipy.linalg.solve_banded.html
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
