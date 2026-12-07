# ruff: noqa: E501, E402, E741
#
# このファイルは、PyTorch を用いたニューラルネットワーク回帰の基礎を
# 土木分野の材料データを通して学ぶ教材です。
#
# 実行方法（プロジェクトルートで実行）:
#   uv sync
#   uv run python qiita_15_pytorch/qiita_doboku_15.py
#
# ※ 学習用の簡略モデル・合成データです。実務上の設計・安全性の判断には使用しないでください。

# %% [markdown]
# :::note info
# **この記事の対象者**
#
# * NumPy や scikit-learn の基礎（Vol.5・Vol.13）を理解している方
# * PyTorch の `Tensor`・`DataLoader`・`nn.Module`・学習ループを一から学びたい方
# * 将来的に PINN（物理法則を組み込んだニューラルネットワーク）へ進むための土台を作りたい方
# :::
# :::note warn
# **この記事を読む前に**
#
# * 本記事は筆者個人の学習記録であり、所属する大学や特定の団体の公式見解ではありません。
# * 本記事の内容には十分注意を払っていますが、正確性や完全性を保証するものではありません。
# * 本記事で扱うデータとモデルは学習目的のサンプルです。実務上の設計・品質判定には使用しないでください。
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
# [Open In Colab](https://colab.research.google.com/github/skyblueao77/civil-engineering-python/blob/main/qiita_15_pytorch/qiita_doboku_15.ipynb)
#
# # はじめに
#
# Vol.13・14 では scikit-learn を使って機械学習モデルを動かしました。
#
# 今回からは **PyTorch（パイトーチ）** によるディープラーニング（ニューラルネットワーク）に入ります。
#
# なぜ scikit-learn だけでなく PyTorch を学ぶのでしょうか？ 理由は 2 つあります。
#
# 1. **ネットワーク構造や損失関数を自由に設計できる**（標準的な回帰モデルでは書けない複雑な構造を組める）
# 2. **自動微分（Autograd）を持っている**（後々、微分方程式の残差をそのまま損失関数にする **PINN** の心臓部になります）

# %% [markdown]
# # 1. PyTorch の `Tensor`・デバイス・再現性
#
# PyTorch で扱う多次元配列は **`Tensor`（テンソル）** と呼ばれます。NumPy の `ndarray` とよく似ていますが、**GPU 計算** と **自動微分** に対応している点が決定的に異なります。
#
# 学習・実験の再現性を保つため、最初に乱数シード（`torch.manual_seed`）を固定します。また、現代の PyTorch では `cuda`（NVIDIA GPU）・`mps`（Apple Silicon）・`cpu` を共通のコードで切り替えられます。

# %%
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

# 再現性のためのシード固定
torch.manual_seed(42)

# 利用可能なデバイスを自動選択（Google Colab の GPU でもそのまま高速動作）
if torch.cuda.is_available():
    device = torch.device("cuda")
elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
    device = torch.device("mps")
else:
    device = torch.device("cpu")

print(f"PyTorch version: {torch.__version__}, device: {device}")

# NumPy配列と Tensor の相互変換
arr = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32)
t = torch.from_numpy(arr)
print("Tensor shape:", t.shape, "dtype:", t.dtype)

# %% [markdown]
# ※ ディープラーニングでは計算効率のため **`torch.float32`**（単精度浮動小数点）がよく使われますが、科学技術計算で高精度な高階微分を行う場合は `torch.float64` を使うこともあります。

# %% [markdown]
# # 2. 土木データの準備と `Dataset` / `DataLoader`
#
# ここでは Vol.13 と同様、水セメント比 $W/C$ と材齢 $t_{\text{age}}$ からコンクリート圧縮強度 $f'_c$ を予測する回帰タスクを考えます。
#
# ニューラルネットワークでは **入力と出力を標準化（平均0・標準偏差1）すること** が学習安定化のカギになります。さらに `TensorDataset` と `DataLoader` を使うことで、データを小さな塊（**ミニバッチ**）に分けて順番をシャッフルしながら学習できます。


