# ruff: noqa: E501, E402, E741
#
# このファイルは、まばらでノイズを含む過剰間隙水圧の観測データから
# PINN によって未知の圧密係数 cv を同定（逆解析）する教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_21_pinn_inverse/qiita_doboku_21.py
#
# ※ 学習用の簡略モデルです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * Vol.20（PINNによる一次元圧密の順解析）を読んだ方
# * 「観測データから地盤定数 $c_v$ を逆算する（逆解析）」を PINN で実装してみたい方
# * 順解析と逆解析の違い、そして実務において PINN が最も輝く場面を理解したい方
# :::
# :::note warn
# **この記事を読む前に**
#
# * 本記事は筆者個人の学習記録であり、所属する大学や特定の団体の公式見解ではありません。
# * 本記事の内容には十分注意を払っていますが、正確性や完全性を保証するものではありません。
# * 本記事で扱うデータと計算は学習目的のサンプルです。実務上の地盤調査・情報化施工の判断には使用しないでください。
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_21_pinn_inverse/qiita_doboku_21.ipynb)
#
# # はじめに
#
# 前回（Vol.20）では、圧密係数 $c_v$ が既知の条件で過剰間隙水圧 $u(z, t)$ を求める **順解析（Forward Problem）** を行いました。
#
# しかし、実際の地盤工学の現場では、土質試験の値と現場の実挙動が異なることがよくあり、
#
# > **「埋設した数個の間隙水圧計の時系列データから、実際の地盤の圧密係数 $c_v$ を逆算し、将来の圧密沈下を予測したい」**
#
# という **逆解析（Inverse Problem）** が極めて重要になります（情報化施工／観測的施工法）。
#
# 従来の数値解析（FDM / FEM）で逆解析をするには、パラメータを変えながら何百回も順解析をやり直す必要がありますが、**PINN では「未知の $c_v$ もネットワークの重みと同じ学習可能パラメータ（`nn.Parameter`）にするだけ」で、1 回の学習で $c_v$ の推定と全時空場 $u(z, t)$ の再構築を同時に行えます！**

# %% [markdown]
# # 1. 順解析と逆解析の違い・問題設定
#
# ```text
# 順解析（Forward） :  cv（既知） + PDE + IC/BC          ──→ u(z, t) を求める
# 逆解析（Inverse） :  まばらな観測 u_obs + PDE + IC/BC ──→ 未知の cv と u(z, t) を同時に推定
# ```
#
# ここでは、真の圧密係数を **$c_{v,\text{true}} = 1.0 \times 10^{-6}\ \mathrm{m^2/s}$** とし、地盤内部の 3 深度（$z = 2.5, 5.0, 7.5\ \mathrm{m}$）× 8 時刻（$t = 15 \sim 240\ \mathrm{days}$）の **計 24 点だけの観測データ** を用意します。
#
# 一方で、PINN に最初に与える $c_v$ の初期予想値は **2.5 倍ずれた誤った値**（$2.5 \times 10^{-6}\ \mathrm{m^2/s}$）からスタートさせ、どこまで真値にたどり着けるかを検証します！
#
# ※ 物理パラメータの $c_v$ は必ず正の値（$c_v > 0$）でなければならないため、直接 $c_v$ を最適化するのではなく対数パラメータ $\theta = \ln(c_v / c_{v,\text{ref}})$ を学習させ、$c_v = c_{v,\text{ref}} \exp(\theta)$ とするのが現代の PINN 逆解析における安定化の定番テクニックです。

# %%
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn

torch.manual_seed(42)

H = 10.0
Hd = H / 2.0
cv_true = 1.0e-6
cv_ref = 1.0e-6
u0 = 100_000.0
SEC_PER_DAY = 86_400.0
t_max_days = 365.0
t_max_sec = t_max_days * SEC_PER_DAY


def terzaghi_u(z, t_sec, cv_val, n_terms=200):
    z_arr = np.asarray(z, dtype=float)
    tv_arr = cv_val * np.asarray(t_sec, dtype=float) / (Hd**2)
    u = np.zeros(np.broadcast_shapes(z_arr.shape, tv_arr.shape), dtype=float)
    for k in range(n_terms):
        lam = (2 * k + 1) * np.pi / 2.0
        u += (
            (4.0 * u0 / ((2 * k + 1) * np.pi))
            * np.sin(lam * z_arr / Hd)
            * np.exp(-(lam**2) * tv_arr)
        )
    return u


# 観測データ点の設計 (3深度 x 8時刻 = 24点, t <= 240日)
obs_depths = np.array([2.5, 5.0, 7.5])
obs_days = np.array([15.0, 30.0, 60.0, 90.0, 120.0, 150.0, 180.0, 240.0])
Z_obs, T_obs = np.meshgrid(obs_depths, obs_days, indexing="ij")
u_obs_clean_kpa = terzaghi_u(Z_obs, T_obs * SEC_PER_DAY, cv_true) / 1000.0

