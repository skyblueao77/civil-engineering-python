# ruff: noqa: E501, E402, E741
#
# このファイルは、Vol.10・Vol.11 と同一の Terzaghi 一次元圧密方程式（PDE）を
# PINN で解き、理論解および FDM と精度・計算時間を比較する教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_20_pinn_consolidation/qiita_doboku_20.py
#
# ※ 学習用の簡略モデルです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * Vol.10（圧密理論解）・Vol.11（FDM）・Vol.19（梁のPINN）を読んだ方
# * 時間 $t$ と空間 $z$ の2変数に依存する **偏微分方程式（PDE）** を PINN で解く手順を学びたい方
# * 同じ問題に対して「理論解 vs FDM vs PINN」の計算時間と精度の違いを定量的に把握したい方
# :::
# :::note warn
# **この記事を読む前に**
#
# * 本記事は筆者個人の学習記録であり、所属する大学や特定の団体の公式見解ではありません。
# * 本記事の内容には十分注意を払っていますが、正確性や完全性を保証するものではありません。
# * 本記事で扱う計算は学習を目的とした簡略化されたモデルです。実務上の地盤解析・安全性の判断には使用しないでください。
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_20_pinn_consolidation/qiita_doboku_20.ipynb)
#
# # はじめに
#
# 前回（Vol.19）は空間 1 変数 $x$ だけの常微分方程式（梁のたわみ）を PINN で解きました。
#
# 今回はさらに一歩進み、Vol.10・Vol.11 とまったく同じ **Terzaghi の一次元圧密 PDE（空間 $z$ と時間 $t$ の2変数）** を PINN で解いてみます。

# %% [markdown]
# # 1. 問題設定と無次元化
#
# Vol.10・11 と同一の条件を設定します。
#
# * 粘土層厚 $H = 10.0\ \mathrm{m}$（両面排水のため $H_d = 5.0\ \mathrm{m}$）
# * 圧密係数 $c_v = 1.0 \times 10^{-6}\ \mathrm{m^2/s}$
# * 初期過剰間隙水圧 $u_0 = 100\ \mathrm{kPa}$
# * 解析時間範囲 $t \in [0, 365]\ \mathrm{days}$（$T_{v,\max} = c_v t_{\max} / H_d^2 \approx 1.2614$）
#
# ニューラルネットワークへの入力を $[0, 1]^2$ に揃えるため、次の無次元変数を導入します。
#
# $$\tilde{z} = \frac{z}{H} \in [0, 1], \qquad \tau = \frac{t}{t_{\max}} \in [0, 1], \qquad \tilde{u}(\tilde{z}, \tau) = \frac{u(z, t)}{u_0} \in [0, 1]$$
#
# $H = 2H_d$ なので、連鎖律より Terzaghi PDE は次の無次元形になります。
#
# $$\frac{\partial \tilde{u}}{\partial \tau} - \frac{T_{v,\max}}{4}\frac{\partial^2 \tilde{u}}{\partial \tilde{z}^2} = 0$$
#
# * **初期条件（IC）**: $\tilde{u}(\tilde{z}, 0) = 1 \quad (0 < \tilde{z} < 1)$
# * **境界条件（BC）**: $\tilde{u}(0, \tau) = \tilde{u}(1, \tau) = 0 \quad (\tau \ge 0)$
#
# ※ なお、$(0, 0)$ と $(1, 0)$ の角では $\tilde{u}_{\text{IC}} = 1$ と $\tilde{u}_{\text{BC}} = 0$ がぶつかる **コーナー不連続** が存在します。ここも実務的な工夫ポイントであり、初期条件点は端を避けた領域（例：$\tilde{z} \in [0.02, 0.98]$）でサンプリングするか、Soft BC と重み付けでバランスよく学習させます。

# %%
import time

import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn
from scipy.linalg import solve_banded

torch.manual_seed(42)

# Vol.10, 11 と同一パラメータ
H = 10.0
Hd = H / 2.0
cv = 1.0e-6
u0 = 100_000.0
SEC_PER_DAY = 86_400.0
t_max_days = 365.0
t_max_sec = t_max_days * SEC_PER_DAY
Tv_max = cv * t_max_sec / (Hd**2)


def terzaghi_analytical_grid(z, t_sec, n_terms=200):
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


