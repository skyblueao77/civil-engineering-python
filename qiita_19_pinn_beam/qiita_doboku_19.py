# ruff: noqa: E501, E402, E741
#
# このファイルは、Vol.8 の単純支持梁（Euler-Bernoulli 梁の4階微分方程式）を
# PINN（Physics-Informed Neural Network）で解き、Vol.8 の解析解と比較する教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_19_pinn_beam/qiita_doboku_19.py
#
# ※ 学習用の簡略モデルです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * Vol.8（単純梁の解析解）および Vol.17〜18（自動微分・PINN入門）を読んだ方
# * 4 階微分方程式（$EI \frac{d^4 w}{dx^4} = q$）を PINN で解く実践テクニックを学びたい方
# * 工学問題を PINN に落とし込む際に不可欠な「無次元化」の重要性を理解したい方
# :::
# :::note warn
# **この記事を読む前に**
#
# * 本記事は筆者個人の学習記録であり、所属する大学や特定の団体の公式見解ではありません。
# * 本記事の内容には十分注意を払っていますが、正確性や完全性を保証するものではありません。
# * 本記事で扱う計算は学習を目的とした簡略化されたモデルです。実務上の構造設計・安全性の判断には使用しないでください。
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_19_pinn_beam/qiita_doboku_19.ipynb)
#
# # はじめに
#
# 今回は、Vol.8 で扱った **等分布荷重を受ける単純支持梁** をそのまま再利用し、理論式に数値を代入するのではなく **4 階の微分方程式そのものを PINN で解く** ことに挑戦します！
#
# しかも、PINN でたわみ $w(x)$ が求まれば、自動微分で 2 階微分して **曲げモーメント $M(x) = -EI w''(x)$**、3 階微分して **せん断力 $V(x) = -EI w'''(x)$** まで同時に取り出すことができます。

# %% [markdown]
# # 1. Vol.8 の問題設定と「無次元化」の重要性
#
# Vol.8 とまったく同じ梁パラメータを設定します。
#
# * $L = 10.0\ \mathrm{m}$
# * $q = 10{,}000\ \mathrm{N/m}$
# * $E = 200\ \mathrm{GPa} = 2.0 \times 10^{11}\ \mathrm{Pa}$
# * $I = 8.0 \times 10^{-5}\ \mathrm{m^4}$
#
# Euler-Bernoulli 梁の支配方程式と単純支持の境界条件は次の通りです。
#
# $$EI \frac{d^4 w}{dx^4} = q, \qquad w(0) = w(L) = 0, \quad w''(0) = w''(L) = 0$$
#
# ## なぜ「無次元化」が必須なのか？
#
# もしこの式をそのまま `float32` の NN に入れると、$EI = 1.6 \times 10^7$、$q = 10^4$、一方で最大たわみは $w_{\max} \approx 0.0814\ \mathrm{m}$（$81.38\ \mathrm{mm}$）となり、**約 8 桁（$10^{8.3}$ 倍）ものスケール差が生じて学習が収束しにくくなります**（実務の PINN 実装で最も多い失敗原因です）。
#
# そこで次のように **無次元化（Non-dimensionalization）** を行います。
#
# $$\xi = \frac{x}{L} \in [0, 1], \qquad \tilde{w}(\xi) = \frac{EI}{q L^4} w(x)$$
#
# 連鎖律により $\frac{d^4 w}{dx^4} = \frac{q}{EI}\frac{d^4 \tilde{w}}{d\xi^4}$ となるため、支配方程式と境界条件は驚ほどシンプルな形になります！
#
# $$\frac{d^4 \tilde{w}}{d\xi^4} = 1, \qquad \tilde{w}(0) = \tilde{w}(1) = 0, \quad \tilde{w}''(0) = \tilde{w}''(1) = 0$$
#
# さらに、Vol.18 で学んだ **Hard BC** を使い、ネットワークの予測値を
#
# $$\tilde{w}_\theta(\xi) = \xi (1 - \xi) N_\theta(\xi)$$
#
# とすれば、$\tilde{w}(0) = \tilde{w}(1) = 0$ が自動的に厳密満足されます。あとは境界での曲げモーメント条件 $\tilde{w}''(0) = \tilde{w}''(1) = 0$ と領域内部の 4 階微分残差 $(\tilde{w}'''' - 1)^2$ だけを最小化すれば OK です。

# %%
import time

import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn

torch.manual_seed(42)

# Vol.8 の梁パラメータを完全に再利用
L = 10.0
q = 10_000.0
E = 200e9
I_inertia = 8.0e-5
EI = E * I_inertia
w_scale = q * (L**4) / EI  # 無次元たわみ -> 実たわみ [m] への換算係数


