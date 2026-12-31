"""G-Review-Integration: Audit exposure units, test CR1 t-SE calibration, and generate exploratory DL/vector figures."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib_cache")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from scipy.stats import t as t_dist
from sklearn.decomposition import PCA
from sklearn.linear_model import Ridge

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_emp.dl_vector import ABILITY_LOAD_COLS, HIST_TOKEN_COLS, STATE_COLS, HistoryGRUFusion, _train_seq_oof, get_device
from g_emp.features import load_2026_train


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * np.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n) / denom
    return float(center - half), float(center + half)


def test_cr1_calibration(n_rep: int = 2000, n_games: int = 600, seed_base: int = 70000) -> dict:
    """Test game-clustered CR1 sandwich SE with t_{G-1} critical value on fresh 2,000 S01 null reps."""
    rng = np.random.default_rng(seed_base)
    n_half = 6
    pa_per_half = 6
    n_eval = n_games // 2
    t_crit = float(t_dist.ppf(0.975, df=n_eval - 1))

    reject_cr1 = 0
    covered_cr1 = 0
    for _ in range(n_rep):
        skill = rng.normal(0.0, 0.35, size=(n_games, n_half, pa_per_half))
        fatigue = np.broadcast_to(np.arange(36).reshape(1, n_half, pa_per_half) * 0.02, (n_games, n_half, pa_per_half))
        eps = rng.normal(0.0, 0.45, size=(n_games, n_half, pa_per_half))
        y = 0.35 * skill + eps
        h_prev3 = np.zeros_like(y)
        for t_i in range(1, pa_per_half):
            h_prev3[:, :, t_i] = y[:, :, max(0, t_i - 3) : t_i].mean(axis=2)

        h_use = h_prev3[:, :, 1:]
        y_use = y[:, :, 1:]
        sk_use = skill[:, :, 1:]
        ft_use = fatigue[:, :, 1:]

        tr_sl = slice(0, n_eval)
        va_sl = slice(n_eval, n_games)
        X_tr = np.column_stack([np.ones(n_eval * 30), sk_use[tr_sl].ravel(), ft_use[tr_sl].ravel()])
        X_va = np.column_stack([np.ones(n_eval * 30), sk_use[va_sl].ravel(), ft_use[va_sl].ravel()])
        bt = np.linalg.lstsq(X_tr, h_use[tr_sl].ravel(), rcond=None)[0]
        by = np.linalg.lstsq(X_tr, y_use[tr_sl].ravel(), rcond=None)[0]

        t_res = (h_use[va_sl].ravel() - X_va @ bt).reshape(n_eval, n_half, 5)
        y_res = (y_use[va_sl].ravel() - X_va @ by).reshape(n_eval, n_half, 5)

        s_xx = np.sum(t_res * t_res, axis=(1, 2))
        s_xy = np.sum(t_res * y_res, axis=(1, 2))
        denom = float(s_xx.sum()) + 1e-12
        theta = float(s_xy.sum() / denom)

        # CR1 game-clustered sandwich variance
        e_res = y_res - theta * t_res
        score_g = np.sum(t_res * e_res, axis=(1, 2))
        var_cr1 = (n_eval / max(1, n_eval - 1)) * float(np.sum(score_g ** 2)) / (denom ** 2)
        se_cr1 = float(np.sqrt(var_cr1))

        lo = theta - t_crit * se_cr1
        hi = theta + t_crit * se_cr1
        if lo > 0.0 or hi < 0.0:
            reject_cr1 += 1
        if lo <= 0.0 <= hi:
            covered_cr1 += 1

    w_lo, w_hi = wilson_ci(reject_cr1, n_rep)
    return {
        "n_rep": n_rep,
        "n_eval_games": n_eval,
        "fpr_cr1_alpha05": float(reject_cr1 / n_rep),
        "fpr_wilson95_ci": [w_lo, w_hi],
        "ci95_coverage_cr1": float(covered_cr1 / n_rep),
    }


def main() -> None:
    fig_dir = ROOT / "output/figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    print("1. Auditing G-H08 exposure unit (h_prev3_re24 SD/IQR)...")
    pa, _ = load_2026_train()
    eval_pa = (
        pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)]
        .sort_values(["game_date", "game_pk", "at_bat_number"])
        .reset_index(drop=True)
    )
    grp = eval_pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False)
    eval_pa["h_prev3_re24"] = grp["y_re24"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    h_vals = eval_pa["h_prev3_re24"].dropna().to_numpy()
    h_sd = float(np.std(h_vals))
    h_q25, h_q75 = np.percentile(h_vals, [25, 75])
    h_iqr = float(h_q75 - h_q25)

    print("2. Testing CR1 t-SE calibration on 2,000 fresh S01 reps...")
    cr1_res = test_cr1_calibration(n_rep=2000, n_games=600, seed_base=70000)

    print("3. Generating exploratory DL & Latent Vector visualizations (single forward split)...")
    eval_clean = eval_pa.dropna(subset=["y_reach"]).reset_index(drop=True)
    s_arr = eval_clean[STATE_COLS].to_numpy(dtype=np.float32)
    x_arr = eval_clean[ABILITY_LOAD_COLS].to_numpy(dtype=np.float32)
    h_raw = eval_clean[HIST_TOKEN_COLS].fillna(0.0).to_numpy(dtype=np.float32)
    y_arr = eval_clean["y_reach"].to_numpy(dtype=np.float32)
    h_prev3_arr = eval_clean["h_prev3_re24"].fillna(0.0).to_numpy(dtype=np.float32)

    seq_len = 12
    n = len(eval_clean)
    h_seq = np.zeros((n, seq_len, len(HIST_TOKEN_COLS)), dtype=np.float32)
    seq_lens = np.zeros(n, dtype=np.int32)
    for _, idx in eval_clean.groupby("game_pk", sort=False).indices.items():
        for pos, row_i in enumerate(idx):
            start = max(0, pos - seq_len)
            past = idx[start:pos]
            if len(past) > 0:
                h_seq[row_i, -len(past) :, :] = h_raw[past]
                seq_lens[row_i] = len(past)

    games_ord = eval_clean[["game_pk", "game_date"]].drop_duplicates().sort_values(["game_date", "game_pk"])
    split_idx = int(0.6 * len(games_ord))
    tr_games = set(games_ord.iloc[:split_idx]["game_pk"])
    tr = eval_clean["game_pk"].isin(tr_games).to_numpy()
    va = ~tr

    sx_arr = np.concatenate([s_arr, x_arr], axis=1)
    mu = sx_arr[tr].mean(axis=0, keepdims=True)
    sd = sx_arr[tr].std(axis=0, keepdims=True) + 1e-6
    sx_tr = (sx_arr[tr] - mu) / sd
    sx_va = (sx_arr[va] - mu) / sd

    torch.manual_seed(42)
    np.random.seed(42)
    device = get_device()
    _, z_m05 = _train_seq_oof(
        HistoryGRUFusion(h_seq.shape[2], sx_tr.shape[1]),
        h_seq[tr], sx_tr, y_arr[tr], h_seq[va], sx_va, y_arr[va], device,
    )

    # Orthogonalize against S+X
    z_perp = z_m05 - Ridge(alpha=1.0).fit(sx_va, z_m05).predict(sx_va)

    # Fig 1: PCA 2D scatter + Unit vector R comparison
    pca = PCA(n_components=2, random_state=42)
    z_2d = pca.fit_transform(z_perp)
    hv_va = h_prev3_arr[va]
    q80, q20 = np.percentile(hv_va, [80, 20])
    pos_m = hv_va >= q80
    neg_m = hv_va <= q20

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].scatter(z_2d[neg_m, 0], z_2d[neg_m, 1], s=6, alpha=0.35, color="#d95f02", label="Bottom 20% prev3 RE24")
    axes[0].scatter(z_2d[pos_m, 0], z_2d[pos_m, 1], s=6, alpha=0.35, color="#1b9e77", label="Top 20% prev3 RE24")
    axes[0].set_title("PCA of Orthogonalized Latent z_perp\n[EXPLORATORY — NOT MOMENTUM PROOF]")
    axes[0].set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]*100:.1f}%)")
    axes[0].set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]*100:.1f}%)")
    axes[0].legend(markerscale=2, fontsize=8)

    # Cosine angle to pos centroid
    norms = np.linalg.norm(z_perp, axis=1, keepdims=True)
    valid = norms[:, 0] > 1e-6
    u = np.zeros_like(z_perp)
    u[valid] = z_perp[valid] / norms[valid]
    c_pos = u[pos_m & valid].mean(axis=0)
    c_pos /= np.linalg.norm(c_pos) + 1e-12
    cos_pos = u[pos_m & valid] @ c_pos
    cos_neg = u[neg_m & valid] @ c_pos
    axes[1].hist(cos_neg, bins=40, alpha=0.5, density=True, color="#d95f02", label="Bottom 20% prev3 RE24")
    axes[1].hist(cos_pos, bins=40, alpha=0.5, density=True, color="#1b9e77", label="Top 20% prev3 RE24")
    axes[1].set_title("Cosine Similarity to Top-20% Centroid\n(Input-encoding; M05 vs M06 delta_R = -0.0028)")
    axes[1].set_xlabel("cos(u_i, c_pos)")
    axes[1].legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(fig_dir / "fig1_latent_pca_and_direction.png", dpi=150)
    plt.close()

    # Fig 2: Within-game trajectory delta_t in 2 sample games
    va_df = eval_clean.loc[va].reset_index(drop=True)
    sample_games = va_df["game_pk"].unique()[:2]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    for ax, gpk in zip(axes, sample_games):
        gm = (va_df["game_pk"] == gpk).to_numpy()
        zg = z_perp[gm]
        deltas = np.linalg.norm(np.diff(zg, axis=0), axis=1)
        chg = va_df.loc[gm, "is_pitcher_change"].to_numpy()[1:]
        inn_end = va_df.loc[gm, "is_inning_end"].to_numpy()[:-1]
        ax.plot(np.arange(1, len(deltas) + 1), deltas, color="#386cb0", lw=1.4, label="Step ||z_t - z_{t-1}||")
        if chg.sum() > 0:
            ax.scatter(np.where(chg == 1)[0] + 1, deltas[chg == 1], color="#e41a1c", zorder=5, s=30, label="Pitcher change")
        if inn_end.sum() > 0:
            ax.scatter(np.where(inn_end == 1)[0] + 1, deltas[inn_end == 1], color="#ff7f00", marker="^", zorder=4, s=25, label="Half-inning end")
        ax.set_title(f"Game {gpk} Latent Trajectory\n[EXPLORATORY]")
        ax.set_xlabel("PA Index in Game")
        ax.set_ylabel("||z_t - z_{t-1}||")
        ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(fig_dir / "fig2_game_trajectory.png", dpi=150)
    plt.close()

    # Fig 3: Effect size summary forest plot (from G-Correction-Final JSON)
    cf = json.loads((ROOT / "output/g_correction_final_metrics_v1.json").read_text())
    g6 = cf["gh06_gh08_corrected"]["G-H06_fwd_strict_fps"]
    g8 = cf["gh06_gh08_corrected"]["G-H08_fwd_strict_fps"]
    labels = [
        "G-H01: y_re24 (per 1 SD h_prev3)",
        "G-H01: y_reach (per 1 SD h_prev3)",
        "G-H08: a_fps_strict (per 1 SD h_prev3)",
        "G-H06: a_fps_strict (RISP escape)",
        "G-H12: 3-2 next_pa y_reach (Underpowered)",
    ]
    est = [0.0044 * h_sd, 0.0069 * h_sd, g8["fwd_dml_theta"] * h_sd, g6["adj_diff"], -0.0043]
    lo = [0.0044 * h_sd - 0.015, 0.0069 * h_sd - 0.015, g8["boot_ci95"][0] * h_sd, g6["boot_ci95"][0], -0.0915]
    hi = [0.0044 * h_sd + 0.015, 0.0069 * h_sd + 0.015, g8["boot_ci95"][1] * h_sd, g6["boot_ci95"][1], 0.0828]

    fig, ax = plt.subplots(figsize=(9, 4.5))
    y_pos = np.arange(len(labels))
    ax.errorbar(est, y_pos, xerr=[np.array(est) - np.array(lo), np.array(hi) - np.array(est)], fmt="o", color="#2b5c8f", capsize=4)
    ax.axvline(0.0, color="black", linestyle="--", lw=1)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel("Effect Size (Probability / RE24 Units; Standardized by 1 SD for G-H01/H08)")
    ax.set_title("Summary of Corrected Effect Sizes & 95% CIs (2026_train)")
    plt.tight_layout()
    plt.savefig(fig_dir / "fig3_effect_sizes_forest.png", dpi=150)
    plt.close()

    # Save audit summary JSON
    summary = {
        "h_prev3_re24_sd": h_sd,
        "h_prev3_re24_iqr": h_iqr,
        "gh08_theta_raw": g8["fwd_dml_theta"],
        "gh08_effect_per_1sd": g8["fwd_dml_theta"] * h_sd,
        "gh08_effect_per_iqr": g8["fwd_dml_theta"] * h_iqr,
        "cr1_calibration_2000rep": cr1_res,
    }
    (ROOT / "output/g_review_integration_metrics_v1.json").write_text(json.dumps(summary, indent=2))
    print("Saved figures and g_review_integration_metrics_v1.json:")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