def solve_fdm_cn(nz=41, n_steps=365):
    z = np.linspace(0.0, H, nz)
    dz = z[1] - z[0]
    dt = t_max_sec / n_steps
    r = cv * dt / (dz**2)
    t_sec = np.linspace(0.0, t_max_sec, n_steps + 1)
    u_hist = np.zeros((nz, n_steps + 1), dtype=float)
    u = np.full(nz, u0, dtype=float)
    u[0] = 0.0
    u[-1] = 0.0
    u_hist[:, 0] = u
    alpha = r / 2.0
    m = nz - 2
    ab = np.zeros((3, m), dtype=float)
    ab[0, 1:] = -alpha
    ab[1, :] = 1.0 + 2.0 * alpha
    ab[2, :-1] = -alpha
    for n in range(n_steps):
        u_int = u[1:-1]
        rhs = (1.0 - 2.0 * alpha) * u_int.copy()
        rhs[1:] += alpha * u_int[:-1]
        rhs[:-1] += alpha * u_int[1:]
        u_next = np.zeros(nz, dtype=float)
        u_next[1:-1] = solve_banded((1, 1), ab, rhs)
        u = u_next
        u_hist[:, n + 1] = u
    return z, t_sec, u_hist


class ConsolidationPINN(nn.Module):
    """時間・空間 (z_tilde, tau) -> 無次元過剰間隙水圧 u_tilde を予測する PINN。"""

    def __init__(self, hidden=48, depth=3):
        super().__init__()
        layers = [nn.Linear(2, hidden), nn.Tanh()]
        for _ in range(depth - 1):
            layers.extend([nn.Linear(hidden, hidden), nn.Tanh()])
        layers.append(nn.Linear(hidden, 1))
        self.net = nn.Sequential(*layers)

    def forward(self, z_tilde, tau):
        x = torch.cat([z_tilde, tau], dim=1)
        return self.net(x)


def grad_var(y, x):
    return torch.autograd.grad(
        y, x, grad_outputs=torch.ones_like(y), create_graph=True, retain_graph=True
    )[0]


# Collocation / IC / BC 点の生成（内部の正解データは一切使わない）
rng = np.random.default_rng(42)
n_col = 1500
z_col = torch.tensor(
    rng.uniform(0.0, 1.0, (n_col, 1)), dtype=torch.float32, requires_grad=True
)
t_col = torch.tensor(
    rng.uniform(0.0, 1.0, (n_col, 1)), dtype=torch.float32, requires_grad=True
)

# 初期条件 (tau = 0, 端部の不連続角を除いた内部)
n_ic = 100
z_ic = torch.linspace(0.02, 0.98, n_ic).reshape(-1, 1)
t_ic = torch.zeros_like(z_ic)
u_ic_target = torch.ones_like(z_ic)

# 境界条件 (z_tilde = 0, 1)
n_bc = 100
t_bc = torch.linspace(0.0, 1.0, n_bc).reshape(-1, 1)
z_bc0 = torch.zeros_like(t_bc)
z_bc1 = torch.ones_like(t_bc)

model = ConsolidationPINN(hidden=48, depth=3)
pde_coef = Tv_max / 4.0


def compute_loss():
    u_c = model(z_col, t_col)
    u_tau = grad_var(u_c, t_col)
    u_z = grad_var(u_c, z_col)
    u_zz = grad_var(u_z, z_col)
    loss_phys = torch.mean((u_tau - pde_coef * u_zz) ** 2)

    loss_ic = torch.mean((model(z_ic, t_ic) - u_ic_target) ** 2)
    loss_bc = torch.mean(model(z_bc0, t_bc) ** 2) + torch.mean(model(z_bc1, t_bc) ** 2)

    total = loss_phys + 5.0 * loss_ic + 5.0 * loss_bc
    return total, loss_phys, loss_ic, loss_bc


# 学習（Adam -> L-BFGS）と時間計測
t0_pinn = time.perf_counter()
loss_hist = []

opt_adam = torch.optim.Adam(model.parameters(), lr=5e-3)
for _ in range(700):
    opt_adam.zero_grad()
    loss, _, _, _ = compute_loss()
    loss.backward()
    opt_adam.step()
    loss_hist.append(loss.item())

opt_lbfgs = torch.optim.LBFGS(
    model.parameters(), lr=1.0, max_iter=200, line_search_fn="strong_wolfe"
)


def closure():
    opt_lbfgs.zero_grad()
    loss, _, _, _ = compute_loss()
    loss.backward()
    loss_hist.append(loss.item())
    return loss


opt_lbfgs.step(closure)
time_pinn_train = time.perf_counter() - t0_pinn

final_loss, lp, lic, lbc = compute_loss()
print(f"PINN 学習時間: {time_pinn_train:.2f} s")
print(
    f"最終損失: Total={final_loss.item():.3e}, PDE={lp.item():.3e}, "
    f"IC={lic.item():.3e}, BC={lbc.item():.3e}"
)

# %% [markdown]
# # 2. 理論解（Vol.10）および FDM（Vol.11）との精度・計算時間比較

# %%
t0_ana = time.perf_counter()
z_eval = np.linspace(0.0, H, 41)
t_eval_sec = np.linspace(0.0, t_max_sec, 366)
u_exact = terzaghi_analytical_grid(z_eval, t_eval_sec) / 1000.0
time_ana = time.perf_counter() - t0_ana