def beam_analytical_vol8(x):
    """Vol.8 の理論式による V(x), M(x), w(x) を返す。"""
    RA = q * L / 2.0
    V = RA - q * x
    M = RA * x - 0.5 * q * (x**2)
    w = q / (24.0 * EI) * (x**4 - 2.0 * L * x**3 + (L**3) * x)
    return V, M, w


def grad_1d(y, x):
    return torch.autograd.grad(
        y, x, grad_outputs=torch.ones_like(y), create_graph=True, retain_graph=True
    )[0]


class BeamPINN(nn.Module):
    """Hard BC (w(0)=w(1)=0) を組み込んだ無次元梁用 PINN。"""

    def __init__(self, hidden=32):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(1, hidden),
            nn.Tanh(),
            nn.Linear(hidden, hidden),
            nn.Tanh(),
            nn.Linear(hidden, hidden),
            nn.Tanh(),
            nn.Linear(hidden, 1),
        )

    def forward(self, xi):
        return xi * (1.0 - xi) * self.net(xi)


# ※ 4階自動微分は float32 でも動くが、float64 なら L-BFGS が高精度に収束する
model = BeamPINN(hidden=32).double()

xi_col = torch.linspace(
    0.02, 0.98, 49, dtype=torch.float64, requires_grad=True
).reshape(-1, 1)
xi_bc = torch.tensor([[0.0], [1.0]], dtype=torch.float64, requires_grad=True)


def compute_beam_pinn_loss():
    # 領域内の 4階微分残差 d^4 w_tilde / d xi^4 - 1 = 0
    w = model(xi_col)
    dw = grad_1d(w, xi_col)
    d2w = grad_1d(dw, xi_col)
    d3w = grad_1d(d2w, xi_col)
    d4w = grad_1d(d3w, xi_col)
    loss_phys = torch.mean((d4w - 1.0) ** 2)

    # 両端のモーメント条件 w''(0) = w''(1) = 0
    w_b = model(xi_bc)
    dw_b = grad_1d(w_b, xi_bc)
    d2w_b = grad_1d(dw_b, xi_bc)
    loss_moment_bc = torch.mean(d2w_b**2)

    return loss_phys + 5.0 * loss_moment_bc, loss_phys, loss_moment_bc


# 学習（Adam -> L-BFGS）と学習時間の記録
t_start = time.perf_counter()
loss_hist = []

opt_adam = torch.optim.Adam(model.parameters(), lr=5e-3)
for _ in range(400):
    opt_adam.zero_grad()
    loss, _, _ = compute_beam_pinn_loss()
    loss.backward()
    opt_adam.step()
    loss_hist.append(loss.item())

opt_lbfgs = torch.optim.LBFGS(
    model.parameters(), lr=1.0, max_iter=200, line_search_fn="strong_wolfe"
)


def closure():
    opt_lbfgs.zero_grad()
    loss, _, _ = compute_beam_pinn_loss()
    loss.backward()
    loss_hist.append(loss.item())
    return loss


opt_lbfgs.step(closure)
train_time = time.perf_counter() - t_start

final_loss, lp, lbc = compute_beam_pinn_loss()
print(f"学習時間: {train_time:.2f} s")
print(
    f"最終損失: Total={final_loss.item():.3e}, "
    f"Physics={lp.item():.3e}, MomentBC={lbc.item():.3e}"
)

# %% [markdown]
# # 2. Vol.8 の解析解（たわみ・曲げモーメント・せん断力）と比較する
#
# 無次元空間の予測値 $\tilde{w}, \tilde{w}'', \tilde{w}'''$ を、次の換算式で物理単位（$\mathrm{mm}$, $\mathrm{kN\cdot m}$, $\mathrm{kN}$）へ戻して比較します。
#
# * たわみ：$w(x) = \frac{q L^4}{EI}\,\tilde{w}(\xi)$
# * 曲げモーメント：$M(x) = -q L^2\,\tilde{w}''(\xi)$（上側圧縮・中央正モーメントの符号定義に合わせる場合、Vol.8 は $M(x) = \frac{qL}{2}x - \frac{q}{2}x^2 > 0$ で、$\tilde{w}''(\xi) < 0$ より $-q L^2 \tilde{w}''(\xi)$）
# * せん断力：$V(x) = -q L\,\tilde{w}'''(\xi)$

# %%
xi_eval = torch.linspace(
    0.0, 1.0, 201, dtype=torch.float64, requires_grad=True
).reshape(-1, 1)
w_t = model(xi_eval)
dw_t = grad_1d(w_t, xi_eval)
d2w_t = grad_1d(dw_t, xi_eval)
d3w_t = grad_1d(d2w_t, xi_eval)

x_eval = (xi_eval.detach().numpy().ravel()) * L
w_pinn = w_t.detach().numpy().ravel() * w_scale
M_pinn = -d2w_t.detach().numpy().ravel() * q * (L**2)
V_pinn = -d3w_t.detach().numpy().ravel() * q * L

V_exact, M_exact, w_exact = beam_analytical_vol8(x_eval)

