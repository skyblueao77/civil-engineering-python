# ruff: noqa: E501, E402, E741
#
# このファイルは、Terzaghi 一次元圧密を共通ベンチマークとして
# 「解析解・FDM・FEM・ML・NN・PINN」の 6 手法を同一条件で比較し、
# 連載全体を総括する最終回教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_22_comparison/qiita_doboku_22.py
#
# ※ 学習用の簡略モデルです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * 「土木のためのPython入門」Vol.1〜21 を読み進めてきた方
# * 解析解・数値解析（FDM / FEM）・機械学習（ML）・ディープラーニング（NN）・PINN を横並びで比較したい方
# * 「結局、土木の現場ではどの手法を選ぶべきなのか？」を自分なりの基準で判断できるようになりたい方
# :::
# :::note warn
# **この記事を読む前に**
#
# * 本記事は筆者個人の学習記録であり、所属する大学や特定の団体の公式見解ではありません。
# * 本記事の内容には十分注意を払っていますが、正確性や完全性を保証するものではありません。
# * 本記事で扱うベンチマークは教育目的の簡略化された問題設定です。実務上の設計・安全性の判断には使用しないでください。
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_22_comparison/qiita_doboku_22.ipynb)
#
# # はじめに
#
# 長い旅もいよいよ最終回（Vol.22）です！
#
# 私たちはこの連載で、同じ土木の現象に対して 6 つもの異なるアプローチを学んできました。
#
# 1. **解析解（Vol.8, 10）**
# 2. **有限差分法 FDM（Vol.11）**
# 3. **有限要素法 FEM（Vol.9, 12）**
# 4. **機械学習 ML（Vol.13, 14: scikit-learn）**
# 5. **ニューラルネットワーク NN（Vol.15, 16: PyTorch）**
# 6. **Physics-Informed Neural Network PINN（Vol.18〜21）**
#
# 最終回では、**比較条件を完全に統一** してこれら 6 手法を同じ土俵で動かし、精度・速度・内挿・外挿・逆解析適性などを徹底比較します。そして最後に、**「新しい手法ほど優れているのか？」** という本質的な問いに答えを出します。

# %% [markdown]
# # 1. 統一ベンチマーク条件の設定
#
# 全手法を公平に比較するため、次の同一条件（両面排水 Terzaghi 一次元圧密）を設定します。
#
# * 層厚 $H = 10.0\ \mathrm{m}$ ($H_d = 5.0\ \mathrm{m}$), $c_v = 1.0 \times 10^{-6}\ \mathrm{m^2/s}$, $u_0 = 100\ \mathrm{kPa}$
# * 評価グリッド：深さ $z \in [0, 10]\ \mathrm{m}$（41点）
# * **内挿評価区間**：$t \in [12, 292]\ \mathrm{days}$（29点、学習時刻 $5, 10, \dots, 300$ と非重複）
# * **外挿評価区間**：$t \in [320, 600]\ \mathrm{days}$（29点）
# * **データ駆動モデル（ML / NN）の学習データ**：$t \in [5, 300]\ \mathrm{days}$（60点、5日刻み）上の理論解グリッドデータのみを使用（$t > 300\ \mathrm{days}$ は一切見せない）
# * **物理ベース手法（FDM / FEM / PINN）**：$t \in [0, 600]\ \mathrm{days}$ 全域を物理方程式と初期・境界条件のみで解く（内部教師データゼロ）

# %%
import time

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from scipy.linalg import solve_banded
from sklearn.ensemble import RandomForestRegressor

torch.manual_seed(42)

H = 10.0
Hd = H / 2.0
cv = 1.0e-6
u0 = 100_000.0
SEC_PER_DAY = 86_400.0
t_max_days = 600.0
t_max_sec = t_max_days * SEC_PER_DAY

z_eval = np.linspace(0.0, H, 41)
t_interp_days = np.linspace(12.0, 292.0, 29)
t_extrap_days = np.linspace(320.0, 600.0, 29)


def terzaghi_analytical(z, t_sec, n_terms=200):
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
    return u


