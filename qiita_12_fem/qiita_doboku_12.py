# ruff: noqa: E501, E402, E741
#
# このファイルは、1次元弾性棒（自重＋先端荷重）を題材として
# 有限要素法（FEM）の仕組みを NumPy で一から実装し、理論解と比較する教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_12_fem/qiita_doboku_12.py
#
# ※ 学習用の簡略モデルです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * Vol.9（2次元トラス解析）を読み、有限要素法の理論的背景をさらに深く理解したい方
# * 「形状関数」「弱形式」「要素剛性行列」がなぜあの形になるのかをコードで納得したい方
# * メッシュ分割数を増やすと解がどのように理論解に近づくか（収束性）を確認したい方
# :::
# :::note warn
# **この記事を読む前に**
#
# * 本記事は筆者個人の学習記録であり、所属する大学や特定の団体の公式見解ではありません。
# * 本記事の内容には十分注意を払っていますが、正確性や完全性を保証するものではありません。
# * 本記事を参考にする場合は、必ずご自身でも教科書、設計基準、最新の公式資料等をご確認ください。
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_12_fem/qiita_doboku_12.ipynb)
#
# # はじめに
#
# Vol.9 では、2次元三角形トラスの各部材を「要素剛性行列」で表し、全体剛性行列 $\mathbf{K}\mathbf{u} = \mathbf{f}$ を組み立てて解きました。
#
# 今回は一歩立ち止まり、**「なぜ要素剛性行列はあの形になるのか？」** を連続体の微分方程式から出発して理解します。
#
# トラスでは節点にしか荷重がかかりませんでしたが、実際の土木構造物では **自重・土圧・水圧のように連続的に分布した荷重** が働きます。有限要素法（FEM）を使うと、このような連続体の微分方程式もシステマティックに離散化して解くことができます。

# %% [markdown]
# # 1. 今回扱う1次元問題と解析解
#
# 長さ $L = 10.0\ \mathrm{m}$、断面積 $A$、ヤング係数 $E$ の一様な棒（鉛直杭や柱の軸圧縮・引張モデル）を考えます。
#
# * 上端（$x = 0$）は固定：$u(0) = 0$
# * 全長に一様な分布軸力 $b\ [\mathrm{N/m}]$（自重 $\gamma A$ に相当）が下向き（+$x$方向）に作用
# * 下端（$x = L$）に集中荷重 $P\ [\mathrm{N}]$ が作用
#
# ```text
# ═══════ x = 0 (u = 0 固定)
#   │ ↓ b [N/m]（分布軸力・自重）
#   │ ↓
#   │ ↓
#   ▼ x = L (先端荷重 P [N])
# ```
#
# 力のつり合いから得られる支配微分方程式（**強形式: Strong Form**）は次の通りです。
#
# $$-\frac{d}{dx}\left(EA \frac{du}{dx}\right) = b, \qquad u(0) = 0, \qquad EA\frac{du}{dx}(L) = P$$
#
# この問題は手で積分して **解析解（厳密解）** を求めることができます。
#
# $$u_{\text{exact}}(x) = \frac{1}{EA}\left( (bL + P)x - \frac{b}{2}x^2 \right), \qquad N_{\text{exact}}(x) = EA\frac{du_{\text{exact}}}{dx} = b(L - x) + P$$
#
# 変位 $u(x)$ が **2次曲線**、軸力 $N(x)$ が **1次直線** になるのがポイントです。線形（1次）要素の FEM でこの2次曲線をどれだけよく近似できるかを検証します！