# 誤差指標
w_rmse_mm = float(np.sqrt(np.mean(((w_pinn - w_exact) * 1000.0) ** 2)))
w_rel_err = float(np.linalg.norm(w_pinn - w_exact) / np.linalg.norm(w_exact))
M_rmse_kNm = float(np.sqrt(np.mean(((M_pinn - M_exact) / 1000.0) ** 2)))
V_rmse_kN = float(np.sqrt(np.mean(((V_pinn - V_exact) / 1000.0) ** 2)))

print(
    f"最大たわみ: PINN = {w_pinn.max() * 1000.0:.4f} mm "
    f"vs 解析解 = {w_exact.max() * 1000.0:.4f} mm"
)
print(f"たわみ w RMSE = {w_rmse_mm:.4e} mm (相対 L2 誤差 = {w_rel_err:.3e})")
print(f"曲げモーメント M RMSE = {M_rmse_kNm:.4e} kN·m")
print(f"せん断力 V RMSE       = {V_rmse_kN:.4e} kN")

# %% [markdown]
# # 3. 結果と誤差分布を可視化する

# %%
fig, axes = plt.subplots(2, 2, figsize=(12, 8.5))

# 1. たわみ
axes[0, 0].plot(x_eval, w_exact * 1000.0, "k-", lw=2.5, label="Analytical (Vol.8)")
axes[0, 0].plot(x_eval, w_pinn * 1000.0, "--", color="tab:blue", lw=2.2, label="PINN")
axes[0, 0].invert_yaxis()
axes[0, 0].set_title("Deflection w(x) [mm]")
axes[0, 0].set_xlabel("x [m]")
axes[0, 0].set_ylabel("w [mm]")
axes[0, 0].legend()

# 2. 曲げモーメント
axes[0, 1].plot(x_eval, M_exact / 1000.0, "k-", lw=2.5, label="Analytical (Vol.8)")
axes[0, 1].plot(
    x_eval, M_pinn / 1000.0, "--", color="tab:green", lw=2.2, label="PINN (-EI w'')"
)
axes[0, 1].set_title("Bending Moment M(x) [kN·m]")
axes[0, 1].set_xlabel("x [m]")
axes[0, 1].set_ylabel("M [kN·m]")
axes[0, 1].legend()

# 3. せん断力
axes[1, 0].plot(x_eval, V_exact / 1000.0, "k-", lw=2.5, label="Analytical (Vol.8)")
axes[1, 0].plot(
    x_eval, V_pinn / 1000.0, "--", color="tab:red", lw=2.2, label="PINN (-EI w''')"
)
axes[1, 0].set_title("Shear Force V(x) [kN]")
axes[1, 0].set_xlabel("x [m]")
axes[1, 0].set_ylabel("V [kN]")
axes[1, 0].legend()

# 4. たわみの絶対誤差分布
axes[1, 1].plot(x_eval, np.abs(w_pinn - w_exact) * 1000.0, color="tab:purple", lw=2)
axes[1, 1].set_title("Absolute Deflection Error |w_PINN - w_exact| [mm]")
axes[1, 1].set_xlabel("x [m]")
axes[1, 1].set_ylabel("Absolute Error [mm]")

for ax in axes.flat:
    ax.grid(True)

plt.tight_layout()
plt.show()

# %% [markdown]
# たわみ $w(x)$ だけでなく、2階微分から得た曲げモーメント $M(x)$ も 3階微分から得たせん断力 $V(x)$ も、Vol.8 の解析解とほぼ完全に一致しています！
#
# Vol.17 で見た「データ駆動 NN は 3 階微分で大きく波打ってしまう」問題が、**4 階微分方程式そのものを損失関数に入れた PINN** によって完全に解消されたことが確認できました。

# %% [markdown]
# # まとめ
#
# 今回は、Vol.8 の単純支持梁を **PINN（4 階自動微分）** で解析しました。
#
# * 生単位のままでは桁差が大きすぎるため、**無次元化**（$\xi = x/L, \tilde{w} = \frac{EI}{qL^4}w$）と `float64` が 4 階 PDE の高精度解法に非常に有効であることを確認しました
# * Hard BC 構造と Adam + L-BFGS により、教師データなしでたわみ・曲げモーメント・せん断力まで解析解と高い精度で一致しました
# * 一方で、解析解や FEM なら一瞬で終わる単純梁に数秒の学習時間がかかるため、「何に PINN を使うべきか」も意識しておく必要があります
#
# 次回（Vol.20）は、空間 $z$ と時間 $t$ の2変数を持つ **偏微分方程式（Terzaghi 一次元圧密 PDE）** を PINN で解きます！
#
# ---
#
# ## 参考
#
# * Raissi, M., Perdikaris, P., & Karniadakis, G. E. (2019). Physics-informed neural networks. *Journal of Computational Physics*, 378, 686-707.
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