def metrics(pred_kpa, true_kpa):
    diff = pred_kpa - true_kpa
    mae = float(np.mean(np.abs(diff)))
    rmse = float(np.sqrt(np.mean(diff**2)))
    rel_l2 = float(np.linalg.norm(diff) / np.linalg.norm(true_kpa))
    return mae, rmse, rel_l2


# 1. 解析解 (基準値)
t0 = time.perf_counter()
u_true_in = terzaghi_analytical(z_eval, t_interp_days * SEC_PER_DAY) / 1000.0
u_true_ex = terzaghi_analytical(z_eval, t_extrap_days * SEC_PER_DAY) / 1000.0
time_analytical = time.perf_counter() - t0

print(f"基準（解析解）計算時間: {time_analytical:.4f} s")

# %% [markdown]
# # 2. 数値解析手法（FDM・FEM）を実行する
#
# * **FDM（Crank-Nicolson 法）**: Vol.11 の帯行列ソルバーを使用
# * **FEM（1次元線形要素＋Crank-Nicolson 時間積分）**: Vol.12 の形状関数から得られる整合質量行列 $\mathbf{M}_e = \frac{\Delta z}{6}\begin{bmatrix}2 & 1\\ 1 & 2\end{bmatrix}$ と拡散剛性行列 $\mathbf{K}_e = \frac{c_v}{\Delta z}\begin{bmatrix}1 & -1\\ -1 & 1\end{bmatrix}$ による $\left(\mathbf{M} + \frac{\Delta t}{2}\mathbf{K}\right)\mathbf{u}^{n+1} = \left(\mathbf{M} - \frac{\Delta t}{2}\mathbf{K}\right)\mathbf{u}^n$ を解きます


# %%
# 2. FDM (Crank-Nicolson, dt = 1 day)
def run_fdm_benchmark():
    nz = len(z_eval)
    dz = z_eval[1] - z_eval[0]
    n_steps = int(t_max_days)  # dt = 1 day
    dt = t_max_sec / n_steps
    r = cv * dt / (dz**2)
    alpha = r / 2.0
    m = nz - 2
    ab = np.zeros((3, m), dtype=float)
    ab[0, 1:] = -alpha
    ab[1, :] = 1.0 + 2.0 * alpha
    ab[2, :-1] = -alpha

    u = np.full(nz, u0, dtype=float)
    u[0] = 0.0
    u[-1] = 0.0
    hist = np.zeros((nz, n_steps + 1), dtype=float)
    hist[:, 0] = u
    for n in range(n_steps):
        ui = u[1:-1]
        rhs = (1.0 - 2.0 * alpha) * ui.copy()
        rhs[1:] += alpha * ui[:-1]
        rhs[:-1] += alpha * ui[1:]
        un = np.zeros(nz, dtype=float)
        un[1:-1] = solve_banded((1, 1), ab, rhs)
        u = un
        hist[:, n + 1] = u
    return hist


# 3. 1D FEM (線形要素 + Crank-Nicolson, dt = 1 day)
def run_fem_benchmark():
    nz = len(z_eval)
    dz = z_eval[1] - z_eval[0]
    n_steps = int(t_max_days)
    dt = t_max_sec / n_steps

    # 内部節点 (nz - 2) の三重対角な質量行列 M と剛性行列 K
    m_size = nz - 2
    M = np.zeros((m_size, m_size), dtype=float)
    K = np.zeros((m_size, m_size), dtype=float)
    np.fill_diagonal(M, 2.0 * dz / 3.0)
    np.fill_diagonal(M[1:], dz / 6.0)
    np.fill_diagonal(M[:, 1:], dz / 6.0)

    np.fill_diagonal(K, 2.0 * cv / dz)
    np.fill_diagonal(K[1:], -cv / dz)
    np.fill_diagonal(K[:, 1:], -cv / dz)

    A_mat = M + 0.5 * dt * K
    B_mat = M - 0.5 * dt * K
    A_inv_B = np.linalg.solve(A_mat, B_mat)

    u = np.full(nz, u0, dtype=float)
    u[0] = 0.0
    u[-1] = 0.0
    hist = np.zeros((nz, n_steps + 1), dtype=float)
    hist[:, 0] = u
    u_int = u[1:-1].copy()
    for n in range(n_steps):
        u_int = A_inv_B @ u_int
        hist[1:-1, n + 1] = u_int
    return hist