t0_fdm = time.perf_counter()
_, _, u_fdm_pa = solve_fdm_cn(nz=41, n_steps=365)
u_fdm = u_fdm_pa / 1000.0
time_fdm = time.perf_counter() - t0_fdm

t0_inf = time.perf_counter()
Zm, Tm = np.meshgrid(z_eval / H, t_eval_sec / t_max_sec, indexing="ij")
with torch.no_grad():
    u_pinn = model(
        torch.tensor(Zm.ravel()[:, None], dtype=torch.float32),
        torch.tensor(Tm.ravel()[:, None], dtype=torch.float32),
    ).numpy().reshape(Zm.shape) * (u0 / 1000.0)
time_pinn_inf = time.perf_counter() - t0_inf

# 初期不連続の t=0 を除いた領域 (t >= 1 day) で精度を比較
for name, pred, elapsed in [
    ("FDM (Crank-Nicolson)", u_fdm[:, 1:], time_fdm),
    ("PINN (Inference)", u_pinn[:, 1:], time_pinn_inf),
]:
    diff = pred - u_exact[:, 1:]
    mae = float(np.mean(np.abs(diff)))
    rmse = float(np.sqrt(np.mean(diff**2)))
    rel_l2 = float(np.linalg.norm(diff) / np.linalg.norm(u_exact[:, 1:]))
    print(
        f"[{name:<20s}] MAE={mae:.3f} kPa, RMSE={rmse:.3f} kPa, "
        f"RelL2={rel_l2:.4f}, 実行時間={elapsed:.4f} s"
    )

# %% [markdown]
# # 3. 等時曲線と誤差分布を可視化する

# %%
fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))

# 1. 等時曲線の比較
for day in [10, 60, 180, 365]:
    idx = int(day)
    axes[0].plot(
        u_exact[:, idx],
        z_eval,
        "k-",
        lw=2.5,
        alpha=0.35,
        label="Analytical" if day == 10 else None,
    )
    axes[0].plot(
        u_fdm[:, idx],
        z_eval,
        ":",
        lw=2.0,
        label=f"FDM t={day}d" if day in (10, 365) else None,
    )
    axes[0].plot(u_pinn[:, idx], z_eval, "--", lw=2.0, label=f"PINN t={day}d")
axes[0].invert_yaxis()
axes[0].set_xlabel("u [kPa]")
axes[0].set_ylabel("Depth z [m]")
axes[0].set_title("Isochrones: Analytical vs. FDM vs. PINN")
axes[0].grid(True)
axes[0].legend(fontsize=8)

# 2. PINN の 2次元 (z, t) 予測コンター
days_grid = t_eval_sec / SEC_PER_DAY
im1 = axes[1].contourf(days_grid, z_eval, u_pinn, levels=20, cmap="viridis")
axes[1].invert_yaxis()
axes[1].set_xlabel("Time [days]")
axes[1].set_ylabel("Depth z [m]")
axes[1].set_title("PINN Predicted u(z, t) [kPa]")
fig.colorbar(im1, ax=axes[1])

# 3. 絶対誤差 |u_PINN - u_exact|
err_map = np.abs(u_pinn - u_exact)
im2 = axes[2].contourf(days_grid, z_eval, err_map, levels=20, cmap="magma")
axes[2].invert_yaxis()
axes[2].set_xlabel("Time [days]")
axes[2].set_ylabel("Depth z [m]")
axes[2].set_title("Absolute Error |u_PINN - u_exact| [kPa]")
fig.colorbar(im2, ax=axes[2])

plt.tight_layout()
plt.show()

# %% [markdown]
# # まとめ
#
# 今回は、Terzaghi 一次元圧密 PDE（時間・空間の2変数）を **PINN** で解きました。
#
# * 内部の教師データなしで、PDE残差・IC・BC だけで全時空 $(z, t)$ の過剰間隙水圧場を再現できました
# * 誤差が集中しやすいのは $t = 0$ かつ排水境界 $z = 0, H$ 付近（初期条件と境界条件が不連続になるコーナー）であることも誤差分布から確認できました
# * **計算時間と精度のトレードオフ**: 順解析（パラメータが全て既知のシミュレーション）だけで見れば FDM は 0.01 秒以下で極めて高精度に解けるのに対し、PINN は数秒の学習が必要です
#
# では、**なぜわざわざ圧密を PINN で解く価値があるのでしょうか？** その最大の答えが、次回の **「逆解析（Inverse Problem）」** です！
#
# ---
#
# ## 参考
#
# * Raissi, M., Perdikaris, P., & Karniadakis, G. E. (2019). Physics-informed neural networks. *Journal of Computational Physics*, 378, 686-707.
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
