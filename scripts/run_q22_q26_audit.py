"""Q22-Q26 Limited Correction & Verification Audit (no new exploration)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy.stats import norm
from scipy.stats import t as t_dist
from sklearn.ensemble import HistGradientBoostingRegressor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_emp.features import DATA_DIR, load_2026_train
from g_emp.statistical import SX_COLS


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


def cr1_slope_inference(t_res: np.ndarray, y_res: np.ndarray, game_pks: np.ndarray) -> Dict[str, float]:
    """Compute OLS slope on orthogonalized residuals with CR1 game-clustered sandwich SE and t_{G-1}."""
    df = pd.DataFrame({"g": game_pks, "t": t_res, "y": y_res})
    s_xx = df.groupby("g")["t"].apply(lambda s: float(np.sum(s * s))).sum()
    s_xy = df.groupby("g").apply(lambda d: float(np.sum(d["t"] * d["y"])), include_groups=False).sum()
    theta = float(s_xy / (s_xx + 1e-12))

    df["e"] = df["y"] - theta * df["t"]
    score_g = df.groupby("g").apply(lambda d: float(np.sum(d["t"] * d["e"])), include_groups=False).to_numpy()
    G = len(score_g)
    var_cr1 = (G / max(1, G - 1)) * float(np.sum(score_g ** 2)) / ((s_xx + 1e-12) ** 2)
    se_cr1 = float(np.sqrt(var_cr1))
    t_stat = float(theta / (se_cr1 + 1e-12))
    p_cr1 = float(2.0 * (1.0 - t_dist.cdf(abs(t_stat), df=G - 1)))
    t_crit = float(t_dist.ppf(0.975, df=G - 1))
    return {
        "n_obs": int(len(df)),
        "n_games": int(G),
        "theta": theta,
        "se_cr1": se_cr1,
        "ci95_cr1": [theta - t_crit * se_cr1, theta + t_crit * se_cr1],
        "t_stat": t_stat,
        "p_cr1": p_cr1,
    }


def cr1_diff_inference(y_res: np.ndarray, grp: np.ndarray, game_pks: np.ndarray) -> Dict[str, float]:
    """Compute difference in means (grp==1 - grp==0) on residualized Y with CR1 sandwich SE and t_{G-1}."""
    # Equivalent to regressing y_res on [1, grp] with game_pk clustering
    df = pd.DataFrame({"g": game_pks, "grp": grp.astype(float), "y": y_res})
    mu1 = float(df.loc[df["grp"] == 1.0, "y"].mean())
    mu0 = float(df.loc[df["grp"] == 0.0, "y"].mean())
    diff = mu1 - mu0

    # Demean grp so slope on demeaned grp equals diff
    p_bar = float(df["grp"].mean())
    t_centered = df["grp"] - p_bar
    s_xx = float(np.sum(t_centered ** 2))
    # Residuals from group means
    e = df["y"] - np.where(df["grp"] == 1.0, mu1, mu0)
    df["te"] = t_centered * e
    score_g = df.groupby("g")["te"].sum().to_numpy()
    G = len(score_g)
    var_cr1 = (G / max(1, G - 1)) * float(np.sum(score_g ** 2)) / ((s_xx + 1e-12) ** 2)
    se_cr1 = float(np.sqrt(var_cr1))
    t_stat = float(diff / (se_cr1 + 1e-12))
    p_cr1 = float(2.0 * (1.0 - t_dist.cdf(abs(t_stat), df=G - 1)))
    t_crit = float(t_dist.ppf(0.975, df=G - 1))
    return {
        "n_obs": int(len(df)),
        "n_games": int(G),
        "diff": diff,
        "se_cr1": se_cr1,
        "ci95_cr1": [diff - t_crit * se_cr1, diff + t_crit * se_cr1],
        "t_stat": t_stat,
        "p_cr1": p_cr1,
    }


def main() -> None:
    print("Loading 2026_train for Q22-Q26 audit...")
    pa, _ = load_2026_train()
    t05 = pd.read_csv(DATA_DIR / "table_05_approved_columns.csv", usecols=["game_pk", "at_bat_number", "bunt_attempt_flag"])
    eval_pa = (
        pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)]
        .merge(t05, on=["game_pk", "at_bat_number"], how="left")
        .sort_values(["game_date", "game_pk", "at_bat_number"])
        .reset_index(drop=True)
    )
    eval_pa["a_fps_strict"] = np.where(
        (eval_pa["bunt_attempt_flag"].fillna(0) == 0) & eval_pa["a_first_pitch_zone"].notna(),
        eval_pa["a_first_pitch_swing"],
        np.nan,
    )

    games_ord = eval_pa[["game_pk", "game_date"]].drop_duplicates().sort_values(["game_date", "game_pk"])
    games_ord["time_block"] = pd.qcut(np.arange(len(games_ord)), q=4, labels=[0, 1, 2, 3]).astype(int)
    eval_pa = eval_pa.merge(games_ord[["game_pk", "time_block"]], on="game_pk", how="left")

    grp = eval_pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False)
    eval_pa["h_prev3_re24"] = grp["y_re24"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())

    # Q22: CR1 on 2026_train for G-H01 (y_re24, y_reach) and G-H08 (a_fps_strict)
    q22_results = {}
    for name, target in [("G-H01_y_re24", "y_re24"), ("G-H01_y_reach", "y_reach"), ("G-H08_a_fps_strict", "a_fps_strict")]:
        work = eval_pa[(eval_pa["time_block"] >= 1) & eval_pa["h_prev3_re24"].notna() & eval_pa[target].notna()].reset_index(drop=True)
        t_res = np.zeros(len(work))
        y_res = np.zeros(len(work))
        for blk in [1, 2, 3]:
            tr_df = eval_pa[(eval_pa["time_block"] < blk) & eval_pa["h_prev3_re24"].notna() & eval_pa[target].notna()]
            va_m = (work["time_block"] == blk).to_numpy()
            mt = HistGradientBoostingRegressor(max_depth=4, max_iter=70, random_state=42).fit(
                tr_df[SX_COLS].to_numpy(dtype=float), tr_df["h_prev3_re24"].to_numpy(dtype=float)
            )
            my = HistGradientBoostingRegressor(max_depth=4, max_iter=70, random_state=42).fit(
                tr_df[SX_COLS].to_numpy(dtype=float), tr_df[target].to_numpy(dtype=float)
            )
            t_res[va_m] = work.loc[va_m, "h_prev3_re24"].to_numpy(dtype=float) - mt.predict(work.loc[va_m, SX_COLS].to_numpy(dtype=float))
            y_res[va_m] = work.loc[va_m, target].to_numpy(dtype=float) - my.predict(work.loc[va_m, SX_COLS].to_numpy(dtype=float))
        q22_results[name] = cr1_slope_inference(t_res, y_res, work["game_pk"].to_numpy())

    # Q22: CR1 on 2026_train for G-H06 (a_fps_strict & y_reach)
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

    for name, target in [("G-H06_a_fps_strict", "a_fps_strict"), ("G-H06_y_reach", "y_reach")]:
        sub = m.dropna(subset=[target]).reset_index(drop=True)
        X6 = sub[["inning", "score_diff_pre", "prior_batter_reach", "prior_pitcher_reach"]].to_numpy(dtype=float)
        y6 = sub[target].to_numpy(dtype=float)
        y6_res = np.full(len(sub), np.nan)
        for blk in [1, 2, 3]:
            tr_m = (sub["time_block"] < blk).to_numpy()
            va_m = (sub["time_block"] == blk).to_numpy()
            mod = HistGradientBoostingRegressor(max_depth=3, max_iter=50, random_state=42).fit(X6[tr_m], y6[tr_m])
            y6_res[va_m] = y6[va_m] - mod.predict(X6[va_m])
        valid_m = ~np.isnan(y6_res)
        q22_results[name] = cr1_diff_inference(
            y6_res[valid_m], sub.loc[valid_m, "risp_escape"].to_numpy(), sub.loc[valid_m, "game_pk"].to_numpy()
        )

    # Q23: Audit the hardcoded literals [1.0, 1.0, 0.27, 0.31, 0.92] vs exact computed p-values!
    emp = json.loads((ROOT / "output/g_empirical_metrics_2026train_v1.json").read_text())
    gh12_cm = json.loads((ROOT / "output/g_gh12_count_matched_v1.json").read_text())

    # Exact p-values reconstructed from original JSON CIs (normal approx from boot CI) and exact CR1 p-values
    gh05_ci = emp["gh05_pitcher_change"]["effects_shock_minus_calm"]["y_reach"]
    gh05_se = (gh05_ci["ci_high"] - gh05_ci["ci_low"]) / 3.92
    gh05_p_exact = float(2.0 * (1.0 - norm.cdf(abs(gh05_ci["adj_diff"]) / gh05_se)))

    gh06_orig_ci = emp["gh06_half_inning"]["effects_risp_escape_minus_normal"]["first_pa_y_reach"]
    gh06_orig_se = (gh06_orig_ci["ci_high"] - gh06_orig_ci["ci_low"]) / 3.92
    gh06_orig_p_exact = float(2.0 * (1.0 - norm.cdf(abs(gh06_orig_ci["adj_diff"]) / gh06_orig_se)))

    gh12_32 = gh12_cm["next_pa_full_count_3_2_only"]["y_reach"]
    gh12_32_se = (gh12_32["ci_high"] - gh12_32["ci_low"]) / 3.92
    gh12_32_p_exact = float(2.0 * (1.0 - norm.cdf(abs(gh12_32["diff"]) / gh12_32_se)))

    # Recompute BH-FDR using exact computed p-values (CR1 for forward DML & G-H06, exact JSON-derived for G-H05 & G-H12 3-2)
    exact_family = [
        ("G-H01_y_re24_cr1", q22_results["G-H01_y_re24"]["p_cr1"], 1.0),
        ("G-H01_y_reach_cr1", q22_results["G-H01_y_reach"]["p_cr1"], 1.0),
        ("G-H08_a_fps_strict_cr1", q22_results["G-H08_a_fps_strict"]["p_cr1"], None),
        ("G-H06_a_fps_strict_cr1", q22_results["G-H06_a_fps_strict"]["p_cr1"], None),
        ("G-H06_y_reach_cr1", q22_results["G-H06_y_reach"]["p_cr1"], 0.27),
        ("G-H05_y_reach_orig_ci", gh05_p_exact, 0.31),
        ("G-H12_3_2_y_reach_orig_ci", gh12_32_p_exact, 0.92),
    ]
    q_exact = bh_fdr([x[1] for x in exact_family])
    q23_table = [
        {"test": name, "p_exact_computed": p_ex, "old_hardcoded_literal": lit, "q_bh_recomputed": q_val}
        for (name, p_ex, lit), q_val in zip(exact_family, q_exact)
    ]

    # Q25: Verify DL LogLoss signs directly from saved JSONs
    cor = json.loads((ROOT / "output/g_correction_metrics_v1.json").read_text())
    dl_emp = emp["dl_y_reach"]["summary"]
    dl_fwd = cor["forward_dl_and_cka"]["summary"]
    q25_dl_check = {
        "groupkfold_y_reach": {
            "ll_m05_trf": dl_emp["ll_m05_trf"]["mean"],
            "ll_m06_shuf": dl_emp["ll_m06_shuf"]["mean"],
            "loss_diff_m05_minus_m06": dl_emp["ll_m05_trf"]["mean"] - dl_emp["ll_m06_shuf"]["mean"],
            "loss_improvement_m06_minus_m05": dl_emp["delta_trf_vs_m06"]["mean"],
        },
        "forward_split_y_reach": {
            "ll_m05_trf": dl_fwd["ll_m05_trf"]["mean"],
            "ll_m06_nonpad_shuf": dl_fwd["ll_m06_nonpad_shuf"]["mean"],
            "loss_diff_m05_minus_m06": dl_fwd["ll_m05_trf"]["mean"] - dl_fwd["ll_m06_nonpad_shuf"]["mean"],
            "loss_improvement_m06_minus_m05": dl_fwd["delta_trf_vs_m06"]["mean"],
        },
    }

    out = {
        "q22_cr1_on_2026train": q22_results,
        "q23_bh_fdr_recomputed": q23_table,
        "q23_old_gh06_orig_p_check": gh06_orig_p_exact,
        "q25_dl_sign_verification": q25_dl_check,
    }
    out_path = ROOT / "output/g_q22_q26_audit_v1.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