t0 = time.perf_counter()
fdm_hist = run_fdm_benchmark() / 1000.0
time_fdm = time.perf_counter() - t0
t_all_days = np.arange(0, int(t_max_days) + 1, dtype=float)
u_fdm_in = np.column_stack(
    [np.interp(t_interp_days, t_all_days, fdm_hist[i]) for i in range(len(z_eval))]
).T
u_fdm_ex = np.column_stack(
    [np.interp(t_extrap_days, t_all_days, fdm_hist[i]) for i in range(len(z_eval))]
).T

t0 = time.perf_counter()
fem_hist = run_fem_benchmark() / 1000.0
time_fem = time.perf_counter() - t0
u_fem_in = np.column_stack(
    [np.interp(t_interp_days, t_all_days, fem_hist[i]) for i in range(len(z_eval))]
).T
u_fem_ex = np.column_stack(
    [np.interp(t_extrap_days, t_all_days, fem_hist[i]) for i in range(len(z_eval))]
).T

print(f"FDM 計算時間: {time_fdm:.4f} s, FEM 計算時間: {time_fem:.4f} s")

# %% [markdown]
# # 3. データ駆動手法（ML・NN）と PINN を実行する

# %%
# ML / NN 用の学習データ（t in [5, 300] days、5日刻みのみ）
t_train_days = np.linspace(5.0, 300.0, 60)
Zm_tr, Tm_tr = np.meshgrid(z_eval, t_train_days, indexing="ij")
Um_tr = terzaghi_analytical(z_eval, t_train_days * SEC_PER_DAY) / 1000.0
X_ml_tr = np.column_stack([Zm_tr.ravel(), Tm_tr.ravel()])
y_ml_tr = Um_tr.ravel()

Zm_in, Tm_in = np.meshgrid(z_eval, t_interp_days, indexing="ij")
Zm_ex, Tm_ex = np.meshgrid(z_eval, t_extrap_days, indexing="ij")
X_in = np.column_stack([Zm_in.ravel(), Tm_in.ravel()])
X_ex = np.column_stack([Zm_ex.ravel(), Tm_ex.ravel()])

# 4. ML (RandomForest)
t0 = time.perf_counter()
rf_model = RandomForestRegressor(n_estimators=150, max_depth=12, random_state=42)
rf_model.fit(X_ml_tr, y_ml_tr)
time_ml_train = time.perf_counter() - t0

t0 = time.perf_counter()
u_ml_in = rf_model.predict(X_in).reshape(Zm_in.shape)
u_ml_ex = rf_model.predict(X_ex).reshape(Zm_ex.shape)
time_ml_inf = time.perf_counter() - t0

# 5. NN (PyTorch MLP, データ駆動のみ)
torch.manual_seed(42)
x_mean, x_std = X_ml_tr.mean(axis=0), X_ml_tr.std(axis=0)
y_mean, y_std = y_ml_tr.mean(), y_ml_tr.std()

X_nn_t = torch.tensor((X_ml_tr - x_mean) / x_std, dtype=torch.float32)
y_nn_t = torch.tensor((y_ml_tr - y_mean) / y_std, dtype=torch.float32).reshape(-1, 1)

nn_model = nn.Sequential(
    nn.Linear(2, 48),
    nn.Tanh(),
    nn.Linear(48, 48),
    nn.Tanh(),
    nn.Linear(48, 48),
    nn.Tanh(),
    nn.Linear(48, 1),
)
opt_nn = torch.optim.Adam(nn_model.parameters(), lr=5e-3)
t0 = time.perf_counter()
for _ in range(600):
    opt_nn.zero_grad()
    loss = torch.mean((nn_model(X_nn_t) - y_nn_t) ** 2)
    loss.backward()
    opt_nn.step()
time_nn_train = time.perf_counter() - t0

