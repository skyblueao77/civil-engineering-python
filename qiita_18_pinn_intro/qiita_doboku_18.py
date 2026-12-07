# ruff: noqa: E501, E402, E741
#
# このファイルは、Physics-Informed Neural Network（PINN）の基本原理を
# 簡単な常微分方程式（ODE）を通して実装・検証する入門教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_18_pinn_intro/qiita_doboku_18.py
#
# ※ 学習用の簡略モデルです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * Vol.15〜17 で PyTorch と自動微分（Autograd）を学んだ方
# * 「PINN（物理情報ニューラルネットワーク）」の仕組みを数式と最小コードで理解したい方
# * 近年の PINN 実践で定番となっている **Adam + L-BFGS** や **Hard Boundary Constraint** の効果を知りたい方
# :::
# :::note warn
# **この記事を読む前に**
#
# * 本記事は筆者個人の学習記録であり、所属する大学や特定の団体の公式見解ではありません。
# * 本記事の内容には十分注意を払っていますが、正確性や完全性を保証するものではありません。
# * 本記事で扱う計算は学習を目的とした簡略化されたモデルです。実務上の設計・安全性の判断には使用しないでください。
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_18_pinn_intro/qiita_doboku_18.ipynb)
#
# # はじめに
#
# これまで私たちは「通常の NN（データ駆動のみ）は、学習範囲外に出ると物理法則に反する予測を出してしまう」ことを見てきました。
#
# この問題を根本から解決するアプローチが、**PINN（Physics-Informed Neural Network：物理情報ニューラルネットワーク）** です。
#
# 今回は簡単な常微分方程式（ODE）を題材に、PINN が **「正解データを使わなくても物理法則だけで微分方程式を解ける」** 仕組みと、近年の PINN 研究・実装で標準的に使われる安定化テクニックを体験します。

# %% [markdown]
# # 1. PINN とは何か？（通常の NN との違い）
#
# 通常の NN と PINN の最大の違いは **「損失関数（Loss Function）」** にあります。
#
# ```text
# 通常の NN:
#   Loss = L_data  （観測データとの誤差だけを減らす）
#
# PINN:
#   Loss = L_physics + L_bc + L_ic (+ L_data)
#     ├─ L_physics : 領域内の Collocation Points で支配方程式の残差を 0 にする
#     ├─ L_bc      : 境界条件（Boundary Condition）を満たさせる
#     ├─ L_ic      : 初期条件（Initial Condition）を満たさせる
#     └─ L_data    : もし観測データがあればそれにも合わせる（逆解析や補正で強力）
# ```
#
# つまり PINN は、ニューラルネットワークを「データの丸暗記器」ではなく、**「微分方程式の解を近似するメッシュフリーな関数近似器」** として使います。

# %% [markdown]
# # 2. 実験1：1階 ODE（減衰・排水モデル）を解いて通常 NN と比較する
#
# 土木の貯水池排水や圧密の基本モードと同じ形の 1 階線形 ODE を考えます。
#
# $$\frac{du}{dt} + \alpha u = 0, \qquad u(0) = 1.0, \qquad t \in [0, 2.0]$$
#
# ここでは $\alpha = 2.0$ とします。解析解は $u_{\text{exact}}(t) = e^{-2t}$ です。
#
# 次の 2 つを対決させます。
#
# 1. **通常の NN（Data-only NN）**: $t \in [0, 0.5]$ の区間の 15 点の教師データだけを学習
# 2. **PINN**: 内部の教師データは **0 個**！ 初期条件 $u(0)=1$ と、区間 $[0, 2.0]$ 上の 41 個の **Collocation Points**（選点）での物理残差 $\left(\frac{du}{dt} + 2u\right)^2$ だけを最小化

# %%
import time

import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn

torch.manual_seed(42)


def make_pinn_mlp(in_dim=1, hidden=32, depth=3):
    """PINN 用の滑らかな Tanh MLP を構築する。"""
    layers = [nn.Linear(in_dim, hidden), nn.Tanh()]
    for _ in range(depth - 1):
        layers.extend([nn.Linear(hidden, hidden), nn.Tanh()])
    layers.append(nn.Linear(hidden, 1))
    return nn.Sequential(*layers)


def grad_1d(y, x):
    return torch.autograd.grad(
        y, x, grad_outputs=torch.ones_like(y), create_graph=True, retain_graph=True
    )[0]


alpha = 2.0

# 1) 通常の NN（t in [0, 0.5] のデータのみ学習）
t_data = torch.linspace(0.0, 0.5, 15).reshape(-1, 1)
u_data = torch.exp(-alpha * t_data)

torch.manual_seed(42)
nn_data_only = make_pinn_mlp(1, hidden=32, depth=2)
opt_data = torch.optim.Adam(nn_data_only.parameters(), lr=1e-2)
for _ in range(800):
    opt_data.zero_grad()
    loss = torch.mean((nn_data_only(t_data) - u_data) ** 2)
    loss.backward()
    opt_data.step()