# %% [markdown]
# # 2. 弱形式と形状関数（なぜFEMは1階微分だけで済むのか）
#
# 有限要素法では、強形式にテスト関数 $v(x)$（$v(0)=0$）を掛けて区間 $[0, L]$ で積分し、部分積分を行うことで **弱形式（Weak Form）** を導きます。
#
# $$\int_0^L EA \frac{du}{dx}\frac{dv}{dx}\,dx = \int_0^L b\,v(x)\,dx + P\,v(L)$$
#
# 強形式では2階微分 $\frac{d^2 u}{dx^2}$ が必要でしたが、弱形式では **1階微分だけ** になります。そのため、要素内部で変位を直線で補間する **1次（線形）形状関数** がそのまま使えます！
#
# 節点 $x_i$ と $x_j$ を結ぶ長さ $L_e = x_j - x_i$ の要素上で、局所座標 $\xi = \frac{x - x_i}{L_e} \in [0, 1]$ を導入すると、形状関数は次の2本になります。
#
# $$N_1(\xi) = 1 - \xi, \qquad N_2(\xi) = \xi$$
#
# これを弱形式に代入すると、要素剛性行列 $\mathbf{k}^{(e)}$ と等価節点荷重ベクトル $\mathbf{f}^{(e)}$ が自動的に得られます。
#
# $$\mathbf{k}^{(e)} = \int_0^{L_e} EA \begin{bmatrix} N_1' \\ N_2' \end{bmatrix} \begin{bmatrix} N_1' & N_2' \end{bmatrix} dx = \frac{EA}{L_e} \begin{bmatrix} 1 & -1 \\ -1 & 1 \end{bmatrix}$$
#
# $$\mathbf{f}^{(e)} = \int_0^{L_e} b \begin{bmatrix} N_1 \\ N_2 \end{bmatrix} dx = \frac{b L_e}{2} \begin{bmatrix} 1 \\ 1 \end{bmatrix}$$
#
# 分布荷重 $b$ が各要素の両端節点に半分ずつ（$\frac{b L_e}{2}$）振り分けられることが数式から自然に導かれます。

# %%
import matplotlib.pyplot as plt
import numpy as np


def shape_functions(xi):
    """1次元2節点線形要素の形状関数 N1, N2 を返す（xi in [0, 1]）。"""
    xi_arr = np.asarray(xi, dtype=float)
    n1 = 1.0 - xi_arr
    n2 = xi_arr
    return n1, n2


# 形状関数を可視化して確認（N1(0)=1, N1(1)=0, N1+N2=1 の性質を確認）
xi_plot = np.linspace(0.0, 1.0, 100)
n1_plot, n2_plot = shape_functions(xi_plot)

fig, ax = plt.subplots(figsize=(7, 3.5))
ax.plot(xi_plot, n1_plot, label="N1(xi) = 1 - xi", linewidth=2.2)
ax.plot(xi_plot, n2_plot, label="N2(xi) = xi", linewidth=2.2)
ax.plot(xi_plot, n1_plot + n2_plot, "k--", alpha=0.5, label="N1 + N2 = 1")
ax.set_xlabel("Local coordinate xi [-]")
ax.set_ylabel("Shape function N [-]")
ax.set_title("1D Linear Shape Functions")
ax.grid(True)
ax.legend()
plt.tight_layout()
plt.show()

# %% [markdown]
# # 3. NumPyで1次元FEMソルバーを実装する
#
# 要素数 $N_e$ を引数で変えられる汎用的な 1D FEM ソルバーを実装します。全体の組み立て手順は **Vol.9（トラス解析）と完全に同じ流れ** です。
#
# 1. 節点座標 `x_nodes` と要素接続 `elements` を作る
# 2. 各要素の $2\times 2$ 要素剛性行列 $\mathbf{k}^{(e)}$ と等価節点荷重 $\mathbf{f}^{(e)}$ を計算する
# 3. `np.ix_()` で全体剛性行列 $\mathbf{K}$ と全体荷重ベクトル $\mathbf{f}$ へ加算（Assembly）する
# 4. 先端集中荷重 $P$ を最終節点へ加え、固定節点 $u_0 = 0$ を除いた連立方程式を `np.linalg.solve()` で解く


# %%
def bar_analytical_solution(x, L, E, A, b, P):
    """自重（分布軸力 b）+ 先端荷重 P を受ける1次元弾性棒の理論解を返す。"""
    x_arr = np.asarray(x, dtype=float)
    u = ((b * L + P) * x_arr - 0.5 * b * x_arr**2) / (E * A)
    axial_force = b * (L - x_arr) + P
    return u, axial_force


