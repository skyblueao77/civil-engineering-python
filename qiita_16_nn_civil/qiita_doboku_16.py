# ruff: noqa: E501, E402, E741
#
# このファイルは、Vol.8（単純梁）および Vol.10（一次元圧密）のデータを
# PyTorch ニューラルネットワーク（NN）で近似し、scikit-learn や解析解と比較する教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_16_nn_civil/qiita_doboku_16.py
#
# ※ 学習用の簡略モデルです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * Vol.14（梁・圧密の機械学習）および Vol.15（PyTorch入門）を読んだ方
# * ニューラルネットワーク（NN）で土木現象のサロゲートモデルを作り、scikit-learn と違いを比較したい方
# * 「通常の NN（データ駆動のみ）」が持つ外挿の限界を体感し、PINN の必要性を理解したい方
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_16_nn_civil/qiita_doboku_16.ipynb)
#
# # はじめに
#
# 前回（Vol.15）は PyTorch の基本を学びました。今回は Vol.8（単純梁）と Vol.10（Terzaghi 一次元圧密）という 2 つの土木工学現象を **ニューラルネットワーク（NN）** で近似してみます。
#
# 「決定木系（RandomForest 等）と違って滑らかな連続関数を表現できる NN なら、物理現象も外挿までうまく予測できるのでは？」と期待したくなりますが、実際はどうでしょうか？ 実験で確かめてみましょう。

# %% [markdown]
# # 1. Vol.8（梁）と Vol.10（圧密）のデータを準備する

# %%
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, TensorDataset

torch.manual_seed(42)


def max_deflection(L, q, E, I_inertia):
    """Vol.8 単純支持梁の最大たわみ [m]。"""
    return 5.0 * q * (L**4) / (384.0 * E * I_inertia)


def terzaghi_pore_pressure(z, t_sec, u0, cv, Hd, n_terms=200):
    """Vol.10 Terzaghi一次元圧密の過剰間隙水圧。"""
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


def build_nn(in_dim, hidden=64, depth=3):
    """滑らかな Tanh 活性化関数を用いた MLP を構築する。"""
    layers = [nn.Linear(in_dim, hidden), nn.Tanh()]
    for _ in range(depth - 1):
        layers.extend([nn.Linear(hidden, hidden), nn.Tanh()])
    layers.append(nn.Linear(hidden, 1))
    return nn.Sequential(*layers)


def train_regressor_nn(
    X_tr, y_tr, X_val, y_val, epochs=250, lr=5e-3, hidden=64, depth=3
):
    """標準化付きの PyTorch MLP 回帰モデルを学習する。"""
    x_mean, x_std = X_tr.mean(axis=0), X_tr.std(axis=0) + 1e-8
    y_mean, y_std = y_tr.mean(axis=0), y_tr.std(axis=0) + 1e-8

    X_tr_t = torch.tensor((X_tr - x_mean) / x_std, dtype=torch.float32)
    y_tr_t = torch.tensor((y_tr - y_mean) / y_std, dtype=torch.float32).reshape(-1, 1)
    X_va_t = torch.tensor((X_val - x_mean) / x_std, dtype=torch.float32)
    y_va_t = torch.tensor((y_val - y_mean) / y_std, dtype=torch.float32).reshape(-1, 1)

    loader = DataLoader(TensorDataset(X_tr_t, y_tr_t), batch_size=64, shuffle=True)
    model = build_nn(X_tr.shape[1], hidden=hidden, depth=depth)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-5)
    loss_fn = nn.MSELoss()

    hist_tr, hist_va = [], []
    for _ in range(epochs):
        model.train()
        total = 0.0
        for xb, yb in loader:
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            opt.step()
            total += loss.item() * len(xb)
        hist_tr.append(total / len(X_tr_t))

        model.eval()
        with torch.no_grad():
            hist_va.append(loss_fn(model(X_va_t), y_va_t).item())

    def predict_fn(X_new):
        model.eval()
        with torch.no_grad():
            Xt = torch.tensor((X_new - x_mean) / x_std, dtype=torch.float32)
            return model(Xt).numpy().ravel() * y_std + y_mean

    return model, predict_fn, hist_tr, hist_va


# %% [markdown]
# # 2. 実験1：Vol.8 単純梁のたわみを NN で近似する
#
# Vol.14 と同じ $L \in [5, 15]\ \mathrm{m}$ の範囲で 800 件の計算データを生成し、PyTorch NN と scikit-learn の `RandomForestRegressor` を比較します。