rng = np.random.default_rng(42)
u_obs_noisy_kpa = u_obs_clean_kpa + rng.normal(
    0.0, 2.0, size=u_obs_clean_kpa.shape
)  # +-2 kPa センサーノイズ

print(
    f"観測データ点数: {Z_obs.size} 点 "
    f"(深さ {obs_depths} m, 時刻 {obs_days[0]:.0f}~{obs_days[-1]:.0f} 日)"
)

# %% [markdown]
# # 2. 逆解析 PINN モデルを実装する


# %%
class InverseConsolidationPINN(nn.Module):
    """場の予測ネットワークと未知パラメータ log(cv/cv_ref) を同時に学習する PINN。"""

    def __init__(self, cv_init=2.5e-6, hidden=48, depth=3):
        super().__init__()
        layers = [nn.Linear(2, hidden), nn.Tanh()]
        for _ in range(depth - 1):
            layers.extend([nn.Linear(hidden, hidden), nn.Tanh()])
        layers.append(nn.Linear(hidden, 1))
        self.net = nn.Sequential(*layers)
        # 未知パラメータを対数空間で保持し、常に cv > 0 を保証する
        self.theta_cv = nn.Parameter(
            torch.tensor([np.log(cv_init / cv_ref)], dtype=torch.float32)
        )

    @property
    def cv_est(self):
        return cv_ref * torch.exp(self.theta_cv)

    def forward(self, z_tilde, tau):
        return self.net(torch.cat([z_tilde, tau], dim=1))


def grad_var(y, x):
    return torch.autograd.grad(
        y, x, grad_outputs=torch.ones_like(y), create_graph=True, retain_graph=True
    )[0]


def run_inverse_pinn(u_obs_kpa_array, cv_init=2.5e-6):
    torch.manual_seed(42)
    rng_local = np.random.default_rng(123)

    model = InverseConsolidationPINN(cv_init=cv_init, hidden=48, depth=3)

    # 観測データ（無次元化）
    z_obs_t = torch.tensor((Z_obs.ravel() / H)[:, None], dtype=torch.float32)
    t_obs_t = torch.tensor((T_obs.ravel() / t_max_days)[:, None], dtype=torch.float32)
    u_obs_t = torch.tensor(
        (u_obs_kpa_array.ravel() / (u0 / 1000.0))[:, None], dtype=torch.float32
    )

    # Collocation, IC, BC
    n_col = 1200
    z_col = torch.tensor(
        rng_local.uniform(0.0, 1.0, (n_col, 1)), dtype=torch.float32, requires_grad=True
    )
    t_col = torch.tensor(
        rng_local.uniform(0.0, 1.0, (n_col, 1)), dtype=torch.float32, requires_grad=True
    )

    z_ic = torch.linspace(0.02, 0.98, 80).reshape(-1, 1)
    t_ic = torch.zeros_like(z_ic)
    u_ic = torch.ones_like(z_ic)

    t_bc = torch.linspace(0.0, 1.0, 80).reshape(-1, 1)
    z_bc0 = torch.zeros_like(t_bc)
    z_bc1 = torch.ones_like(t_bc)

    def loss_fn():
        u_c = model(z_col, t_col)
        u_tau = grad_var(u_c, t_col)
        u_z = grad_var(u_c, z_col)
        u_zz = grad_var(u_z, z_col)

        # 学習中の推定 cv を組み込んだ PDE 残差
        tv_max_est = model.cv_est * t_max_sec / (Hd**2)
        loss_phys = torch.mean((u_tau - (tv_max_est / 4.0) * u_zz) ** 2)
        loss_data = torch.mean((model(z_obs_t, t_obs_t) - u_obs_t) ** 2)
        loss_ic = torch.mean((model(z_ic, t_ic) - u_ic) ** 2)
        loss_bc = torch.mean(model(z_bc0, t_bc) ** 2) + torch.mean(
            model(z_bc1, t_bc) ** 2
        )
        return loss_phys + 10.0 * loss_data + 2.0 * loss_ic + 4.0 * loss_bc

    cv_history = []
    opt_a = torch.optim.Adam(model.parameters(), lr=5e-3)
    for _ in range(800):
        opt_a.zero_grad()
        loss = loss_fn()
        loss.backward()
        opt_a.step()
        cv_history.append(float(model.cv_est.item()))

    opt_l = torch.optim.LBFGS(
        model.parameters(), lr=1.0, max_iter=200, line_search_fn="strong_wolfe"
    )

    def closure():
        opt_l.zero_grad()
        loss = loss_fn()
        loss.backward()
        cv_history.append(float(model.cv_est.item()))
        return loss

    opt_l.step(closure)
    return model, cv_history


# %% [markdown]
# # 3. 実験1（ノイズなし）と実験2（ノイズあり）を実行・比較する