def solve_1d_bar_fem(L, E, A, b, P, n_elements):
    """1次元線形要素 FEM で棒の軸方向変位と要素軸力を求める。"""
    x_nodes = np.linspace(0.0, L, n_elements + 1)
    n_nodes = len(x_nodes)

    K = np.zeros((n_nodes, n_nodes), dtype=float)
    f = np.zeros(n_nodes, dtype=float)

    for e in range(n_elements):
        i, j = e, e + 1
        Le = x_nodes[j] - x_nodes[i]

        # 要素剛性行列 (2x2) と分布荷重の等価節点荷重ベクトル (2,)
        k_e = (E * A / Le) * np.array([[1.0, -1.0], [-1.0, 1.0]])
        f_e = (b * Le / 2.0) * np.array([1.0, 1.0])

        dofs = [i, j]
        K[np.ix_(dofs, dofs)] += k_e
        f[dofs] += f_e

    # 自然境界条件（先端 x=L での集中荷重 P）を追加
    f[-1] += P

    # 基本境界条件（x=0 で u_0 = 0）を適用して求解
    free_dofs = np.arange(1, n_nodes)
    u = np.zeros(n_nodes, dtype=float)
    u[free_dofs] = np.linalg.solve(K[np.ix_(free_dofs, free_dofs)], f[free_dofs])

    # 支点反力と各要素の一定軸力 N_e = (EA/Le) * (u_j - u_i)
    reaction_0 = (K @ u - f)[0]
    element_centers = 0.5 * (x_nodes[:-1] + x_nodes[1:])
    element_forces = np.array(
        [
            (E * A / (x_nodes[e + 1] - x_nodes[e])) * (u[e + 1] - u[e])
            for e in range(n_elements)
        ]
    )

    return x_nodes, u, reaction_0, element_centers, element_forces


# パラメータ設定（コンクリート杭・柱をイメージした例）
L = 10.0  # 長さ [m]
E = 30e9  # ヤング係数 [Pa] (= 30 GPa)
A = 0.5  # 断面積 [m^2]
rho_g = 24_000.0  # 単位体積重量 [N/m^3]
b = rho_g * A  # 分布軸力（自重）[N/m] (= 12 kN/m)
P = 100_000.0  # 先端荷重 [N] (= 100 kN)

x_nodes, u_fem, r0, x_elem, N_elem = solve_1d_bar_fem(L, E, A, b, P, n_elements=5)
u_exact_nodes, _ = bar_analytical_solution(x_nodes, L, E, A, b, P)

print(
    f"支点反力 R0 = {r0 / 1000.0:.3f} kN "
    f"(理論値 -(bL+P) = {-(b * L + P) / 1000.0:.3f} kN)"
)
print(
    f"先端変位 u(L) = {u_fem[-1] * 1000.0:.6f} mm "
    f"(理論値 = {u_exact_nodes[-1] * 1000.0:.6f} mm)"
)

# %% [markdown]
# 驚くべきことに、たった 5 要素の線形 FEM でも、**節点上の変位 $u$ と支点反力 $R_0$ は理論値と小数点以下まで完全に一致** しています！（1次元ポアソン型問題の線形要素では、節点値が厳密解に一致する性質＝superconvergence があります。）
#
# 一方で、**要素内部の変位（折れ線近似）と微分量である軸力（階段状の一定値）** には要素分割数に応じた近似誤差が現れます。メッシュ分割数 $N_e = 2, 5, 20$ を変えて可視化してみましょう。

# %%
x_dense = np.linspace(0.0, L, 401)
u_dense_exact, N_dense_exact = bar_analytical_solution(x_dense, L, E, A, b, P)

fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))

# 左図：変位分布の比較
axes[0].plot(x_dense, u_dense_exact * 1000.0, "k-", linewidth=2.5, label="Analytical")
for ne, style in [(2, "o--"), (5, "s:"), (20, "-.")]:
    xn, un, _, _, _ = solve_1d_bar_fem(L, E, A, b, P, n_elements=ne)
    axes[0].plot(
        xn, un * 1000.0, style, linewidth=1.8, markersize=5, label=f"FEM (Ne={ne})"
    )
axes[0].set_xlabel("Position x [m]")
axes[0].set_ylabel("Axial Displacement u [mm]")
axes[0].set_title("Displacement: FEM vs. Analytical")
axes[0].grid(True)
axes[0].legend()