# %%
rng = np.random.default_rng(42)
n_beam = 800
L_b = rng.uniform(5.0, 15.0, size=n_beam)
q_b = rng.uniform(5.0, 30.0, size=n_beam)
E_b = rng.uniform(150.0, 250.0, size=n_beam)
I_b = rng.uniform(4.0, 20.0, size=n_beam)

X_beam = np.column_stack([L_b, q_b, E_b, I_b])
y_beam = max_deflection(L_b, q_b * 1000.0, E_b * 1e9, I_b * 1e-5) * 1000.0

Xb_tr, Xb_val, yb_tr, yb_val = train_test_split(
    X_beam, y_beam, test_size=0.2, random_state=42
)

_, nn_beam_pred, hist_b_tr, hist_b_va = train_regressor_nn(
    Xb_tr, yb_tr, Xb_val, yb_val, epochs=220, lr=5e-3, hidden=64, depth=3
)
rf_beam = RandomForestRegressor(n_estimators=150, max_depth=12, random_state=42).fit(
    Xb_tr, yb_tr
)

pred_nn_b = nn_beam_pred(Xb_val)
pred_rf_b = rf_beam.predict(Xb_val)

print(
    f"[梁 内挿検証] PyTorch NN  : MAE={mean_absolute_error(yb_val, pred_nn_b):.3f} mm, "
    f"RMSE={root_mean_squared_error(yb_val, pred_nn_b):.3f} mm, "
    f"R2={r2_score(yb_val, pred_nn_b):.5f}"
)
print(
    f"[梁 内挿検証] RandomForest: MAE={mean_absolute_error(yb_val, pred_rf_b):.3f} mm, "
    f"RMSE={root_mean_squared_error(yb_val, pred_rf_b):.3f} mm, "
    f"R2={r2_score(yb_val, pred_rf_b):.5f}"
)

# 外挿実験 (L = 5 ~ 22 m)
L_sw = np.linspace(5.0, 22.0, 171)
X_sw = np.column_stack(
    [L_sw, np.full_like(L_sw, 10.0), np.full_like(L_sw, 200.0), np.full_like(L_sw, 8.0)]
)
y_sw_true = max_deflection(L_sw, 10_000.0, 200e9, 8.0e-5) * 1000.0

fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
axes[0].plot(hist_b_tr, label="Train Loss")
axes[0].plot(hist_b_va, label="Validation Loss")
axes[0].set_yscale("log")
axes[0].set_xlabel("Epoch")
axes[0].set_ylabel("Scaled MSE")
axes[0].set_title("Beam NN Training Curve")
axes[0].grid(True, which="both")
axes[0].legend()

axes[1].axvspan(5.0, 15.0, color="green", alpha=0.08, label="Training Range")
axes[1].plot(L_sw, y_sw_true, "k-", linewidth=2.5, label="Analytical (Vol.8)")
axes[1].plot(
    L_sw, nn_beam_pred(X_sw), "--", color="tab:blue", linewidth=2.2, label="PyTorch NN"
)
axes[1].plot(
    L_sw,
    rf_beam.predict(X_sw),
    ":",
    color="tab:orange",
    linewidth=2.2,
    label="RandomForest",
)
axes[1].set_xlabel("Beam Length L [m]")
axes[1].set_ylabel("delta_max [mm]")
axes[1].set_title("Beam Extrapolation: NN vs. RandomForest")
axes[1].grid(True)
axes[1].legend()

plt.tight_layout()
plt.show()

# %% [markdown]
# 内挿域（$L \le 15\ \mathrm{m}$）では PyTorch NN の滑らかな表現力のおかげで RandomForest よりも圧倒的に高い精度が出ています！
#
# 一方、外挿域（$L > 15\ \mathrm{m}$）では RandomForest のように定数にはならないものの、**$Tanh$ が飽和するため $L^4$ の急増を十分に追い切れず、大きく過小評価する** ことが分かります。

# %% [markdown]
# # 3. 実験2：Vol.10 Terzaghi 一次元圧密を NN で近似する
#
# 次に、2次元場 $u(z, t)$（$t \in [1, 365]\ \mathrm{days}$）を NN に学習させ、内挿時刻 $t = 100\ \mathrm{days}$ と外挿時刻 $t = 550\ \mathrm{days}$ を予測して可視化します。

# %%
H = 10.0
Hd = H / 2.0
cv = 1.0e-6
u0 = 100_000.0
SEC_PER_DAY = 86_400.0