# %%
def create_concrete_tensors(n_samples=320, seed=42):
    rng = np.random.default_rng(seed)
    wc = rng.uniform(0.35, 0.65, size=n_samples)
    age = rng.choice([7.0, 14.0, 28.0, 56.0, 91.0], size=n_samples)
    strength = (
        95.0 * np.exp(-2.3 * wc)
        + 6.5 * np.log1p(age)
        + rng.normal(0.0, 1.5, size=n_samples)
    )
    X_np = np.column_stack([wc, np.log1p(age)]).astype(np.float32)
    y_np = strength.reshape(-1, 1).astype(np.float32)
    return X_np, y_np


X_np, y_np = create_concrete_tensors()

# 訓練(80%)と検証(20%)へ分割
n_train = int(0.8 * len(X_np))
X_tr_raw, X_val_raw = X_np[:n_train], X_np[n_train:]
y_tr_raw, y_val_raw = y_np[:n_train], y_np[n_train:]

# 訓練データの統計量のみで標準化（データリーク防止）
X_mean, X_std = X_tr_raw.mean(axis=0), X_tr_raw.std(axis=0)
y_mean, y_std = y_tr_raw.mean(axis=0), y_tr_raw.std(axis=0)

X_tr = torch.tensor((X_tr_raw - X_mean) / X_std, dtype=torch.float32)
y_tr = torch.tensor((y_tr_raw - y_mean) / y_std, dtype=torch.float32)
X_val = torch.tensor((X_val_raw - X_mean) / X_std, dtype=torch.float32)
y_val = torch.tensor((y_val_raw - y_mean) / y_std, dtype=torch.float32)

train_loader = DataLoader(TensorDataset(X_tr, y_tr), batch_size=32, shuffle=True)
print(f"訓練バッチ数: {len(train_loader)} (バッチサイズ 32)")

# %% [markdown]
# # 3. `nn.Module` と活性化関数（ReLU vs Tanh / SiLU）
#
# ニューラルネットワークは `nn.Module` を継承して定義します。
#
# ここで **活性化関数** の選び方に注目してください。
#
# * **`ReLU` ($\max(0, x)$)**: 画像認識などで定番ですが、折れ線なので **2階微分が 0 になる** という性質があります
# * **`Tanh` / `SiLU`**: 滑らかな曲線（無限回微分可能）であり、連続体の物理現象や後述の **PINN（2階・4階微分を使う物理モデル）** では `Tanh` や `SiLU` が必須になります
#
# 今回は滑らかな近似が得られる `Tanh` を使った多層パーセプトロン（MLP）を組み立てます。


# %%
class CivilMLP(nn.Module):
    """土木データ回帰向けのシンプルな多層パーセプトロン (MLP)。"""

    def __init__(self, in_features=2, hidden_features=32, out_features=1):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, hidden_features),
            nn.Tanh(),
            nn.Linear(hidden_features, hidden_features),
            nn.Tanh(),
            nn.Linear(hidden_features, out_features),
        )

    def forward(self, x):
        return self.net(x)


model = CivilMLP(in_features=2, hidden_features=32, out_features=1).to(device)
print(model)

# 活性化関数の違いを可視化
z_act = torch.linspace(-4.0, 4.0, 200)
fig, ax = plt.subplots(figsize=(7, 3.5))
ax.plot(
    z_act.numpy(),
    torch.relu(z_act).numpy(),
    label="ReLU (piecewise linear)",
    linewidth=2,
)
ax.plot(z_act.numpy(), torch.tanh(z_act).numpy(), label="Tanh (smooth)", linewidth=2)
ax.plot(
    z_act.numpy(),
    torch.nn.functional.silu(z_act).numpy(),
    label="SiLU (smooth)",
    linewidth=2,
)
ax.set_xlabel("Input z")
ax.set_ylabel("Activation(z)")
ax.set_title("Activation Functions: ReLU vs. Tanh vs. SiLU")
ax.grid(True)
ax.legend()
plt.tight_layout()
plt.show()