# 右図：軸力分布の比較（線形要素では要素ごとに定数になる）
axes[1].plot(x_dense, N_dense_exact / 1000.0, "k-", linewidth=2.5, label="Analytical")
for ne, color in [(2, "tab:blue"), (5, "tab:orange"), (20, "tab:green")]:
    xn, _, _, _, N_e = solve_1d_bar_fem(L, E, A, b, P, n_elements=ne)
    # 階段プロット用座標を作成
    x_step = np.repeat(xn, 2)[1:-1]
    N_step = np.repeat(N_e, 2) / 1000.0
    axes[1].plot(x_step, N_step, linewidth=1.8, color=color, label=f"FEM (Ne={ne})")

axes[1].set_xlabel("Position x [m]")
axes[1].set_ylabel("Axial Force N [kN]")
axes[1].set_title("Axial Force (Piecewise Constant in Linear FEM)")
axes[1].grid(True)
axes[1].legend()

plt.tight_layout()
plt.show()

# %% [markdown]
# 左図（変位）は 2 要素でも節点が厳密解の上に乗っていますが、右図（軸力＝変位の微分）は 2 要素だと粗い階段状になり、$N_e = 5 \to 20$ とメッシュを細かくする（**$h$-refinement**）につれて厳密な直線に収束していく様子が一目で分かります。

# %% [markdown]
# # 4. Vol.9（トラス解析）との関係を整理する
#
# Vol.9 で扱った 2 次元トラス要素と今回の 1 次元棒要素は、実はまったく同じ数学的構造を持っています。
#
# | 比較項目 | Vol.12（1次元棒要素 FEM） | Vol.9（2次元トラス要素 FEM） |
# | --- | --- | --- |
# | 自由度/節点 | 1方向（$u_x$ のみ） | 2方向（$u_x, u_y$） |
# | 局所要素剛性行列 | $\frac{EA}{L_e}\begin{bmatrix}1 & -1 \\ -1 & 1\end{bmatrix}$ | $\mathbf{T}^T \left(\frac{EA}{L_e}\begin{bmatrix}1 & -1 \\ -1 & 1\end{bmatrix}\right) \mathbf{T}$ |
# | 荷重の与え方 | 分布荷重を形状関数で積分 $\mathbf{f}^{(e)}$ | 節点集中荷重 $\mathbf{f}$ |
# | 境界条件の処理 | `free_dofs` を取り出して `np.linalg.solve` | 同じ（`free_dofs` を取り出して求解） |
#
# つまり、**Vol.9 の 4×4 トラス要素剛性行列は、今回の 1次元線形形状関数から導かれた 2×2 剛性行列を方向余弦 $(c, s)$ で 2次元空間へ座標変換したもの** にほかなりません。
#
# さらに、今後の **PINN（Physics-Informed Neural Network）** を学ぶ上での重要な視点も押さえておきましょう。
#
# * **FEM（弱形式）**: 領域を要素に分割して積分し、連立一次方程式 $\mathbf{K}\mathbf{u}=\mathbf{f}$ を解く
# * **PINN（強形式・メッシュフリー）**: 要素分割を行わず、ニューラルネットワークの自動微分を使って強形式の微分方程式 $-EA u''(x) - b = 0$ の残差を直接最小化する

# %% [markdown]
# # まとめ
#
# 今回は、1次元弾性棒（自重＋先端荷重）を題材に **有限要素法（FEM）** の本質を実装・検証しました。
#
# * 強形式 → 弱形式 → 1次元線形形状関数 $N_1, N_2$ を経て要素剛性行列 $\mathbf{k}^{(e)}$ と等価節点荷重 $\mathbf{f}^{(e)}$ が導かれる流れを確認しました
# * NumPy でメッシュ分割数 $N_e$ を変えられる FEM ソルバーを実装し、変位の節点一致と軸力（微分量）のメッシュ収束性を可視化しました
# * Vol.9 の 2 次元トラス FEM が、1次元棒要素の座標変換版であることを整理しました
#
# ここまで（Vol.8〜12）で、**解析解・有限差分法（FDM）・有限要素法（FEM）** という「物理法則ベースの計算手法」を一通り体験しました。
#
# 次回（Vol.13）からは視点を変え、**scikit-learn による機械学習（データ駆動型アプローチ）** に進みます！
#
# ---
#
# ## 参考
#
# * 菊池昇（著）『有限要素法概説』サイエンス社
# * 﨑元達郎（著）『構造力学［第2版・新装補訂版］上 静定編』森北出版、2025年12月
# * NumPy Documentation: https://numpy.org/doc/
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