# 2) PINN（教師データなし！ IC + Physics Loss のみ）
torch.manual_seed(42)
pinn_ode = make_pinn_mlp(1, hidden=32, depth=2)
t_ic = torch.tensor([[0.0]])
u_ic = torch.tensor([[1.0]])
t_col = torch.linspace(0.0, 2.0, 41, requires_grad=True).reshape(-1, 1)

# 2段階最適化（近年の PINN 標準手法: Adam で大域収束 → L-BFGS で高精度仕上げ）
opt_adam = torch.optim.Adam(pinn_ode.parameters(), lr=1e-2)
loss_history = []
for _ in range(600):
    opt_adam.zero_grad()
    u_pred_ic = pinn_ode(t_ic)
    loss_ic = torch.mean((u_pred_ic - u_ic) ** 2)

    u_col = pinn_ode(t_col)
    du_dt = grad_1d(u_col, t_col)
    residual = du_dt + alpha * u_col
    loss_phys = torch.mean(residual**2)

    loss = loss_phys + 5.0 * loss_ic
    loss.backward()
    opt_adam.step()
    loss_history.append(loss.item())

opt_lbfgs = torch.optim.LBFGS(
    pinn_ode.parameters(), lr=1.0, max_iter=150, line_search_fn="strong_wolfe"
)


def closure():
    opt_lbfgs.zero_grad()
    loss_ic = torch.mean((pinn_ode(t_ic) - u_ic) ** 2)
    u_col = pinn_ode(t_col)
    du_dt = grad_1d(u_col, t_col)
    loss_phys = torch.mean((du_dt + alpha * u_col) ** 2)
    loss = loss_phys + 5.0 * loss_ic
    loss.backward()
    loss_history.append(loss.item())
    return loss


opt_lbfgs.step(closure)

# 評価とプロット
t_eval = torch.linspace(0.0, 2.0, 201).reshape(-1, 1)
u_exact = torch.exp(-alpha * t_eval).numpy()
with torch.no_grad():
    u_nn_eval = nn_data_only(t_eval).numpy()
    u_pinn_eval = pinn_ode(t_eval).numpy()

rmse_nn = float(np.sqrt(np.mean((u_nn_eval - u_exact) ** 2)))
rmse_pinn = float(np.sqrt(np.mean((u_pinn_eval - u_exact) ** 2)))
print(f"[全体 RMSE] Data-only NN = {rmse_nn:.5f}, PINN = {rmse_pinn:.6f}")

fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
axes[0].axvspan(0.0, 0.5, color="green", alpha=0.08, label="Data-NN Training Range")
axes[0].plot(t_eval.numpy(), u_exact, "k-", lw=2.5, label="Analytical exp(-2t)")
axes[0].plot(
    t_eval.numpy(), u_nn_eval, "--", color="tab:orange", lw=2, label="Data-only NN"
)
axes[0].plot(
    t_eval.numpy(),
    u_pinn_eval,
    ":",
    color="tab:blue",
    lw=2.5,
    label="PINN (No interior data)",
)
axes[0].scatter(t_data.numpy(), u_data.numpy(), color="tab:orange", s=25, zorder=4)
axes[0].set_xlabel("t")
axes[0].set_ylabel("u(t)")
axes[0].set_title("1st-Order ODE: Data-Only NN vs. PINN")
axes[0].grid(True)
axes[0].legend()

axes[1].plot(loss_history, color="tab:blue")
axes[1].axvline(600, color="red", linestyle="--", label="Switch Adam -> L-BFGS")
axes[1].set_yscale("log")
axes[1].set_xlabel("Optimization Step")
axes[1].set_ylabel("Total Loss")
axes[1].set_title("PINN Convergence (Adam + L-BFGS)")
axes[1].grid(True, which="both")
axes[1].legend()

plt.tight_layout()
plt.show()

# %% [markdown]
# **驚きの結果です！**
#
# * **通常の NN** は教師データのない $t > 0.5$ で完全に的外れな曲線へ外れてしまいました
# * **PINN** は内部の教師データが **1 個もない** のに、$t = 2.0$ まで解析解と完全に重なっています
# * 右図の赤い破線以降（**Adam → L-BFGS への切り替え**）で損失が一気に数桁下がっている点にも注目してください。これが近年の PINN 実装で必ず使われる **2段階最適化** の威力です！

# %% [markdown]
# # 3. 実験2：2階境界値問題と「Soft BC vs Hard BC（構造的境界条件）」
#
# 次に、2階境界値 ODE
#
# $$-\frac{d^2 u}{dx^2} = \pi^2 \sin(\pi x), \qquad u(0) = 0, \quad u(1) = 0$$
#
# （解析解 $u_{\text{exact}}(x) = \sin(\pi x)$）を使って、近年の PINN で広く使われている **2つの境界条件の与え方** を比較します。
#
# 1. **Soft BC（ペナルティ法）**: $L_{\text{total}} = L_{\text{physics}} + \lambda (u(0)^2 + u(1)^2)$ のように損失項として加える
# 2. **Hard BC（試行関数 / 距離関数法）**: ネットワーク出力をそのまま使わず、$\hat{u}_\theta(x) = x(1 - x) N_\theta(x)$ と定義する。すると **どんな重み $\theta$ でも $\hat{u}_\theta(0) = \hat{u}_\theta(1) = 0$ が厳密に 0 になる** ため、境界損失 $L_{\text{bc}}$ 自体が不要になり、物理損失だけの最適化に集中できる！