# %% [markdown]
# # 4. 損失関数・最適化手法・学習ループ
#
# PyTorch の学習ループは次の 5 ステップで回します。
#
# 1. `optimizer.zero_grad()`: 前回の勾配をリセットする（忘れると勾配が足し算されてしまう！）
# 2. `pred = model(xb)`: 順伝播で予測値を計算する
# 3. `loss = criterion(pred, yb)`: 損失（誤差）を計算する
# 4. `loss.backward()`: 誤差逆伝播で各重みの勾配を計算する
# 5. `optimizer.step()`: 最適化アルゴリズム（今回は `AdamW`）で重みを更新する
#
# 検証時には `model.eval()` と `with torch.no_grad():` を付けて不要な勾配計算をオフにします。

# %%
criterion = nn.MSELoss()
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-2, weight_decay=1e-4)

epochs = 120
train_losses, val_losses = [], []

X_val_dev = X_val.to(device)
y_val_dev = y_val.to(device)

for epoch in range(epochs):
    model.train()
    batch_loss = 0.0
    for xb, yb in train_loader:
        xb, yb = xb.to(device), yb.to(device)
        optimizer.zero_grad()
        pred = model(xb)
        loss = criterion(pred, yb)
        loss.backward()
        optimizer.step()
        batch_loss += loss.item() * len(xb)
    train_losses.append(batch_loss / len(X_tr))

    model.eval()
    with torch.no_grad():
        val_pred = model(X_val_dev)
        val_loss = criterion(val_pred, y_val_dev).item()
    val_losses.append(val_loss)

# 元のスケール [MPa] に戻して RMSE・MAE を計算
model.eval()
with torch.no_grad():
    pred_val_mpa = model(X_val_dev).cpu().numpy() * y_std + y_mean

rmse_mpa = float(np.sqrt(np.mean((pred_val_mpa - y_val_raw) ** 2)))
mae_mpa = float(np.mean(np.abs(pred_val_mpa - y_val_raw)))
print(f"検証データ精度: MAE = {mae_mpa:.3f} MPa, RMSE = {rmse_mpa:.3f} MPa")

# %% [markdown]
# # 5. 学習曲線と予測結果の可視化

# %%
fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.5))

axes[0].plot(train_losses, label="Train MSE (scaled)")
axes[0].plot(val_losses, label="Val MSE (scaled)")
axes[0].set_yscale("log")
axes[0].set_xlabel("Epoch")
axes[0].set_ylabel("MSE Loss")
axes[0].set_title("PyTorch Training & Validation Loss")
axes[0].grid(True, which="both")
axes[0].legend()

axes[1].scatter(y_val_raw, pred_val_mpa, alpha=0.7, edgecolors="k")
lims = [y_val_raw.min() - 2, y_val_raw.max() + 2]
axes[1].plot(lims, lims, "r--", linewidth=1.8, label="y = x (Perfect)")
axes[1].set_xlabel("True Strength [MPa]")
axes[1].set_ylabel("Predicted Strength [MPa]")
axes[1].set_title(f"PyTorch Regression (RMSE = {rmse_mpa:.2f} MPa)")
axes[1].grid(True)
axes[1].legend()

plt.tight_layout()
plt.show()

# %% [markdown]
# # まとめ
#
# 今回は、PyTorch によるニューラルネットワーク回帰の基本構造を習得しました。
#
# * `Tensor` の基礎とシード固定・デバイス選択（`cpu`/`cuda`/`mps`）を整理しました
# * `TensorDataset`・`DataLoader`・標準化によって安定した学習パイプラインを組みました
# * `nn.Module` と滑らかな活性化関数（`Tanh`）を使ってコンクリート強度の回帰を学習させました
#
# 次回（Vol.16）は、この PyTorch ニューラルネットワークを **Vol.8（梁）と Vol.10（一次元圧密）の物理データ** に適用し、scikit-learn のモデルや解析解と精度・外挿性能を直接比較します。
#
# ---
#
# ## 参考
#
# * PyTorch Documentation: https://pytorch.org/docs/stable/
# * 本連載のGitHubリポジトリ: https://github.com/skyblueao77/civil-engineering-python
