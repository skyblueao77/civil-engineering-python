# ruff: noqa: E501, E402, E741
#
# このファイルは、PyTorch の自動微分（Autograd）と高階微分の仕組みを理解し、
# PINN（Physics-Informed Neural Network）への橋渡しを行う教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_17_autograd/qiita_doboku_17.py
#
# ※ 学習用の簡略モデルです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * Vol.15・16 で PyTorch の基本とニューラルネットワーク回帰を学んだ方
# * 「数値微分（有限差分）」と「自動微分（Autograd）」の違いを明確に理解したい方
# * PINN に不可欠な「NN 出力を入力座標 $x$ で 1階・2階・4階微分する方法」を身につけたい方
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_17_autograd/qiita_doboku_17.ipynb)
#
# # はじめに
#
# Vol.16 では、ニューラルネットワーク（NN）が滑らかな連続関数であることを確認しました。
#
# いよいよ次回の Vol.18 からは **PINN（Physics-Informed Neural Network）** に進みますが、そのためには **「NN の出力 $u_\theta(x)$ を、入力座標 $x$ で正確に微分する技術」** が欠かせません。
#
# 今回は PyTorch の **自動微分（Autograd）** を徹底的に分解して理解します。

# %% [markdown]
# # 1. 微分には3つのアプローチがある
#
# プログラムで微分を求める方法には大きく 3 種類あります。
#
# 1. **数式微分（Symbolic Differentiation）**: 人間の手計算や SymPy のように数式を変形する（複雑な NN では式が爆発する）
# 2. **数値微分（Numerical Differentiation）**: $\frac{f(x+h)-f(x-h)}{2h}$ のように微小幅 $h$ で近似する（丸め誤差・打ち切り誤差が乗り、4階微分では破綻しやすい）
# 3. **自動微分（Automatic Differentiation）**: プログラム内の足し算・掛け算・`sin`・`tanh` などの基本演算の連なり（**計算グラフ**）に連鎖律（Chain Rule）を自動適用し、**機械精度で厳密な微分値** を得る
#
# PyTorch の `Autograd` はこの「3. 自動微分」そのものです。

# %% [markdown]
# # 2. 計算グラフ（Computational Graph）と `.backward()` vs `autograd.grad()`
#
# 通常の NN 学習では `loss.backward()` を使いますが、PINN では **微分値そのもの（例：$u_x, u_{xx}$）をさらに損失関数の中に入れて再微分する** 必要があります。
#
# そのため PINN では `.backward()` ではなく、微分結果を新しいテンソルとして返してくれる **`torch.autograd.grad()`** と **`create_graph=True`** を使います。

# %%
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn

torch.manual_seed(42)


def grad_1d(outputs, inputs):
    """スカラー出力バッチ outputs (N, 1) を入力 inputs (N, 1) で1階微分する。"""
    return torch.autograd.grad(
        outputs=outputs,
        inputs=inputs,
        grad_outputs=torch.ones_like(outputs),
        create_graph=True,
        retain_graph=True,
    )[0]


# 簡単な関数 f(x) = x^4 - 2*x^3 + x （Vol.8 の単純梁のたわみと同じ多項式形！）で確認
x = torch.linspace(0.0, 1.0, 101, requires_grad=True).reshape(-1, 1)
y = x**4 - 2.0 * x**3 + x

dy_dx = grad_1d(y, x)  # 解析値: 4x^3 - 6x^2 + 1
d2y_dx2 = grad_1d(dy_dx, x)  # 解析値: 12x^2 - 12x
d3y_dx3 = grad_1d(d2y_dx2, x)  # 解析値: 24x - 12
d4y_dx4 = grad_1d(d3y_dx3, x)  # 解析値: 24

# 解析解との最大誤差を確認
x_np = x.detach().numpy()
print(
    "1階微分の最大誤差:",
    np.max(np.abs(dy_dx.detach().numpy() - (4 * x_np**3 - 6 * x_np**2 + 1))),
)
print(
    "2階微分の最大誤差:",
    np.max(np.abs(d2y_dx2.detach().numpy() - (12 * x_np**2 - 12 * x_np))),
)
print("3階微分の最大誤差:", np.max(np.abs(d3y_dx3.detach().numpy() - (24 * x_np - 12))))
print("4階微分の最大誤差:", np.max(np.abs(d4y_dx4.detach().numpy() - 24.0)))