t0 = time.perf_counter()
with torch.no_grad():
    u_nn_in = (
        nn_model(torch.tensor((X_in - x_mean) / x_std, dtype=torch.float32))
        .numpy()
        .ravel()
        * y_std
        + y_mean
    ).reshape(Zm_in.shape)
    u_nn_ex = (
        nn_model(torch.tensor((X_ex - x_mean) / x_std, dtype=torch.float32))
        .numpy()
        .ravel()
        * y_std
        + y_mean
    ).reshape(Zm_ex.shape)
time_nn_inf = time.perf_counter() - t0

# 6. PINN (教師データなし・t in [0, 600] days の PDE + IC + BC のみ)
torch.manual_seed(42)
rng_p = np.random.default_rng(42)
Tv_max = cv * t_max_sec / (Hd**2)

pinn_model = nn.Sequential(
    nn.Linear(2, 48),
    nn.Tanh(),
    nn.Linear(48, 48),
    nn.Tanh(),
    nn.Linear(48, 48),
    nn.Tanh(),
    nn.Linear(48, 1),
)

z_col = torch.tensor(
    rng_p.uniform(0.0, 1.0, (1500, 1)), dtype=torch.float32, requires_grad=True
)
t_col = torch.tensor(
    rng_p.uniform(0.0, 1.0, (1500, 1)), dtype=torch.float32, requires_grad=True
)
z_ic = torch.linspace(0.02, 0.98, 100).reshape(-1, 1)
t_ic = torch.zeros_like(z_ic)
t_bc = torch.linspace(0.0, 1.0, 100).reshape(-1, 1)
z_bc0, z_bc1 = torch.zeros_like(t_bc), torch.ones_like(t_bc)


def grad_v(y, x):
    return torch.autograd.grad(
        y, x, grad_outputs=torch.ones_like(y), create_graph=True, retain_graph=True
    )[0]


def pinn_loss():
    u_c = pinn_model(torch.cat([z_col, t_col], dim=1))
    u_tau = grad_v(u_c, t_col)
    u_zz = grad_v(grad_v(u_c, z_col), z_col)
    l_phys = torch.mean((u_tau - (Tv_max / 4.0) * u_zz) ** 2)
    l_ic = torch.mean((pinn_model(torch.cat([z_ic, t_ic], dim=1)) - 1.0) ** 2)
    l_bc = torch.mean(pinn_model(torch.cat([z_bc0, t_bc], dim=1)) ** 2) + torch.mean(
        pinn_model(torch.cat([z_bc1, t_bc], dim=1)) ** 2
    )
    return l_phys + 5.0 * l_ic + 5.0 * l_bc


t0 = time.perf_counter()
opt_pa = torch.optim.Adam(pinn_model.parameters(), lr=5e-3)
for _ in range(700):
    opt_pa.zero_grad()
    lp = pinn_loss()
    lp.backward()
    opt_pa.step()
opt_pl = torch.optim.LBFGS(
    pinn_model.parameters(), lr=1.0, max_iter=200, line_search_fn="strong_wolfe"
)


def closure_p():
    opt_pl.zero_grad()
    lp = pinn_loss()
    lp.backward()
    return lp


opt_pl.step(closure_p)
time_pinn_train = time.perf_counter() - t0

t0 = time.perf_counter()
with torch.no_grad():
    u_pinn_in = (
        pinn_model(
            torch.tensor(
                np.column_stack([Zm_in.ravel() / H, Tm_in.ravel() / t_max_days]),
                dtype=torch.float32,
            )
        )
        .numpy()
        .ravel()
        * (u0 / 1000.0)
    ).reshape(Zm_in.shape)
    u_pinn_ex = (
        pinn_model(
            torch.tensor(
                np.column_stack([Zm_ex.ravel() / H, Tm_ex.ravel() / t_max_days]),
                dtype=torch.float32,
            )
        )
        .numpy()
        .ravel()
        * (u0 / 1000.0)
    ).reshape(Zm_ex.shape)
time_pinn_inf = time.perf_counter() - t0

