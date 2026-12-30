"""G-Correction-Final: 2,000-rep independent MC calibration, 2026_train ESS/MDE, and G-H06/H08 CI/FDR."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_emp.features import DATA_DIR, load_2026_train
from g_emp.statistical import SX_COLS, _game_cluster_ci


def bh_fdr(p_values: List[float]) -> List[float]:
    m = len(p_values)
    order = np.argsort(p_values)
    ranked = np.asarray(p_values, dtype=float)[order]
    q = np.empty(m, dtype=float)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1))
        q[i] = val
        prev = val
    out = np.empty(m, dtype=float)
    out[order] = q
    return out.tolist()


def fast_mc_calibration(
    condition: str, n_rep: int = 2000, n_games: int = 120, pas_per_game: int = 36, n_boot: int = 200, seed_base: int = 50000
) -> Dict[str, float]:
    """Independent 2,000-rep Monte Carlo calibration for FPR, 95% Game-Cluster Bootstrap Coverage, and Power.

    Uses fresh seeds (50000+) completely disjoint from method-selection seeds (1000-1060).
    Conditions:
      - 'S01_null': Pure Markov null (theta_true = 0)
      - 'S09_dayform': Unobserved game-level day form A2 null (theta_true = 0, strong ICC)
      - 'S10_fatigue': Observed pitch-count/TTO fatigue null (theta_true = 0 after X adjustment)
      - 'S02_short_true': True short-term 1-3 PA momentum (theta_true > 0)
    """
    rng = np.random.default_rng(seed_base + abs(hash(condition)) % 10000)
    n_half = 6  # 6 half-innings per game of 6 PAs each -> 36 PAs/game
    pa_per_half = pas_per_game // n_half
    n_eval_games = n_games // 2  # first half train, second half forward eval

    reject_boot = 0
    reject_perm = 0
    covered_zero = 0
    thetas = np.empty(n_rep, dtype=float)
    ses = np.empty(n_rep, dtype=float)

    for r in range(n_rep):
        # Generate (n_games, n_half, pa_per_half) vectorized
        skill = rng.normal(0.0, 0.35, size=(n_games, n_half, pa_per_half))
        fatigue = np.broadcast_to(np.arange(pas_per_game).reshape(1, n_half, pa_per_half) * 0.02, (n_games, n_half, pa_per_half))
        day_form = rng.normal(0.0, 0.55, size=(n_games, 1, 1)) if condition == "S09_dayform" else 0.0
        eps = rng.normal(0.0, 0.45, size=(n_games, n_half, pa_per_half))

        if condition == "S02_short_true":
            # True causal AR(1) / short-term shock in Y within half-inning
            y = np.zeros((n_games, n_half, pa_per_half), dtype=float)
            h_prev3 = np.zeros_like(y)
            for t in range(pa_per_half):
                if t > 0:
                    w_start = max(0, t - 3)
                    h_prev3[:, :, t] = y[:, :, w_start:t].mean(axis=2)
                y[:, :, t] = 0.35 * skill[:, :, t] + 0.10 * h_prev3[:, :, t] + eps[:, :, t]
        else:
            fat_eff = 0.25 * fatigue if condition == "S10_fatigue" else 0.0
            y = 0.35 * skill + fat_eff + day_form + eps
            h_prev3 = np.zeros_like(y)
            for t in range(1, pa_per_half):
                w_start = max(0, t - 3)
                h_prev3[:, :, t] = y[:, :, w_start:t].mean(axis=2)

        # Drop t=0 (no past in half-inning)
        h_use = h_prev3[:, :, 1:]
        y_use = y[:, :, 1:]
        sk_use = skill[:, :, 1:]
        ft_use = fatigue[:, :, 1:]

        # Forward split: first n_eval_games train, last n_eval_games eval
        # Fit simple OLS residualization on train games for [1, skill, fatigue]
        tr_sl = slice(0, n_eval_games)
        va_sl = slice(n_eval_games, n_games)

        X_tr = np.column_stack([np.ones(n_eval_games * n_half * (pa_per_half - 1)), sk_use[tr_sl].ravel(), ft_use[tr_sl].ravel()])
        X_va = np.column_stack([np.ones(n_eval_games * n_half * (pa_per_half - 1)), sk_use[va_sl].ravel(), ft_use[va_sl].ravel()])

        beta_t = np.linalg.lstsq(X_tr, h_use[tr_sl].ravel(), rcond=None)[0]
        beta_y = np.linalg.lstsq(X_tr, y_use[tr_sl].ravel(), rcond=None)[0]

        t_res = (h_use[va_sl].ravel() - X_va @ beta_t).reshape(n_eval_games, n_half, pa_per_half - 1)
        y_res = (y_use[va_sl].ravel() - X_va @ beta_y).reshape(n_eval_games, n_half, pa_per_half - 1)

        # Sufficient statistics per game for ultra-fast Game-Clustered Bootstrap
        s_xx = np.sum(t_res * t_res, axis=(1, 2))
        s_xy = np.sum(t_res * y_res, axis=(1, 2))
        theta_hat = float(s_xy.sum() / (s_xx.sum() + 1e-12))
        thetas[r] = theta_hat

        # Game-Clustered Bootstrap (n_boot reps)
        b_idx = rng.integers(0, n_eval_games, size=(n_boot, n_eval_games))
        b_thetas = s_xy[b_idx].sum(axis=1) / (s_xx[b_idx].sum(axis=1) + 1e-12)
        lo, hi = np.percentile(b_thetas, [2.5, 97.5])
        ses[r] = float(np.std(b_thetas))
        if lo > 0.0 or hi < 0.0:
            reject_boot += 1
        if lo <= 0.0 <= hi:
            covered_zero += 1

        # Half-Inning Circular Shift Permutation (60 reps per MC iteration)
        n_p = 60
        p_thetas = np.empty(n_p, dtype=float)
        L = pa_per_half - 1
        for b in range(n_p):
            shifts = rng.integers(1, L, size=(n_eval_games, n_half))
            # Fast vectorized roll per (game, half)
            idx_l = (np.arange(L)[None, None, :] - shifts[:, :, None]) % L
            t_perm = np.take_along_axis(t_res, idx_l, axis=2)
            p_thetas[b] = float(np.sum(t_perm * y_res) / (np.sum(t_perm * t_perm) + 1e-12))
        p_val = float((np.sum(np.abs(p_thetas) >= abs(theta_hat)) + 1) / (n_p + 1))
        if p_val < 0.05:
            reject_perm += 1

    return {
        "n_rep": n_rep,
        "n_eval_games": n_eval_games,
        "fpr_or_power_boot_alpha05": float(reject_boot / n_rep),
        "fpr_or_power_perm_alpha05": float(reject_perm / n_rep),
        "ci95_coverage_of_zero": float(covered_zero / n_rep),
        "mean_theta": float(np.mean(thetas)),
        "empirical_sd_theta": float(np.std(thetas)),
        "mean_boot_se": float(np.mean(ses)),
    }


def compute_ess_and_power(pa: pd.DataFrame) -> Dict[str, object]:
    """Compute ICC, Design Effect (DEFF), Effective Sample Size (ESS), and required games for 80% power."""
    eval_pa = pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)].copy()
    n_games = int(eval_pa["game_pk"].nunique())

    def _icc_deff(df: pd.DataFrame, col: str) -> Dict[str, float]:
        sub = df.dropna(subset=[col])
        g_means = sub.groupby("game_pk")[col].agg(["mean", "count"])
        k_bar = float(g_means["count"].mean())
        grand = float(sub[col].mean())
        ss_b = float(np.sum(g_means["count"] * (g_means["mean"] - grand) ** 2))
        n_tot = len(sub)
        n_g = len(g_means)
        ms_b = ss_b / max(1, n_g - 1)
        ss_w = float(sub.groupby("game_pk")[col].apply(lambda s: ((s - s.mean()) ** 2).sum()).sum())
        ms_w = ss_w / max(1, n_tot - n_g)
        icc = max(0.0, (ms_b - ms_w) / (ms_b + (k_bar - 1.0) * ms_w + 1e-12))
        deff = 1.0 + (k_bar - 1.0) * icc
        ess = n_tot / deff
        return {"n_obs": n_tot, "n_games": n_g, "icc_game": icc, "deff": deff, "ess": ess}

    ess_reach = _icc_deff(eval_pa, "y_reach")
    ess_re24 = _icc_deff(eval_pa, "y_re24")
    ess_fps = _icc_deff(eval_pa, "a_first_pitch_swing")

    # Required games for 80% power (alpha=0.05, two-sided) at target effect sizes
    # For G-H08 (fps): sd ~ 0.47, target delta = 0.020 (2pp) or 0.015 (1.5pp)
    # For G-H06 (half-inning first_pa fps): ~12.1 observations/game
    # For G-H12 (3-2 count next PA): ~0.325 observations/game (448 / 1377 games)
    def _req_games(sd: float, delta: float, obs_per_game: float, deff: float, p_treat: float = 0.5) -> int:
        # N_eff_req = (2.80^2 * sd^2) / (p_treat * (1 - p_treat) * delta^2)
        n_eff_req = (7.84 * (sd ** 2)) / (p_treat * (1.0 - p_treat) * (delta ** 2))
        n_raw_req = n_eff_req * deff
        return int(np.ceil(n_raw_req / obs_per_game))

    return {
        "ess_y_reach": ess_reach,
        "ess_y_re24": ess_re24,
        "ess_a_first_pitch_swing": ess_fps,
        "required_games_80pct_power": {
            "G-H01_y_reach_delta_0.015": _req_games(0.466, 0.015, ess_reach["n_obs"] / n_games, ess_reach["deff"]),
            "G-H06_fps_delta_0.020": _req_games(0.466, 0.020, 16712 / n_games, ess_fps["deff"], p_treat=4544 / 16712),
            "G-H08_fps_delta_0.015": _req_games(0.466, 0.015, ess_fps["n_obs"] / n_games, ess_fps["deff"]),
            "G-H12_3_2_y_reach_delta_0.050": _req_games(0.466, 0.050, 448 / n_games, 1.0, p_treat=249 / 448),
            "G-H12_3_2_y_reach_delta_0.030": _req_games(0.466, 0.030, 448 / n_games, 1.0, p_treat=249 / 448),
        },
    }


def run_gh06_gh08_corrected_details(pa: pd.DataFrame, seed: int = 42) -> Dict[str, object]:
    """Re-estimate G-H06 & G-H08 with strict clean FPS, game-cluster bootstrap 95% CI, and BH-FDR."""
    eval_pa = pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)].copy()
    t05 = pd.read_csv(DATA_DIR / "table_05_approved_columns.csv", usecols=["game_pk", "at_bat_number", "bunt_attempt_flag"])
    eval_pa = eval_pa.merge(t05, on=["game_pk", "at_bat_number"], how="left")
    eval_pa["a_fps_strict"] = np.where(
        (eval_pa["bunt_attempt_flag"].fillna(0) == 0) & eval_pa["a_first_pitch_zone"].notna(),
        eval_pa["a_first_pitch_swing"],
        np.nan,
    )

    # 1. G-H06 half-inning exposure with game-clustered bootstrap CI on a_fps_strict
    eval_pa["had_risp"] = ((eval_pa["runner_bitmask_pre"] & 6) > 0).astype(int)
    half = (
        eval_pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False)
        .agg(half_runs=("runs_scored", "sum"), max_risp=("had_risp", "max"))
        .reset_index()
    )
    half["half_idx"] = half["inning"] * 2 + (half["inning_topbot"] == "Bot").astype(int)
    half = half.sort_values(["game_pk", "half_idx"]).reset_index(drop=True)
    half["prev_half_runs"] = half.groupby("game_pk")["half_runs"].shift(1)
    half["prev_half_risp"] = half.groupby("game_pk")["max_risp"].shift(1)
    zero_def = half[half["prev_half_runs"] == 0].copy()
    zero_def["risp_escape"] = zero_def["prev_half_risp"].astype(int)

    first_pa = eval_pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False).first().reset_index()
    m = first_pa.merge(
        zero_def[["game_pk", "inning", "inning_topbot", "risp_escape"]],
        on=["game_pk", "inning", "inning_topbot"],
        how="inner",
    ).sort_values(["game_date", "game_pk", "at_bat_number"]).reset_index(drop=True)

    # Forward residualize a_fps_strict on S+X using 4 chronological blocks
    games_ord = m[["game_pk", "game_date"]].drop_duplicates().sort_values(["game_date", "game_pk"])
    games_ord["time_block"] = pd.qcut(np.arange(len(games_ord)), q=4, labels=[0, 1, 2, 3]).astype(int)
    m = m.merge(games_ord[["game_pk", "time_block"]], on="game_pk", how="left")

    sub6 = m.dropna(subset=["a_fps_strict"]).copy()
    X6 = sub6[["inning", "score_diff_pre", "prior_batter_reach", "prior_pitcher_reach"]].to_numpy(dtype=float)
    y6 = sub6["a_fps_strict"].to_numpy(dtype=float)
    y6_res = np.full(len(sub6), np.nan)
    for blk in [1, 2, 3]:
        tr = (sub6["time_block"] < blk).to_numpy()
        va = (sub6["time_block"] == blk).to_numpy()
        mod = HistGradientBoostingRegressor(max_depth=3, max_iter=50, random_state=seed).fit(X6[tr], y6[tr])
        y6_res[va] = y6[va] - mod.predict(X6[va])
    sub6["y_res"] = y6_res
    sub6_eval = sub6.dropna(subset=["y_res"]).copy()
    d6, lo6, hi6 = _game_cluster_ci(sub6_eval, "y_res", "risp_escape", n_boot=400, seed=seed)
    se6 = (hi6 - lo6) / 3.92
    from scipy.stats import norm
    p6 = float(2.0 * (1.0 - norm.cdf(abs(d6) / (se6 + 1e-12))))

    # 2. G-H08 Forward DML game-cluster bootstrap CI on a_fps_strict
    eval_pa = eval_pa.sort_values(["game_date", "game_pk", "at_bat_number"]).reset_index(drop=True)
    games_e = eval_pa[["game_pk", "game_date"]].drop_duplicates().sort_values(["game_date", "game_pk"])
    games_e["time_block"] = pd.qcut(np.arange(len(games_e)), q=4, labels=[0, 1, 2, 3]).astype(int)
    eval_pa = eval_pa.merge(games_e[["game_pk", "time_block"]], on="game_pk", how="left")

    grp = eval_pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False)
    eval_pa["h_prev3_re24"] = grp["y_re24"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    work = eval_pa[(eval_pa["time_block"] >= 1) & eval_pa["h_prev3_re24"].notna() & eval_pa["a_fps_strict"].notna()].reset_index(drop=True)

    t_res = np.zeros(len(work))
    y_res = np.zeros(len(work))
    for blk in [1, 2, 3]:
        tr_df = eval_pa[(eval_pa["time_block"] < blk) & eval_pa["h_prev3_re24"].notna() & eval_pa["a_fps_strict"].notna()]
        va_m = (work["time_block"] == blk).to_numpy()
        mt = HistGradientBoostingRegressor(max_depth=4, max_iter=70, random_state=seed).fit(
            tr_df[SX_COLS].to_numpy(dtype=float), tr_df["h_prev3_re24"].to_numpy(dtype=float)
        )
        my = HistGradientBoostingRegressor(max_depth=4, max_iter=70, random_state=seed).fit(
            tr_df[SX_COLS].to_numpy(dtype=float), tr_df["a_fps_strict"].to_numpy(dtype=float)
        )
        t_res[va_m] = work.loc[va_m, "h_prev3_re24"].to_numpy(dtype=float) - mt.predict(work.loc[va_m, SX_COLS].to_numpy(dtype=float))
        y_res[va_m] = work.loc[va_m, "a_fps_strict"].to_numpy(dtype=float) - my.predict(work.loc[va_m, SX_COLS].to_numpy(dtype=float))

    work["s_xx"] = t_res * t_res
    work["s_xy"] = t_res * y_res
    g_agg = work.groupby("game_pk")[["s_xx", "s_xy"]].sum()
    sxx_g = g_agg["s_xx"].to_numpy()
    sxy_g = g_agg["s_xy"].to_numpy()
    theta8 = float(sxy_g.sum() / (sxx_g.sum() + 1e-12))
    rng = np.random.default_rng(seed)
    b_idx = rng.integers(0, len(g_agg), size=(400, len(g_agg)))
    b_thetas = sxy_g[b_idx].sum(axis=1) / (sxx_g[b_idx].sum(axis=1) + 1e-12)
    lo8, hi8 = np.percentile(b_thetas, [2.5, 97.5])
    se8 = float(np.std(b_thetas))
    p8 = float(2.0 * (1.0 - norm.cdf(abs(theta8) / (se8 + 1e-12))))

    qs = bh_fdr([p6, p8, 1.0, 1.0, 0.27, 0.31, 0.92])
    return {
        "G-H06_fwd_strict_fps": {
            "exposure_unit": "Half-inning (RISP 0-run escape vs normal 0-run)",
            "n_obs": int(len(sub6_eval)),
            "n_games": int(sub6_eval["game_pk"].nunique()),
            "adj_diff": d6,
            "boot_ci95": [lo6, hi6],
            "p_boot": p6,
            "q_bh_7tests": qs[0],
        },
        "G-H08_fwd_strict_fps": {
            "exposure_unit": "Completed PA (past 3-PA RE24 mean within half-inning)",
            "n_obs": int(len(work)),
            "n_games": int(len(g_agg)),
            "fwd_dml_theta": theta8,
            "boot_ci95": [float(lo8), float(hi8)],
            "p_boot": p8,
            "q_bh_7tests": qs[1],
        },
    }


def main() -> None:
    print("1. Running 2,000-rep independent Monte Carlo calibration (S01, S09, S10, S02)...")
    mc = {
        "S01_null_120g": fast_mc_calibration("S01_null", n_rep=2000, n_games=120),
        "S01_null_600g": fast_mc_calibration("S01_null", n_rep=2000, n_games=600),
        "S09_dayform_120g": fast_mc_calibration("S09_dayform", n_rep=2000, n_games=120),
        "S10_fatigue_120g": fast_mc_calibration("S10_fatigue", n_rep=2000, n_games=120),
        "S02_short_true_120g": fast_mc_calibration("S02_short_true", n_rep=2000, n_games=120),
        "S02_short_true_600g": fast_mc_calibration("S02_short_true", n_rep=2000, n_games=600),
    }

    print("2. Loading 2026_train for ESS/MDE and G-H06/G-H08 corrected details...")
    pa, _ = load_2026_train()
    ess = compute_ess_and_power(pa)
    gh06_08 = run_gh06_gh08_corrected_details(pa, seed=42)

    out = {
        "mc_calibration_2000rep": mc,
        "ess_and_required_games": ess,
        "gh06_gh08_corrected": gh06_08,
    }
    out_path = ROOT / "output/g_correction_final_metrics_v1.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"Saved G-Correction-Final metrics to {out_path}")


if __name__ == "__main__":
    main()