# %% [markdown]
# 4階微分まで行っても誤差が $10^{-6}$ レベル（`float32` の機械精度限界）で完全に一致しています！
#
# ※ なぜ `grad_outputs=torch.ones_like(outputs)` を渡すのでしょうか？ `outputs` が長さ $N$ のベクトル $(y_1, \dots, y_N)$ のとき、`autograd.grad` はヤコビ行列とベクトルの積 $v^T J$ を計算します。$v = (1, \dots, 1)$ を渡すと、各要素が独立な $\sum_i \frac{\partial y_i}{\partial x_k} = \frac{d y_k}{d x_k}$ となり、$N$ 点分の微分が一括で返ります。

# %% [markdown]
# # 3. ニューラルネットワークの出力を $x$ で微分し、解析解と比較する
#
# 次に、ニューラルネットワーク $w_\theta(\xi)$ に無次元化された単純支持梁のたわみ形状
#
# $$\tilde{w}(\xi) = \frac{1}{24}\left(\xi^4 - 2\xi^3 + \xi\right), \qquad \xi \in [0, 1]$$
#
# を学習させ、その学習済み NN を $x$（$\xi$）で 1階〜4階まで自動微分してみましょう！
#
# 構造力学（Euler-Bernoulli梁理論）では、たわみの高階微分がそのまま力学量に対応しています。
#
# * $\tilde{w}(\xi)$：たわみ
# * $\tilde{w}'(\xi)$：たわみ角 $\theta$
# * $-\tilde{w}''(\xi)$：曲げモーメント $\tilde{M}(\xi)$
# * $-\tilde{w}'''(\xi)$：せん断力 $\tilde{V}(\xi)$
# * $\tilde{w}''''(\xi) = 1$：等分布荷重（**支配方程式そのもの！**）


# %%
def train_beam_shape_nn(activation_cls, epochs=500):
    """無次元たわみ形状 w_tilde(xi) を教師あり学習する（活性化関数の比較用）。"""
    torch.manual_seed(42)
    net = nn.Sequential(
        nn.Linear(1, 32),
        activation_cls(),
        nn.Linear(32, 32),
        activation_cls(),
        nn.Linear(32, 1),
    )
    xi_tr = torch.linspace(0.0, 1.0, 101).reshape(-1, 1)
    w_tr = (xi_tr**4 - 2.0 * xi_tr**3 + xi_tr) / 24.0

    opt = torch.optim.Adam(net.parameters(), lr=1e-2)
    for _ in range(epochs):
        opt.zero_grad()
        loss = torch.mean((net(xi_tr) - w_tr) ** 2)
        loss.backward()
        opt.step()
    return net


net_tanh = train_beam_shape_nn(nn.Tanh, epochs=800)
net_relu = train_beam_shape_nn(nn.ReLU, epochs=800)

# テスト点で 1階〜4階微分を計算
xi_eval = torch.linspace(0.05, 0.95, 101, requires_grad=True).reshape(-1, 1)

w_tanh = net_tanh(xi_eval)
dw_tanh = grad_1d(w_tanh, xi_eval)
d2w_tanh = grad_1d(dw_tanh, xi_eval)
d3w_tanh = grad_1d(d2w_tanh, xi_eval)
d4w_tanh = grad_1d(d3w_tanh, xi_eval)

w_relu = net_relu(xi_eval)
dw_relu = grad_1d(w_relu, xi_eval)
d2w_relu = grad_1d(dw_relu, xi_eval)

# 解析的微分値
xi_np = xi_eval.detach().numpy()
w_ex = (xi_np**4 - 2.0 * xi_np**3 + xi_np) / 24.0
dw_ex = (4.0 * xi_np**3 - 6.0 * xi_np**2 + 1.0) / 24.0
d2w_ex = (12.0 * xi_np**2 - 12.0 * xi_np) / 24.0
d3w_ex = (24.0 * xi_np - 12.0) / 24.0

fig, axes = plt.subplots(2, 2, figsize=(11.5, 8))

axes[0, 0].plot(xi_np, w_ex, "k-", lw=2.5, label="Exact")
axes[0, 0].plot(xi_np, w_tanh.detach().numpy(), "--", label="Tanh NN")
axes[0, 0].plot(xi_np, w_relu.detach().numpy(), ":", label="ReLU NN")
axes[0, 0].set_title("0th Derivative: Deflection w(xi)")
axes[0, 0].legend()

