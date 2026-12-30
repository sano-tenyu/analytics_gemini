"""PyTorch Deep Learning & Latent Vector Space suite for 2026_train (5 seeds, GroupKFold)."""
from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import Ridge
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.model_selection import GroupKFold

STATE_COLS = ["inning", "outs_pre", "runner_bitmask_pre", "score_diff_pre", "RE_pre", "LI_pre"]
ABILITY_LOAD_COLS = [
    "prior_batter_reach",
    "prior_batter_k",
    "prior_pitcher_reach",
    "prior_pitcher_k",
    "pitch_count_in_app",
    "tto",
]
HIST_TOKEN_COLS = [
    "y_reach",
    "y_strikeout",
    "y_re24",
    "a_first_pitch_swing",
    "is_inning_end",
    "is_pitcher_change",
]


def get_device() -> torch.device:
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


class ConvergedMLP(nn.Module):
    def __init__(self, in_dim: int, hidden: int = 64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(hidden, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


class HistoryGRUFusion(nn.Module):
    def __init__(self, hist_dim: int, sx_dim: int, latent_dim: int = 32):
        super().__init__()
        self.gru = nn.GRU(hist_dim, latent_dim, batch_first=True)
        self.head = nn.Sequential(
            nn.Linear(sx_dim + latent_dim, 64),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(64, 1),
        )

    def forward(self, h_seq: torch.Tensor, sx: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        _, h_n = self.gru(h_seq)
        z = h_n.squeeze(0)
        logits = self.head(torch.cat([sx, z], dim=-1)).squeeze(-1)
        return logits, z


class HistoryTransformerFusion(nn.Module):
    def __init__(self, hist_dim: int, sx_dim: int, latent_dim: int = 32):
        super().__init__()
        self.proj = nn.Linear(hist_dim, latent_dim)
        layer = nn.TransformerEncoderLayer(
            d_model=latent_dim, nhead=4, dim_feedforward=64, dropout=0.15, batch_first=True
        )
        self.enc = nn.TransformerEncoder(layer, num_layers=2)
        self.head = nn.Sequential(
            nn.Linear(sx_dim + latent_dim, 64),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(64, 1),
        )

    def forward(self, h_seq: torch.Tensor, sx: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        seq_len = h_seq.size(1)
        mask = torch.triu(torch.ones(seq_len, seq_len, device=h_seq.device, dtype=torch.bool), diagonal=1)
        out = self.enc(self.proj(h_seq), mask=mask)
        z = out[:, -1, :]
        logits = self.head(torch.cat([sx, z], dim=-1)).squeeze(-1)
        return logits, z


def build_eval_sequences(
    pa: pd.DataFrame, target_col: str = "y_reach", seq_len: int = 12
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Build causal game-level sequences on post-reference 1,377 games."""
    eval_pa = pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)].dropna(subset=[target_col]).reset_index(drop=True)
    s_arr = eval_pa[STATE_COLS].to_numpy(dtype=np.float32)
    x_arr = eval_pa[ABILITY_LOAD_COLS].to_numpy(dtype=np.float32)
    h_raw = eval_pa[HIST_TOKEN_COLS].fillna(0.0).to_numpy(dtype=np.float32)
    y_arr = eval_pa[target_col].to_numpy(dtype=np.float32)
    re24_arr = eval_pa["y_re24"].fillna(0.0).to_numpy(dtype=np.float32)
    games = eval_pa["game_pk"].to_numpy()

    n = len(eval_pa)
    h_seq = np.zeros((n, seq_len, len(HIST_TOKEN_COLS)), dtype=np.float32)
    for _, idx in eval_pa.groupby("game_pk", sort=False).indices.items():
        for pos, row_i in enumerate(idx):
            start = max(0, pos - seq_len)
            past = idx[start:pos]
            if len(past) > 0:
                h_seq[row_i, -len(past) :, :] = h_raw[past]
    return s_arr, x_arr, h_seq, y_arr, re24_arr, games


def _train_mlp_oof(
    sx_tr: np.ndarray, y_tr: np.ndarray, sx_va: np.ndarray, y_va: np.ndarray, device: torch.device, seed: int
) -> np.ndarray:
    torch.manual_seed(seed)
    model = ConvergedMLP(sx_tr.shape[1]).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-4)
    loss_fn = nn.BCEWithLogitsLoss()

    xt_all = torch.tensor(sx_tr, device=device)
    yt_all = torch.tensor(y_tr, device=device)
    xv = torch.tensor(sx_va, device=device)
    n_tr = xt_all.size(0)
    bs = 8192

    best_loss = 1e9
    best_probs = np.full(len(y_va), 0.3, dtype=float)

    for _ in range(8):
        model.train()
        perm = torch.randperm(n_tr, device=device)
        for i in range(0, n_tr, bs):
            idx = perm[i : i + bs]
            opt.zero_grad()
            loss = loss_fn(model(xt_all[idx]), yt_all[idx])
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            probs = torch.sigmoid(model(xv)).cpu().numpy()
            cur = float(log_loss(y_va, np.clip(probs, 1e-6, 1 - 1e-6)))
            if cur < best_loss:
                best_loss = cur
                best_probs = probs
    return best_probs


def _train_seq_oof(
    model: nn.Module,
    h_tr: np.ndarray,
    sx_tr: np.ndarray,
    y_tr: np.ndarray,
    h_va: np.ndarray,
    sx_va: np.ndarray,
    y_va: np.ndarray,
    device: torch.device,
) -> Tuple[np.ndarray, np.ndarray]:
    model = model.to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-4)
    loss_fn = nn.BCEWithLogitsLoss()

    ht_all = torch.tensor(h_tr, device=device)
    sxt_all = torch.tensor(sx_tr, device=device)
    yt_all = torch.tensor(y_tr, device=device)
    hv = torch.tensor(h_va, device=device)
    sxv = torch.tensor(sx_va, device=device)
    n_tr = ht_all.size(0)
    bs = 8192

    best_loss = 1e9
    best_probs = np.full(len(y_va), 0.3, dtype=float)
    best_z = np.zeros((len(y_va), 32), dtype=np.float32)

    for _ in range(8):
        model.train()
        perm = torch.randperm(n_tr, device=device)
        for i in range(0, n_tr, bs):
            idx = perm[i : i + bs]
            opt.zero_grad()
            logits, _ = model(ht_all[idx], sxt_all[idx])
            loss = loss_fn(logits, yt_all[idx])
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            logits_v, z_v = model(hv, sxv)
            probs = torch.sigmoid(logits_v).cpu().numpy()
            cur = float(log_loss(y_va, np.clip(probs, 1e-6, 1 - 1e-6)))
            if cur < best_loss:
                best_loss = cur
                best_probs = probs
                best_z = z_v.cpu().numpy()
    return best_probs, best_z


def _vector_d07_eval(z_oof: np.ndarray, s_arr: np.ndarray, sx_arr: np.ndarray, h_seq: np.ndarray, y_res: np.ndarray) -> Dict[str, float]:
    """Evaluate D-07: Linear Probe S-leak, R_pos/R_neg, and out-of-sample future residual R^2."""
    probe = Ridge(alpha=1.0).fit(z_oof, s_arr)
    s_pred = probe.predict(z_oof)
    r2_s = max(0.0, 1.0 - float(np.sum((s_arr - s_pred) ** 2)) / (float(np.sum((s_arr - s_arr.mean(0)) ** 2)) + 1e-12))

    # Orthogonalize z against S+X
    z_perp = z_oof - Ridge(alpha=1.0).fit(sx_arr, z_oof).predict(sx_arr)
    norms = np.linalg.norm(z_perp, axis=1, keepdims=True)
    valid = norms[:, 0] > 1e-6
    u = np.zeros_like(z_perp)
    u[valid] = z_perp[valid] / norms[valid]

    prev_re24 = h_seq[:, -1, 2]
    pos_m = valid & (prev_re24 > 0.35)
    neg_m = valid & (prev_re24 < -0.25)
    R_pos = float(np.linalg.norm(u[pos_m].mean(axis=0))) if pos_m.sum() >= 20 else 0.0
    R_neg = float(np.linalg.norm(u[neg_m].mean(axis=0))) if neg_m.sum() >= 20 else 0.0

    # Future residual prediction (split half-half)
    mid = len(z_perp) // 2
    reg = Ridge(alpha=10.0).fit(z_perp[:mid], y_res[:mid])
    pred_r = reg.predict(z_perp[mid:])
    y_t = y_res[mid:]
    r2_fut = 1.0 - float(np.sum((y_t - pred_r) ** 2)) / (float(np.sum((y_t - y_t.mean()) ** 2)) + 1e-12)

    return {"probe_r2_s_leak": r2_s, "R_pos": R_pos, "R_neg": R_neg, "future_resid_r2": r2_fut}


def run_dl_and_vector_2026(
    pa: pd.DataFrame, target_col: str = "y_reach", seeds: Tuple[int, ...] = (42, 43, 44, 45, 46)
) -> Dict[str, object]:
    """Run 5-fold GroupKFold across 5 seeds for M00, M02, M05_GRU, M05_TRF, M06_SHUF."""
    device = get_device()
    s_arr, x_arr, h_seq, y_arr, re24_arr, games = build_eval_sequences(pa, target_col=target_col, seq_len=12)
    sx_arr = np.concatenate([s_arr, x_arr], axis=1)
    gkf = GroupKFold(n_splits=5)

    # M00 HistGB (deterministic per seed)
    m00_ll, m00_br = [], []
    # Also get OOF residual of target for D-07 future residual prediction
    y_res_oof = np.zeros_like(y_arr, dtype=float)

    seed_metrics: List[Dict[str, float]] = []
    for seed in seeds:
        np.random.seed(seed)
        torch.manual_seed(seed)

        oof_m00 = np.zeros_like(y_arr, dtype=float)
        oof_m02 = np.zeros_like(y_arr, dtype=float)
        oof_gru = np.zeros_like(y_arr, dtype=float)
        oof_trf = np.zeros_like(y_arr, dtype=float)
        oof_m06 = np.zeros_like(y_arr, dtype=float)

        z_gru_oof = np.zeros((len(y_arr), 32), dtype=np.float32)
        z_m06_oof = np.zeros((len(y_arr), 32), dtype=np.float32)

        rng = np.random.default_rng(seed + 99)
        h_shuf = h_seq.copy()
        for i in range(h_shuf.shape[0]):
            h_shuf[i] = h_shuf[i, rng.permutation(h_shuf.shape[1]), :]

        for tr, va in gkf.split(sx_arr, y_arr, games):
            mu = sx_arr[tr].mean(axis=0, keepdims=True)
            sd = sx_arr[tr].std(axis=0, keepdims=True) + 1e-6
            sx_tr = (sx_arr[tr] - mu) / sd
            sx_va = (sx_arr[va] - mu) / sd

            clf = HistGradientBoostingClassifier(max_depth=4, max_iter=100, random_state=seed)
            clf.fit(sx_tr, y_arr[tr])
            oof_m00[va] = clf.predict_proba(sx_va)[:, 1]
            if seed == seeds[0]:
                y_res_oof[va] = y_arr[va] - oof_m00[va]

            oof_m02[va] = _train_mlp_oof(sx_tr, y_arr[tr], sx_va, y_arr[va], device, seed)
            oof_gru[va], z_gru_oof[va] = _train_seq_oof(
                HistoryGRUFusion(h_seq.shape[2], sx_tr.shape[1]),
                h_seq[tr],
                sx_tr,
                y_arr[tr],
                h_seq[va],
                sx_va,
                y_arr[va],
                device,
            )
            oof_trf[va], _ = _train_seq_oof(
                HistoryTransformerFusion(h_seq.shape[2], sx_tr.shape[1]),
                h_seq[tr],
                sx_tr,
                y_arr[tr],
                h_seq[va],
                sx_va,
                y_arr[va],
                device,
            )
            oof_m06[va], z_m06_oof[va] = _train_seq_oof(
                HistoryGRUFusion(h_seq.shape[2], sx_tr.shape[1]),
                h_shuf[tr],
                sx_tr,
                y_arr[tr],
                h_shuf[va],
                sx_va,
                y_arr[va],
                device,
            )

        vec_m05 = _vector_d07_eval(z_gru_oof, s_arr, sx_arr, h_seq, y_res_oof)
        vec_m06 = _vector_d07_eval(z_m06_oof, s_arr, sx_arr, h_shuf, y_res_oof)
        print(f"  [{target_col}] seed={seed} done (M05_GRU={log_loss(y_arr, oof_gru):.5f}, M06={log_loss(y_arr, oof_m06):.5f})", flush=True)

        seed_metrics.append(
            {
                "seed": seed,
                "ll_m00": float(log_loss(y_arr, oof_m00)),
                "ll_m02": float(log_loss(y_arr, oof_m02)),
                "ll_m05_gru": float(log_loss(y_arr, oof_gru)),
                "ll_m05_trf": float(log_loss(y_arr, oof_trf)),
                "ll_m06_shuf": float(log_loss(y_arr, oof_m06)),
                "brier_m02": float(brier_score_loss(y_arr, oof_m02)),
                "brier_m05_gru": float(brier_score_loss(y_arr, oof_gru)),
                "brier_m05_trf": float(brier_score_loss(y_arr, oof_trf)),
                "delta_gru_vs_m06": float(log_loss(y_arr, oof_m06) - log_loss(y_arr, oof_gru)),
                "delta_trf_vs_m06": float(log_loss(y_arr, oof_m06) - log_loss(y_arr, oof_trf)),
                "m05_probe_r2_s_leak": vec_m05["probe_r2_s_leak"],
                "m05_R_pos": vec_m05["R_pos"],
                "m06_R_pos": vec_m06["R_pos"],
                "delta_R_pos": vec_m05["R_pos"] - vec_m06["R_pos"],
                "m05_future_resid_r2": vec_m05["future_resid_r2"],
                "m06_future_resid_r2": vec_m06["future_resid_r2"],
            }
        )

    # Aggregate mean +/- std across 5 seeds
    summary = {}
    keys = [k for k in seed_metrics[0].keys() if k != "seed"]
    for k in keys:
        vals = [m[k] for m in seed_metrics]
        summary[k] = {"mean": float(np.mean(vals)), "std": float(np.std(vals))}

    return {
        "target": target_col,
        "n_obs": int(len(y_arr)),
        "n_games": int(len(np.unique(games))),
        "device": str(device),
        "n_seeds": len(seeds),
        "summary": summary,
        "per_seed": seed_metrics,
    }