z_g = np.linspace(0.0, H, 41)
t_g = np.linspace(1.0, 365.0, 50)
Zm, Tm = np.meshgrid(z_g, t_g, indexing="ij")
Um = terzaghi_pore_pressure(Zm, Tm * SEC_PER_DAY, u0, cv, Hd) / 1000.0

Xc = np.column_stack([Zm.ravel(), Tm.ravel()])
yc = Um.ravel()
Xc_tr, Xc_va, yc_tr, yc_va = train_test_split(Xc, yc, test_size=0.2, random_state=42)

_, nn_con_pred, _, _ = train_regressor_nn(
    Xc_tr, yc_tr, Xc_va, yc_va, epochs=250, lr=5e-3, hidden=64, depth=3
)
rf_con = RandomForestRegressor(n_estimators=150, max_depth=12, random_state=42).fit(
    Xc_tr, yc_tr
)

pred_nn_c = nn_con_pred(Xc_va)
pred_rf_c = rf_con.predict(Xc_va)
print(
    f"[圧密 内挿検証] PyTorch NN  : "
    f"RMSE={root_mean_squared_error(yc_va, pred_nn_c):.3f} kPa, "
    f"R2={r2_score(yc_va, pred_nn_c):.5f}"
)
print(
    f"[圧密 内挿検証] RandomForest: "
    f"RMSE={root_mean_squared_error(yc_va, pred_rf_c):.3f} kPa, "
    f"R2={r2_score(yc_va, pred_rf_c):.5f}"
)

fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
for ax, day, title in [
    (axes[0], 100.0, "Consolidation Interpolation (t = 100 d)"),
    (axes[1], 550.0, "Consolidation Extrapolation (t = 550 d > 365 d)"),
]:
    X_ev = np.column_stack([z_g, np.full_like(z_g, day)])
    u_true = terzaghi_pore_pressure(z_g, day * SEC_PER_DAY, u0, cv, Hd) / 1000.0
    ax.plot(u_true, z_g, "k-", linewidth=2.5, label="Analytical (Vol.10)")
    ax.plot(
        nn_con_pred(X_ev),
        z_g,
        "--",
        color="tab:blue",
        linewidth=2.2,
        label="PyTorch NN",
    )
    ax.plot(
        rf_con.predict(X_ev),
        z_g,
        ":",
        color="tab:orange",
        linewidth=2.2,
        label="RandomForest",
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
# 外挿側（右図 $t = 550\ \mathrm{days}$）では、PyTorch NN も排水境界条件 $u(0)=u(10)=0$ を厳密には守れず、さらに内部で負の過剰間隙水圧を出してしまったり、非物理的な形状になっています。

# %% [markdown]
# # 4. ML（決定木など）と DL（ニューラルネットワーク）の違いを整理する
#
# | 観点 | 古典的ML（RandomForest / GBDT） | ディープラーニング（PyTorch NN） |
# | --- | --- | --- |
# | 表形式データの扱い | 少ない調整で高精度・高速 | 入力標準化や学習率調整が必要 |
# | 出力の滑らかさ | 階段状（不連続・微分不可） | **滑らかで微分可能（C∞級も可能）** |
# | 外挿の振る舞い | 訓練端の値で水平（定数）になる | 活性化関数に沿って伸びるが物理法則は未保証 |
# | 物理法則（PDE）の組込 | 原則できない | **自動微分により損失関数へ直接組み込める（PINN）** |
#
# **「NN は入力に対して滑らかで微分可能である」** という一点こそが、古典的 ML にはない最大の武器であり、次からの **自動微分・PINN** へとつながる架け橋です！

# %% [markdown]
# # まとめ
#
# 今回は、Vol.8（梁）と Vol.10（圧密）のデータを PyTorch の NN で近似し、scikit-learn・解析解と比較しました。
#
# * 梁の内挿実験では滑らかな NN が決定木系より高い近似精度を示した一方、圧密実験では小規模エポック設定下で RandomForest の精度が上回り、手法と設定の重要性を確認しました
# * しかしデータ駆動だけの NN は、やはり外挿領域で境界条件違反や負の過剰間隙水圧などの物理破綻を起こします
# * NN の「入力に関して微分可能」という性質を使えば、出力の微係数が支配方程式を満たすように学習させられます
#
# 次回（Vol.17）は、いよいよ PINN の心臓部である **PyTorch の自動微分（Autograd）** を徹底的に分解して理解します。
#
# ---
#
# ## 参考
#
# * PyTorch Documentation: https://pytorch.org/docs/stable/
# * scikit-learn Documentation: https://scikit-learn.org/stable/
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