axes[0, 1].plot(xi_np, dw_ex, "k-", lw=2.5, label="Exact")
axes[0, 1].plot(xi_np, dw_tanh.detach().numpy(), "--", label="Tanh NN")
axes[0, 1].plot(xi_np, dw_relu.detach().numpy(), ":", label="ReLU NN")
axes[0, 1].set_title("1st Derivative: Slope w'(xi)")
axes[0, 1].legend()

axes[1, 0].plot(xi_np, d2w_ex, "k-", lw=2.5, label="Exact (-Moment)")
axes[1, 0].plot(xi_np, d2w_tanh.detach().numpy(), "--", label="Tanh NN")
axes[1, 0].plot(xi_np, d2w_relu.detach().numpy(), ":", label="ReLU NN (Always 0!)")
axes[1, 0].set_title("2nd Derivative: Curvature w''(xi)")
axes[1, 0].legend()

axes[1, 1].plot(xi_np, d3w_ex, "k-", lw=2.5, label="Exact (-Shear)")
axes[1, 1].plot(xi_np, d3w_tanh.detach().numpy(), "--", label="Tanh NN")
axes[1, 1].set_title("3rd Derivative: w'''(xi)")
axes[1, 1].legend()

for ax in axes.flat:
    ax.set_xlabel("xi [-]")
    ax.grid(True)

plt.tight_layout()
plt.show()

# %% [markdown]
# **この図に、PINN 設計の最重要ポイントが凝縮されています！**
#
# 1. **`ReLU` の 2階微分は常に 0**：`ReLU` は区分線形関数なので、関数値（0階）はある程度フィットしても、**2階微分をとった瞬間にすべて 0 になり**、曲げモーメントや拡散方程式（2階PDE）・梁方程式（4階ODE）の物理残差が計算不能になります。そのため PINN では **`Tanh` や `SiLU` などの滑らかな活性化関数が必須** です。
# 2. **データだけで学習した `Tanh` NN の限界**：0階・1階・2階まではそこそこ合いますが、**3階微分（右下図）になると波打ち誤差が大きく増幅** しています。データだけを最小化しても、高階微分が支配方程式と一致する保証はないからです。
#
# 逆に言えば、**「最初から損失関数に $\tilde{w}''''(\xi) - 1 = 0$ という支配方程式を入れて学習させれば、高階微分まで物理的に正確になるのではないか？」** — これこそが次回学ぶ **PINN** の発想です！

# %% [markdown]
# # 4. （コラム）PyTorch 2.x 系の関数型自動微分 `torch.func`
#
# 最新の PyTorch 2.x 系では、`torch.autograd.grad` に加えて JAX 風の関数型微分 API **`torch.func.grad` / `torch.func.vmap`** も標準搭載されています。
#
# 学習目的の PINN では計算グラフとの親和性が高い `torch.autograd.grad(..., create_graph=True)` が現在でも王道ですが、サンプル単位の微分を高速にベクトル化したい場合は `torch.func` も強力です。簡単な動作例を確認しておきましょう。

# %%
from torch.func import grad, vmap


def scalar_func(x_scalar):
    return torch.sin(np.pi * x_scalar)


df_func = vmap(grad(scalar_func))
d2f_func = vmap(grad(grad(scalar_func)))

xs = torch.linspace(0.0, 1.0, 5)
print("torch.func 1階微分:", df_func(xs).numpy().round(4))
print("解析値 pi*cos(pi*x):", (np.pi * np.cos(np.pi * xs.numpy())).round(4))
print("torch.func 2階微分:", d2f_func(xs).numpy().round(4))

# %% [markdown]
# # まとめ
#
# 今回は、PINN の心臓部である **PyTorch の自動微分（Autograd）** を学びました。
#
# * `torch.autograd.grad(..., create_graph=True)` を使うことで、1階〜4階の高階微分が機械精度で計算できることを確認しました
# * `ReLU` は 2 階微分がゼロになるため、微分方程式を扱う PINN には `Tanh` などの滑らかな活性化関数が必須であることを実験で確かめました
# * 通常のデータ学習だけでは高階微分に誤差が乗りやすく、高階微分を損失関数に直接組み込む **PINN** への道筋が見えました
#
# 次回（Vol.18）は、いよいよ **Physics-Informed Neural Network（PINN）入門** に入ります！
#
# ---
#
# ## 参考
#
# * PyTorch Autograd Mechanics: https://pytorch.org/docs/stable/notes/autograd.html
# * PyTorch `torch.func`: https://pytorch.org/docs/stable/func.html
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