print(f"ML  学習={time_ml_train:.3f}s / 推論={time_ml_inf:.4f}s")
print(f"NN  学習={time_nn_train:.3f}s / 推論={time_nn_inf:.4f}s")
print(f"PINN 学習={time_pinn_train:.3f}s / 推論={time_pinn_inf:.4f}s")

# %% [markdown]
# # 4. 統一比較表とグラフで全手法を評価する

# %%
summary = []
entries = [
    ("Analytical", u_true_in, u_true_ex, 0.0, time_analytical),
    ("FDM (CN)", u_fdm_in, u_fdm_ex, 0.0, time_fdm),
    ("FEM (1D)", u_fem_in, u_fem_ex, 0.0, time_fem),
    ("ML (RandomForest)", u_ml_in, u_ml_ex, time_ml_train, time_ml_inf),
    ("NN (Data-only)", u_nn_in, u_nn_ex, time_nn_train, time_nn_inf),
    ("PINN", u_pinn_in, u_pinn_ex, time_pinn_train, time_pinn_inf),
]

for name, pred_in, pred_ex, t_tr, t_inf in entries:
    mae_i, rmse_i, rel_i = metrics(pred_in, u_true_in)
    mae_e, rmse_e, rel_e = metrics(pred_ex, u_true_ex)
    summary.append(
        {
            "Method": name,
            "Interp MAE [kPa]": mae_i,
            "Interp RMSE [kPa]": rmse_i,
            "Interp RelL2": rel_i,
            "Extrap MAE [kPa]": mae_e,
            "Extrap RMSE [kPa]": rmse_e,
            "Extrap RelL2": rel_e,
            "Train [s]": t_tr,
            "Solve/Inf [s]": t_inf,
        }
    )

df_cmp = pd.DataFrame(summary)
print(df_cmp.round(4).to_string(index=False))

# 内挿 (t≈152日) と外挿 (t=500日) の等時曲線比較 + RMSE 棒グラフ
fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.8))

idx_in = int(np.argmin(np.abs(t_interp_days - 150.0)))
idx_ex = int(np.argmin(np.abs(t_extrap_days - 500.0)))

for name, pred_in, pred_ex, _, _ in entries:
    ls = "-" if name == "Analytical" else "--"
    lw = 2.6 if name == "Analytical" else 1.8
    axes[0].plot(pred_in[:, idx_in], z_eval, linestyle=ls, linewidth=lw, label=name)
    axes[1].plot(pred_ex[:, idx_ex], z_eval, linestyle=ls, linewidth=lw, label=name)

axes[0].invert_yaxis()
axes[0].set_title(f"Interpolation (t = {t_interp_days[idx_in]:.0f} days)")
axes[0].set_xlabel("u [kPa]")
axes[0].set_ylabel("Depth z [m]")
axes[0].grid(True)
axes[0].legend(fontsize=8)

axes[1].invert_yaxis()
axes[1].set_title(f"Extrapolation (t = {t_extrap_days[idx_ex]:.0f} days)")
axes[1].set_xlabel("u [kPa]")
axes[1].set_ylabel("Depth z [m]")
axes[1].grid(True)

# 棒グラフ（Analytical を除く 5 手法の RMSE 比較）
plot_df = df_cmp[df_cmp["Method"] != "Analytical"]
x_pos = np.arange(len(plot_df))
width = 0.36
axes[2].bar(
    x_pos - width / 2,
    plot_df["Interp RMSE [kPa]"],
    width,
    label="Interpolation (12-292 d)",
)
axes[2].bar(
    x_pos + width / 2,
    plot_df["Extrap RMSE [kPa]"],
    width,
    label="Extrapolation (320-600 d)",
)
axes[2].set_xticks(x_pos)
axes[2].set_xticklabels(plot_df["Method"], rotation=25, ha="right", fontsize=8.5)
axes[2].set_ylabel("RMSE [kPa]")
axes[2].set_title("Interpolation vs. Extrapolation RMSE")
axes[2].grid(True, axis="y")
axes[2].legend(fontsize=8)

plt.tight_layout()
plt.show()