# %%
def solve_2nd_ode_pinn(hard_bc=False):
    torch.manual_seed(42)
    net = make_pinn_mlp(1, hidden=32, depth=2)
    x_col = torch.linspace(0.0, 1.0, 51, requires_grad=True).reshape(-1, 1)
    x_bc = torch.tensor([[0.0], [1.0]])

    def forward_u(x_in):
        raw = net(x_in)
        return x_in * (1.0 - x_in) * raw if hard_bc else raw

    def compute_loss():
        u = forward_u(x_col)
        du = grad_1d(u, x_col)
        d2u = grad_1d(du, x_col)
        rhs = (np.pi**2) * torch.sin(np.pi * x_col)
        loss_phys = torch.mean((-d2u - rhs) ** 2)
        if hard_bc:
            return loss_phys
        loss_bc = torch.mean(forward_u(x_bc) ** 2)
        return loss_phys + 20.0 * loss_bc

    t0 = time.perf_counter()
    opt_a = torch.optim.Adam(net.parameters(), lr=1e-2)
    for _ in range(400):
        opt_a.zero_grad()
        loss = compute_loss()
        loss.backward()
        opt_a.step()

    opt_l = torch.optim.LBFGS(
        net.parameters(), lr=1.0, max_iter=150, line_search_fn="strong_wolfe"
    )

    def closure_2():
        opt_l.zero_grad()
        loss = compute_loss()
        loss.backward()
        return loss

    opt_l.step(closure_2)
    elapsed = time.perf_counter() - t0

    x_ev = torch.linspace(0.0, 1.0, 201).reshape(-1, 1)
    with torch.no_grad():
        u_pred = forward_u(x_ev).numpy()
    u_true = np.sin(np.pi * x_ev.numpy())
    rmse = float(np.sqrt(np.mean((u_pred - u_true) ** 2)))
    bc_err = float(max(abs(u_pred[0, 0]), abs(u_pred[-1, 0])))
    return x_ev.numpy(), u_pred, u_true, rmse, bc_err, elapsed


x_ev, u_soft, u_true_2, rmse_soft, bc_soft, t_soft = solve_2nd_ode_pinn(hard_bc=False)
_, u_hard, _, rmse_hard, bc_hard, t_hard = solve_2nd_ode_pinn(hard_bc=True)

print(
    f"[Soft BC] RMSE = {rmse_soft:.3e}, 境界誤差 = {bc_soft:.3e}, 時間 = {t_soft:.2f} s"
)
print(
    f"[Hard BC] RMSE = {rmse_hard:.3e}, 境界誤差 = {bc_hard:.3e}, 時間 = {t_hard:.2f} s"
)

fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(
    x_ev,
    np.abs(u_soft - u_true_2),
    "--",
    label=f"Soft BC |error| (RMSE={rmse_soft:.2e})",
)
ax.plot(
    x_ev,
    np.abs(u_hard - u_true_2),
    "-",
    label=f"Hard BC |error| (RMSE={rmse_hard:.2e})",
)
ax.set_yscale("log")
ax.set_xlabel("x")
ax.set_ylabel("Absolute Error |u_PINN - u_exact|")
ax.set_title("2nd-Order ODE Error: Soft BC vs. Hard BC")
ax.grid(True, which="both")
ax.legend()
plt.tight_layout()
plt.show()

# %% [markdown]
# Hard BC 版は境界誤差が文字通り **0.0** になり、領域全体の精度もさらに安定して向上することが確認できます。

# %% [markdown]
# # まとめ
#
# 今回は **Physics-Informed Neural Network（PINN）** の基本原理を 2 つの ODE で実装・検証しました。
#
# * PINN は内部教師データがゼロでも、支配方程式の残差（Physics Loss）と初期・境界条件（IC/BC Loss）だけで微分方程式を解けることを確認しました
# * 近年の PINN で標準的な **Adam + L-BFGS の 2 段階最適化** により、損失と誤差を数桁改善できました
# * 境界条件をペナルティで入れる **Soft BC** とネットワーク構造に直接組み込む **Hard BC** の違いを比較しました
#
# 次回（Vol.19）は、この技術を使って **Vol.8 の単純支持梁（4階微分方程式 Euler-Bernoulli 梁）** を PINN で解きます！
#
# ---
#
# ## 参考
#
# * Raissi, M., Perdikaris, P., & Karniadakis, G. E. (2019). Physics-informed neural networks. *Journal of Computational Physics*, 378, 686-707.
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
