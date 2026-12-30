"""PyTorch Deep Learning & Latent Vector Space evaluation pipeline for G-Simulation."""
from __future__ import annotations

from typing import Dict, Tuple

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.linear_model import Ridge
from sklearn.metrics import log_loss
from sklearn.model_selection import GroupShuffleSplit

from .contract import assert_no_velocity_columns

STATE_COLS = [
    "outs_pre",
    "runner_bitmask_pre",
    "score_diff_pre",
    "li_pre",
]
ABILITY_LOAD_COLS = [
    "prior_batter_skill",
    "prior_pitcher_skill",
    "pitch_count_in_app",
    "tto",
]
HIST_TOKEN_COLS = [
    "y_outcome",
    "z_minus_p",
    "y_re24_resid",
    "a_first_pitch_swing",
    "is_inning_end",
    "is_pitcher_change",
]


def get_device() -> torch.device:
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


class StateMLP(nn.Module):
    def __init__(self, in_dim: int, hidden: int = 32):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden),
            nn.ReLU(),
            nn.Linear(hidden, 16),
            nn.ReLU(),
            nn.Linear(16, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


class HistoryGRUFusion(nn.Module):
    """History-only GRU encoder fused with S_pre + X_pre (prevents S leakage into encoder)."""

    def __init__(self, hist_dim: int, sx_dim: int, latent_dim: int = 16):
        super().__init__()
        self.gru = nn.GRU(hist_dim, latent_dim, batch_first=True)
        self.head = nn.Sequential(
            nn.Linear(sx_dim + latent_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def encode(self, h_seq: torch.Tensor) -> torch.Tensor:
        _, h_n = self.gru(h_seq)
        return h_n.squeeze(0)

    def forward(self, h_seq: torch.Tensor, sx: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        z = self.encode(h_seq)
        logits = self.head(torch.cat([sx, z], dim=-1)).squeeze(-1)
        return logits, z


class HistoryTransformerFusion(nn.Module):
    """Causal-masked Transformer history encoder fused with S_pre + X_pre."""

    def __init__(self, hist_dim: int, sx_dim: int, latent_dim: int = 16):
        super().__init__()
        self.proj = nn.Linear(hist_dim, latent_dim)
        layer = nn.TransformerEncoderLayer(
            d_model=latent_dim, nhead=2, dim_feedforward=32, dropout=0.1, batch_first=True
        )
        self.enc = nn.TransformerEncoder(layer, num_layers=1)
        self.head = nn.Sequential(
            nn.Linear(sx_dim + latent_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def encode(self, h_seq: torch.Tensor) -> torch.Tensor:
        seq_len = h_seq.size(1)
        causal_mask = torch.triu(
            torch.ones(seq_len, seq_len, device=h_seq.device, dtype=torch.bool), diagonal=1
        )
        emb = self.proj(h_seq)
        out = self.enc(emb, mask=causal_mask)
        return out[:, -1, :]

    def forward(self, h_seq: torch.Tensor, sx: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        z = self.encode(h_seq)
        logits = self.head(torch.cat([sx, z], dim=-1)).squeeze(-1)
        return logits, z


def build_causal_sequences(
    df: pd.DataFrame, seq_len: int = 8
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Build strictly past-only history sequences H_{<t} aligned to each PA t."""
    assert_no_velocity_columns(df.columns)
    s_arr = df[STATE_COLS].to_numpy(dtype=np.float32)
    x_arr = df[ABILITY_LOAD_COLS].to_numpy(dtype=np.float32)
    h_raw = df[HIST_TOKEN_COLS].to_numpy(dtype=np.float32)
    y_arr = df["y_outcome"].to_numpy(dtype=np.float32)
    games = df["game_pk"].to_numpy()

    n = len(df)
    h_seq = np.zeros((n, seq_len, len(HIST_TOKEN_COLS)), dtype=np.float32)

    for _, idx in df.groupby("game_pk", sort=False).indices.items():
        # idx is ordered by event_order
        for pos, row_i in enumerate(idx):
            start = max(0, pos - seq_len)
            past_indices = idx[start:pos]  # strictly < pos (no future leak!)
            if len(past_indices) > 0:
                h_seq[row_i, -len(past_indices) :, :] = h_raw[past_indices]

    return s_arr, x_arr, h_seq, y_arr, games


def _train_mlp(
    X_tr: np.ndarray, y_tr: np.ndarray, X_va: np.ndarray, y_va: np.ndarray, device: torch.device, epochs: int = 12
) -> float:
    model = StateMLP(X_tr.shape[1]).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=3e-3)
    loss_fn = nn.BCEWithLogitsLoss()
    xt = torch.tensor(X_tr, device=device)
    yt = torch.tensor(y_tr, device=device)
    xv = torch.tensor(X_va, device=device)

    model.train()
    for _ in range(epochs):
        opt.zero_grad()
        loss = loss_fn(model(xt), yt)
        loss.backward()
        opt.step()

    model.eval()
    with torch.no_grad():
        probs = torch.sigmoid(model(xv)).cpu().numpy()
    return float(log_loss(y_va, np.clip(probs, 1e-6, 1 - 1e-6)))


def _train_seq_model(
    model: nn.Module,
    h_tr: np.ndarray,
    sx_tr: np.ndarray,
    y_tr: np.ndarray,
    h_va: np.ndarray,
    sx_va: np.ndarray,
    y_va: np.ndarray,
    device: torch.device,
    epochs: int = 14,
) -> Tuple[float, np.ndarray]:
    model = model.to(device)
    opt = torch.optim.Adam(model.parameters(), lr=3e-3)
    loss_fn = nn.BCEWithLogitsLoss()

    ht = torch.tensor(h_tr, device=device)
    sxt = torch.tensor(sx_tr, device=device)
    yt = torch.tensor(y_tr, device=device)
    hv = torch.tensor(h_va, device=device)
    sxv = torch.tensor(sx_va, device=device)

    model.train()
    for _ in range(epochs):
        opt.zero_grad()
        logits, _ = model(ht, sxt)
        loss = loss_fn(logits, yt)
        loss.backward()
        opt.step()

    model.eval()
    with torch.no_grad():
        logits_v, z_v = model(hv, sxv)
        probs = torch.sigmoid(logits_v).cpu().numpy()
        z_np = z_v.cpu().numpy()
    return float(log_loss(y_va, np.clip(probs, 1e-6, 1 - 1e-6))), z_np


def evaluate_vector_space(z: np.ndarray, s_va: np.ndarray, h_va: np.ndarray) -> Dict[str, float]:
    """Evaluate Linear Probe S-leakage, Mean Resultant Length R, and positive/negative cosine separation."""
    # 1. Linear Probe: how much variance of z predicts S_pre?
    probe = Ridge(alpha=1.0).fit(z, s_va)
    s_pred = probe.predict(z)
    ss_res = float(np.sum((s_va - s_pred) ** 2))
    ss_tot = float(np.sum((s_va - s_va.mean(axis=0)) ** 2)) + 1e-12
    r2_s_leak = max(0.0, 1.0 - ss_res / ss_tot)

    # 2. Orthogonalize z against S_pre
    z_from_s = Ridge(alpha=1.0).fit(s_va, z).predict(s_va)
    z_perp = z - z_from_s

    # 3. Mean Resultant Length R for positive vs negative recent history
    recent_z = h_va[:, -1, 1]  # last PA z_minus_p
    norms = np.linalg.norm(z_perp, axis=1, keepdims=True)
    valid = (norms[:, 0] > 1e-6)
    u = np.zeros_like(z_perp)
    u[valid] = z_perp[valid] / norms[valid]

    pos_mask = valid & (recent_z > 0.25)
    neg_mask = valid & (recent_z < -0.25)
    R_pos = float(np.linalg.norm(u[pos_mask].mean(axis=0))) if pos_mask.sum() >= 10 else 0.0
    R_neg = float(np.linalg.norm(u[neg_mask].mean(axis=0))) if neg_mask.sum() >= 10 else 0.0

    # Cosine between pos centroid and neg centroid
    if pos_mask.sum() >= 10 and neg_mask.sum() >= 10:
        c_pos = u[pos_mask].mean(axis=0)
        c_neg = u[neg_mask].mean(axis=0)
        cos_pos_neg = float(np.dot(c_pos, c_neg) / ((np.linalg.norm(c_pos) * np.linalg.norm(c_neg)) + 1e-12))
    else:
        cos_pos_neg = 0.0

    return {
        "probe_r2_s_leak": r2_s_leak,
        "R_pos": R_pos,
        "R_neg": R_neg,
        "cos_pos_neg": cos_pos_neg,
    }


def run_dl_suite(df: pd.DataFrame, seed: int = 42) -> Dict[str, float]:
    """Run G-DL-M01, M02, M05 (GRU & Transformer), M06 (Order-Shuffled), and Vector Space eval."""
    torch.manual_seed(seed)
    np.random.seed(seed)
    device = get_device()

    s_arr, x_arr, h_seq, y_arr, games = build_causal_sequences(df, seq_len=8)
    sx_arr = np.concatenate([s_arr, x_arr], axis=1)

    gss = GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=seed)
    tr, va = next(gss.split(sx_arr, y_arr, games))

    # Standardize S+X on train only
    mu = sx_arr[tr].mean(axis=0, keepdims=True)
    sd = sx_arr[tr].std(axis=0, keepdims=True) + 1e-6
    sx_tr = (sx_arr[tr] - mu) / sd
    sx_va = (sx_arr[va] - mu) / sd

    s_mu = s_arr[tr].mean(axis=0, keepdims=True)
    s_sd = s_arr[tr].std(axis=0, keepdims=True) + 1e-6
    s_tr = (s_arr[tr] - s_mu) / s_sd
    s_va = (s_arr[va] - s_mu) / s_sd

    loss_m01 = _train_mlp(s_tr, y_arr[tr], s_va, y_arr[va], device)
    loss_m02 = _train_mlp(sx_tr, y_arr[tr], sx_va, y_arr[va], device)

    gru = HistoryGRUFusion(h_seq.shape[2], sx_tr.shape[1], latent_dim=16)
    loss_m05_gru, z_gru = _train_seq_model(
        gru, h_seq[tr], sx_tr, y_arr[tr], h_seq[va], sx_va, y_arr[va], device
    )

    trf = HistoryTransformerFusion(h_seq.shape[2], sx_tr.shape[1], latent_dim=16)
    loss_m05_trf, _ = _train_seq_model(
        trf, h_seq[tr], sx_tr, y_arr[tr], h_seq[va], sx_va, y_arr[va], device
    )

    # G-DL-M06: Order-shuffled ablation (permute sequence time axis within each sample)
    rng = np.random.default_rng(seed + 7)
    h_shuf_tr = h_seq[tr].copy()
    h_shuf_va = h_seq[va].copy()
    for arr in (h_shuf_tr, h_shuf_va):
        for i in range(arr.shape[0]):
            arr[i] = arr[i, rng.permutation(arr.shape[1]), :]

    gru_m06 = HistoryGRUFusion(h_seq.shape[2], sx_tr.shape[1], latent_dim=16)
    loss_m06_shuf, _ = _train_seq_model(
        gru_m06, h_shuf_tr, sx_tr, y_arr[tr], h_shuf_va, sx_va, y_arr[va], device
    )

    vec_metrics = evaluate_vector_space(z_gru, s_va, h_seq[va])

    out = {
        "device": str(device),
        "loss_m01_state": loss_m01,
        "loss_m02_sx": loss_m02,
        "loss_m05_gru": loss_m05_gru,
        "loss_m05_trf": loss_m05_trf,
        "loss_m06_shuffled": loss_m06_shuf,
        "delta_m05_vs_m02": loss_m02 - loss_m05_gru,
        "delta_m05_vs_m06": loss_m06_shuf - loss_m05_gru,
    }
    out.update(vec_metrics)
    return out