# %% [markdown]
# # 5. 特徴・適性の総整理
#
# | 手法 | 教師データ | 内挿精度 | 外挿精度 | パラメータ変更 | 逆解析適性 | 主な強み・弱み |
# | --- | --- | --- | --- | --- | --- | --- |
# | **解析解** | 不要 | 厳密 | 厳密 | 即座に対応 | 単純モデルのみ可 | 理想化条件にしか存在しないが最強の検証基準 |
# | **FDM** | 不要 | 非常に高い | 非常に高い | 再実行（一瞬） | 反復計算が必要 | 規則格子なら実装容易・高速・高精度 |
# | **FEM** | 不要 | 非常に高い | 非常に高い | 再実行（高速） | 反復計算が必要 | 複雑形状や多層地盤に対応できる実務の主役 |
# | **ML (RF等)** | 大量必要 | 高い | **低い（定数化）** | 再学習／入力化が必要 | 不向き | 表形式データの高速サロゲートに最適 |
# | **NN** | 大量必要 | 非常に高い | **低い（物理破綻）** | 再学習／入力化が必要 | 単体では不向き | 滑らかな高次元近似に強いが外挿が危険 |
# | **PINN** | **不要〜少数** | 高い | **高い（物理準拠）** | 再学習（または入力化） | **極めて高い** | 順解析はFDM/FEMより遅いが逆解析・データ融合で無双 |

# %% [markdown]
# # 6. 「新しい手法ほど優れているのか？」を考察する
#
# この問いに対する答えは、明確に **「NO（目的によって最適解は違う）」** です。
#
# * **標準的な順解析（設計計算・既知パラメータの解析）** では、**解析解や FDM / FEM が、精度・速度・信頼性のすべてで圧勝** します。「新しいから」という理由だけで単純梁や 1 次元圧密の順解析にディープラーニングや PINN を使うのは、計算コストも精度も割に合いません。
# * **数万ケースのリアルタイム最適化や即時応答** が必要なら、FEM で作ったデータを学習させた **ML / NN サロゲートモデル**（ただし内挿範囲内での厳格な運用）が真価を発揮します。
# * **「支配方程式は分かっているが、地盤定数などのパラメータが不明で、現場センサーのまばらなノイズ付きデータしかない」** という **逆解析・情報化施工** の場面では、まさに **PINN が従来手法の壁を突破する強力な選択肢** になります。
#
# # 連載全体のまとめ（Vol.1〜22）
#
# 本連載「土木のための Python 入門」は、以下のステップを一気通貫で駆け抜けました。
#
# 1. **道具を揃える（Vol.1〜7）**: 環境構築 (`uv` / Colab) → Python基礎 → `pandas` → `Matplotlib` → `NumPy` → `SciPy` → `GeoPandas`
# 2. **物理をコードで解く（Vol.8〜12）**: 単純梁 → 2次元トラス → Terzaghi 圧密理論解 → 有限差分法 (FDM) → 有限要素法 (FEM)
# 3. **データから学ぶ（Vol.13〜16）**: `scikit-learn` による機械学習 → 梁・圧密のサロゲートモデル → `PyTorch` 入門 → NN 近似と外挿の壁
# 4. **物理と AI を融合する（Vol.17〜22）**: 自動微分 (`Autograd`) → PINN 入門 → 梁の PINN → 圧密の PINN → PINN 逆解析 → 全手法の比較・総括
#
# AI や自動化技術がどれだけ進化しても、土木エンジニアに求められる本質は変わりません。
#
# > **「計算結果が物理法則・力のつり合い・境界条件に照らして妥当かを、自分の頭と検証コードで確かめられること」**
#
# 本連載で身につけた Python・数値解析・機械学習・物理モデリングの知識を、ぜひ皆さんの研究や土木実務の武器として活かしてください！
#
# ---
#
# ## 参考
#
# * [【連載一覧】土木のためのPython入門](https://qiita.com/skyblueao77/items/ea31e9890f6368b25e19)
# * Raissi, M., Perdikaris, P., & Karniadakis, G. E. (2019). Physics-informed neural networks. *Journal of Computational Physics*, 378, 686-707.
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