# %%
model_clean, hist_clean = run_inverse_pinn(u_obs_clean_kpa, cv_init=2.5e-6)
model_noisy, hist_noisy = run_inverse_pinn(u_obs_noisy_kpa, cv_init=2.5e-6)

cv_est_clean = float(model_clean.cv_est.item())
cv_est_noisy = float(model_noisy.cv_est.item())

err_clean = abs(cv_est_clean - cv_true) / cv_true * 100.0
err_noisy = abs(cv_est_noisy - cv_true) / cv_true * 100.0

print(f"真値 cv            = {cv_true:.4e} m^2/s")
print(f"[ノイズなし] 推定 cv = {cv_est_clean:.4e} m^2/s (相対誤差 = {err_clean:.2f}%)")
print(f"[ノイズあり] 推定 cv = {cv_est_noisy:.4e} m^2/s (相対誤差 = {err_noisy:.2f}%)")

# 学習過程の cv 収束曲線 + 観測されていない未来時刻 (t = 365日) の予測検証
fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))

axes[0].axhline(
    cv_true * 1e6, color="black", linestyle="-", lw=2.2, label="True cv (1.0e-6)"
)
axes[0].plot(
    np.array(hist_clean) * 1e6,
    "--",
    lw=2,
    label=f"Noiseless (est={cv_est_clean * 1e6:.3f}e-6)",
)
axes[0].plot(
    np.array(hist_noisy) * 1e6,
    ":",
    lw=2.2,
    label=f"Noisy +-2kPa (est={cv_est_noisy * 1e6:.3f}e-6)",
)
axes[0].set_xlabel("Optimization Step")
axes[0].set_ylabel("Estimated cv [10^-6 m^2/s]")
axes[0].set_title("Inverse PINN Parameter Identification")
axes[0].grid(True)
axes[0].legend()

# 観測は t<=240日までだが、t=365日（未来）の深さ分布も物理法則により予測できるか？
z_eval = np.linspace(0.0, H, 101)
u_365_true = terzaghi_u(z_eval, 365.0 * SEC_PER_DAY, cv_true) / 1000.0
with torch.no_grad():
    zt = torch.tensor((z_eval / H)[:, None], dtype=torch.float32)
    tt = torch.ones_like(zt)  # tau = 1.0 -> 365日
    u_365_clean = model_clean(zt, tt).numpy().ravel() * (u0 / 1000.0)
    u_365_noisy = model_noisy(zt, tt).numpy().ravel() * (u0 / 1000.0)

axes[1].plot(u_365_true, z_eval, "k-", lw=2.5, label="Analytical (t=365 d)")
axes[1].plot(u_365_clean, z_eval, "--", lw=2, label="PINN Inverse (Noiseless)")
axes[1].plot(u_365_noisy, z_eval, ":", lw=2.2, label="PINN Inverse (Noisy)")
axes[1].invert_yaxis()
axes[1].set_xlabel("Excess Pore Water Pressure u [kPa]")
axes[1].set_ylabel("Depth z [m]")
axes[1].set_title("Future Prediction (t = 365 d, Unobserved Time)")
axes[1].grid(True)
axes[1].legend()

plt.tight_layout()
plt.show()

# %% [markdown]
# **これこそが土木工学で PINN を使う最大の理由です！**
#
# 1. **初期値が 2.5 倍もズレていたのに、わずか 24 点の観測データから真の $c_v$ を数％以内の誤差で自動同定** できました
# 2. **$\pm 2\ \mathrm{kPa}$ の観測ノイズがあっても**、支配方程式という強い物理正則化が効くためノイズに引きずられず安定した $c_v$ が求まりました
# 3. 観測が終わった後の **未来時刻（$t = 365\ \mathrm{days}$）の分布** まで、通常の NN とは違って物理法則通りに正確に予測できています

# %% [markdown]
# # まとめ
#
# 今回は、PINN を使った **逆解析（Inverse Problem）** により未知の圧密係数 $c_v$ を推定しました。
#
# * 順解析とは異なり、逆解析では「まばらな観測データ」と「支配方程式（PDE）」の両方を損失関数に入れて未知の物理定数を同時に最適化できます
# * 対数パラメータ化（$c_v = c_{v,\text{ref}} \exp(\theta)$）により、最適化中の正値性を保ちながら安定に収束させることができました
# * 観測ノイズがあっても物理残差がフィルタの役割を果たし、信頼性の高いパラメータ同定と将来予測が可能になることを確認しました
#
# いよいよ次回の最終回（Vol.22）では、これまで学んできた **解析解・FDM・FEM・ML（scikit-learn）・NN（PyTorch）・PINN** のすべてを同一条件で徹底比較し、連載全体のまとめを行います！
#
# ---
#
# ## 参考
#
# * Raissi, M., Perdikaris, P., & Karniadakis, G. E. (2019). Physics-informed neural networks. *Journal of Computational Physics*, 378, 686-707.
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
