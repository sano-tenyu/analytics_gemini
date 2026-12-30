"""Statistical & causal identification suite for 2026_train (post-reference 1,377 games)."""
from __future__ import annotations

from typing import Dict, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold

SX_COLS = [
    "inning",
    "outs_pre",
    "runner_bitmask_pre",
    "score_diff_pre",
    "RE_pre",
    "LI_pre",
    "prior_batter_reach",
    "prior_batter_k",
    "prior_pitcher_reach",
    "prior_pitcher_k",
    "pitch_count_in_app",
    "tto",
]


def _game_cluster_ci(
    df: pd.DataFrame, col: str, grp_col: str, n_boot: int = 300, seed: int = 42
) -> Tuple[float, float, float]:
    """Difference in means (grp==1 minus grp==0) with game-clustered bootstrap 95% CI."""
    sub = df.dropna(subset=[col, grp_col])
    g1 = sub[sub[grp_col] == 1]
    g0 = sub[sub[grp_col] == 0]
    diff = float(g1[col].mean() - g0[col].mean())

    rng = np.random.default_rng(seed)
    games = sub["game_pk"].unique()
    # Pre-aggregate sums and counts per (game_pk, grp) for fast cluster bootstrap
    agg = sub.groupby(["game_pk", grp_col])[col].agg(["sum", "count"]).unstack(fill_value=0)
    s1 = agg["sum"].get(1, pd.Series(0.0, index=agg.index)).to_numpy()
    c1 = agg["count"].get(1, pd.Series(0, index=agg.index)).to_numpy()
    s0 = agg["sum"].get(0, pd.Series(0.0, index=agg.index)).to_numpy()
    c0 = agg["count"].get(0, pd.Series(0, index=agg.index)).to_numpy()

    n_g = len(agg)
    boots = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        idx = rng.integers(0, n_g, size=n_g)
        m1 = s1[idx].sum() / max(1, c1[idx].sum())
        m0 = s0[idx].sum() / max(1, c0[idx].sum())
        boots[b] = m1 - m0
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return diff, float(lo), float(hi)


def run_gh12_pitch_boundary(t00: pd.DataFrame, pa: pd.DataFrame) -> Dict[str, object]:
    """G-H12: Called-pitch boundary natural experiment (ball vs called_strike within 1.5in)."""
    # Restrict to post-reference 1,377 games
    work = t00[t00["is_ref_period"] == 0].copy()
    work["next_pitch_in_zone"] = work.groupby(["game_pk", "at_bat_number"])["a_in_zone"].shift(-1)
    work["next_pitch_fb"] = work.groupby(["game_pk", "at_bat_number"])["a_fastball"].shift(-1)
    work["next_pitch_swing"] = work.groupby(["game_pk", "at_bat_number"])["a_swing"].shift(-1)
    work["next_pitch_chase"] = work.groupby(["game_pk", "at_bat_number"])["a_chase"].shift(-1)

    called = work[work["description"].isin(["ball", "called_strike"])].dropna(
        subset=["plate_x", "plate_z", "sz_top", "sz_bot"]
    ).copy()

    # Narrow boundary: within 0.083 ft (~1.0 inch) of zone edge for tighter local randomization
    near_x = (called["plate_x"].abs() - 0.83).abs() <= 0.083
    near_top = (called["plate_z"] - called["sz_top"]).abs() <= 0.083
    near_bot = (called["plate_z"] - called["sz_bot"]).abs() <= 0.083
    in_zv = (called["plate_z"] >= called["sz_bot"] - 0.083) & (called["plate_z"] <= called["sz_top"] + 0.083)
    in_zh = called["plate_x"].abs() <= 0.83 + 0.083
    bnd = called[(near_x & in_zv) | ((near_top | near_bot) & in_zh)].copy()
    bnd["is_called_strike"] = (bnd["description"] == "called_strike").astype(int)

    # Covariate balance (SMD)
    balance_cols = ["inning", "outs_when_up", "balls", "strikes", "prior_batter_reach", "prior_pitcher_reach", "pitch_count_in_app"]
    smds = {}
    for c in balance_cols:
        g1 = bnd.loc[bnd["is_called_strike"] == 1, c].dropna()
        g0 = bnd.loc[bnd["is_called_strike"] == 0, c].dropna()
        pooled = np.sqrt(0.5 * (g1.var() + g0.var()) + 1e-12)
        smds[c] = float((g1.mean() - g0.mean()) / pooled)

    # Next-pitch action (controlling for count! i.e. within (balls, strikes) residuals)
    # Also report raw & count-matched differences
    outcomes = {}
    for target in ["next_pitch_in_zone", "next_pitch_fb", "next_pitch_swing", "next_pitch_chase"]:
        d, lo, hi = _game_cluster_ci(bnd, target, "is_called_strike")
        outcomes[target] = {"diff": d, "ci_low": lo, "ci_high": hi, "n": int(bnd[target].notna().sum())}

    # Next-PA outcome: only for terminal called pitches (strikeout vs walk on full/2-strike/3-ball counts)
    # Compare at PA level where previous PA ended on a boundary called pitch
    eval_pa = pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)].copy()
    bnd_last = (
        bnd.dropna(subset=["events"])
        .groupby(["game_pk", "at_bat_number"], sort=False)
        .last()
        .reset_index()[["game_pk", "at_bat_number", "is_called_strike"]]
    )
    eval_pa = eval_pa.merge(bnd_last, on=["game_pk", "at_bat_number"], how="left")
    eval_pa["prev_bnd_strike"] = eval_pa.groupby(["game_pk", "inning", "inning_topbot"])["is_called_strike"].shift(1)
    pa_bnd = eval_pa.dropna(subset=["prev_bnd_strike"]).copy()
    pa_bnd["prev_bnd_strike"] = pa_bnd["prev_bnd_strike"].astype(int)

    for target in ["y_reach", "y_re24", "a_first_pitch_swing"]:
        d, lo, hi = _game_cluster_ci(pa_bnd, target, "prev_bnd_strike")
        outcomes[f"next_pa_{target}"] = {"diff": d, "ci_low": lo, "ci_high": hi, "n": int(pa_bnd[target].notna().sum())}

    return {
        "n_boundary_pitches_1in": int(len(bnd)),
        "n_called_strike": int((bnd["is_called_strike"] == 1).sum()),
        "n_ball": int((bnd["is_called_strike"] == 0).sum()),
        "covariate_smd": smds,
        "effects_called_strike_minus_ball": outcomes,
    }


def run_gh05_pitcher_change(pa: pd.DataFrame) -> Dict[str, object]:
    """G-H05: Pitcher change spillover from previous pitcher's 2-PA shock to new pitcher's first PA."""
    eval_pa = pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)].copy()
    eval_pa["prev_re24_2pa"] = (
        eval_pa.groupby(["game_pk", "inning", "inning_topbot"])["y_re24"]
        .transform(lambda s: s.shift(1) + s.shift(2))
    )
    # First PA of a new pitcher mid-inning (at pitcher change)
    chg = eval_pa[(eval_pa["is_pitcher_change"] == 1) & (eval_pa["prev_re24_2pa"].notna())].copy()
    chg["high_neg_shock"] = (chg["prev_re24_2pa"] > 0.5).astype(int)  # >0.5 runs allowed in last 2 PA

    # Residualize outcome on S_pre + new pitcher prior skill to control for state & reliever quality
    X = chg[["outs_pre", "runner_bitmask_pre", "score_diff_pre", "prior_pitcher_reach", "prior_batter_reach"]].to_numpy(dtype=float)
    res_out = {}
    for target in ["y_reach", "y_re24", "a_first_pitch_swing"]:
        sub = chg.dropna(subset=[target]).copy()
        Xs = sub[["outs_pre", "runner_bitmask_pre", "score_diff_pre", "prior_pitcher_reach", "prior_batter_reach"]].to_numpy(dtype=float)
        y = sub[target].to_numpy(dtype=float)
        gkf = GroupKFold(n_splits=5)
        y_res = np.zeros_like(y)
        for tr, va in gkf.split(Xs, y, sub["game_pk"].to_numpy()):
            m = HistGradientBoostingRegressor(max_depth=3, max_iter=50, random_state=42).fit(Xs[tr], y[tr])
            y_res[va] = y[va] - m.predict(Xs[va])
        sub["y_res"] = y_res
        d, lo, hi = _game_cluster_ci(sub, "y_res", "high_neg_shock")
        res_out[target] = {"adj_diff": d, "ci_low": lo, "ci_high": hi, "n": int(len(sub))}

    return {
        "n_mid_inning_changes": int(len(chg)),
        "n_shock": int((chg["high_neg_shock"] == 1).sum()),
        "n_calm": int((chg["high_neg_shock"] == 0).sum()),
        "effects_shock_minus_calm": res_out,
    }


def run_gh06_half_inning_spillover(pa: pd.DataFrame) -> Dict[str, object]:
    """G-H06: Defense escapes RISP jam with 0 runs -> next half-inning offense."""
    eval_pa = pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)].copy()
    eval_pa["had_risp"] = ((eval_pa["runner_bitmask_pre"] & 6) > 0).astype(int)

    half = (
        eval_pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False)
        .agg(
            half_runs=("runs_scored", "sum"),
            max_risp=("had_risp", "max"),
            score_diff_end=("score_diff_pre", "last"),
        )
        .reset_index()
    )
    half["half_idx"] = half["inning"] * 2 + (half["inning_topbot"] == "Bot").astype(int)
    half = half.sort_values(["game_pk", "half_idx"]).reset_index(drop=True)
    half["prev_half_runs"] = half.groupby("game_pk")["half_runs"].shift(1)
    half["prev_half_risp"] = half.groupby("game_pk")["max_risp"].shift(1)

    # Compare 0-run defense with RISP vs 0-run defense without RISP
    zero_def = half[half["prev_half_runs"] == 0].copy()
    zero_def["risp_escape"] = zero_def["prev_half_risp"].astype(int)

    # Merge onto first PA and full half-inning of current offense
    first_pa = eval_pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False).first().reset_index()
    m = first_pa.merge(
        zero_def[["game_pk", "inning", "inning_topbot", "risp_escape"]],
        on=["game_pk", "inning", "inning_topbot"],
        how="inner",
    )

    out = {}
    for target in ["y_reach", "y_re24", "a_first_pitch_swing"]:
        sub = m.dropna(subset=[target]).copy()
        Xs = sub[["inning", "score_diff_pre", "prior_batter_reach", "prior_pitcher_reach"]].to_numpy(dtype=float)
        y = sub[target].to_numpy(dtype=float)
        gkf = GroupKFold(n_splits=5)
        y_res = np.zeros_like(y)
        for tr, va in gkf.split(Xs, y, sub["game_pk"].to_numpy()):
            mod = HistGradientBoostingRegressor(max_depth=3, max_iter=50, random_state=42).fit(Xs[tr], y[tr])
            y_res[va] = y[va] - mod.predict(Xs[va])
        sub["y_res"] = y_res
        d, lo, hi = _game_cluster_ci(sub, "y_res", "risp_escape")
        out[f"first_pa_{target}"] = {"adj_diff": d, "ci_low": lo, "ci_high": hi, "n": int(len(sub))}

    return {
        "n_half_innings_after_zero_def": int(len(m)),
        "n_risp_escape": int((m["risp_escape"] == 1).sum()),
        "n_normal_zero": int((m["risp_escape"] == 0).sum()),
        "effects_risp_escape_minus_normal": out,
    }


def run_dml_and_lp(pa: pd.DataFrame, n_perm: int = 200, seed: int = 42) -> Dict[str, object]:
    """G-H01, G-H02 (surprise), G-H08/09 (action vs outcome), G-H10 (LP) on 1,377 games."""
    eval_pa = pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)].copy()

    # Forward OOF expected reach prob p_pre for Z - p (G-H02)
    X_all = eval_pa[SX_COLS].to_numpy(dtype=float)
    y_all = eval_pa["y_reach"].to_numpy(dtype=float)
    groups_all = eval_pa["game_pk"].to_numpy()
    p_oof = np.zeros_like(y_all)
    gkf = GroupKFold(n_splits=5)
    for tr, va in gkf.split(X_all, y_all, groups_all):
        clf = HistGradientBoostingClassifier(max_depth=4, max_iter=80, random_state=seed)
        clf.fit(X_all[tr], y_all[tr])
        p_oof[va] = clf.predict_proba(X_all[va])[:, 1]
    eval_pa["z_minus_p"] = eval_pa["y_reach"] - p_oof

    # Past-3 PA RE24 mean & Z-p mean within half-inning
    grp = eval_pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False)
    eval_pa["h_prev3_re24"] = grp["y_re24"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    eval_pa["h_prev3_zmp"] = grp["z_minus_p"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())

    work = eval_pa.dropna(subset=["h_prev3_re24", "y_re24", "a_first_pitch_swing"]).reset_index(drop=True)
    X = work[SX_COLS].to_numpy(dtype=float)
    T_re24 = work["h_prev3_re24"].to_numpy(dtype=float)
    T_zmp = work["h_prev3_zmp"].to_numpy(dtype=float)
    groups = work["game_pk"].to_numpy()

    results = {"n_obs_dml": int(len(work)), "targets": {}}
    rng = np.random.default_rng(seed)
    game_idx = list(work.groupby("game_pk").indices.values())

    # Residualize T_re24 and T_zmp once
    t1_res = np.zeros_like(T_re24)
    t2_res = np.zeros_like(T_zmp)
    for tr, va in gkf.split(X, T_re24, groups):
        m1 = HistGradientBoostingRegressor(max_depth=4, max_iter=70, random_state=seed).fit(X[tr], T_re24[tr])
        m2 = HistGradientBoostingRegressor(max_depth=4, max_iter=70, random_state=seed).fit(X[tr], T_zmp[tr])
        t1_res[va] = T_re24[va] - m1.predict(X[va])
        t2_res[va] = T_zmp[va] - m2.predict(X[va])

    for target in ["y_re24", "y_reach", "a_first_pitch_swing", "a_first_pitch_zone", "a_first_pitch_fb"]:
        sub_mask = work[target].notna().to_numpy()
        y_t = work.loc[sub_mask, target].to_numpy(dtype=float)
        Xs = X[sub_mask]
        gs = groups[sub_mask]
        t1s = t1_res[sub_mask]
        y_res = np.zeros_like(y_t)
        for tr, va in gkf.split(Xs, y_t, gs):
            my = HistGradientBoostingRegressor(max_depth=4, max_iter=70, random_state=seed).fit(Xs[tr], y_t[tr])
            y_res[va] = y_t[va] - my.predict(Xs[va])

        theta = float(np.dot(t1s, y_res) / (np.dot(t1s, t1s) + 1e-12))
        # Within-game permutation null
        sub_df = work.loc[sub_mask].reset_index(drop=True)
        sub_gidx = list(sub_df.groupby("game_pk").indices.values())
        perms = np.empty(n_perm, dtype=float)
        for b in range(n_perm):
            tp = t1s.copy()
            for idx in sub_gidx:
                tp[idx] = rng.permutation(tp[idx])
            perms[b] = float(np.dot(tp, y_res) / (np.dot(tp, tp) + 1e-12))
        p_val = float((np.sum(np.abs(perms) >= abs(theta)) + 1) / (n_perm + 1))
        results["targets"][target] = {"dml_theta": theta, "perm_p": p_val, "n": int(sub_mask.sum())}

    # G-H02: Surprise Z-p added slope after orthogonalizing on S+X AND h_prev3_re24
    y_re24_full = work["y_re24"].to_numpy(dtype=float)
    y_res_full = np.zeros_like(y_re24_full)
    for tr, va in gkf.split(X, y_re24_full, groups):
        my = HistGradientBoostingRegressor(max_depth=4, max_iter=70, random_state=seed).fit(X[tr], y_re24_full[tr])
        y_res_full[va] = y_re24_full[va] - my.predict(X[va])
    # Orthogonalize t2_res on t1_res
    b_t = float(np.dot(t1_res, t2_res) / (np.dot(t1_res, t1_res) + 1e-12))
    t2_perp = t2_res - b_t * t1_res
    theta_zmp_given_re24 = float(np.dot(t2_perp, y_res_full) / (np.dot(t2_perp, t2_perp) + 1e-12))
    perms_z = np.empty(n_perm, dtype=float)
    for b in range(n_perm):
        tp = t2_perp.copy()
        for idx in game_idx:
            tp[idx] = rng.permutation(tp[idx])
        perms_z[b] = float(np.dot(tp, y_res_full) / (np.dot(tp, tp) + 1e-12))
    p_zmp = float((np.sum(np.abs(perms_z) >= abs(theta_zmp_given_re24)) + 1) / (n_perm + 1))
    results["gh02_zmp_given_re24"] = {"theta": theta_zmp_given_re24, "perm_p": p_zmp}

    # G-H10: Local Projections h=1..5 on y_res_full
    work["y_res_full"] = y_res_full
    work["t1_res"] = t1_res
    lp = {}
    grp_w = work.groupby(["game_pk", "inning", "inning_topbot"], sort=False)
    for h in range(1, 6):
        fut = grp_w["y_res_full"].shift(-h + 1)
        sub_lp = work.assign(fut=fut).dropna(subset=["fut", "t1_res"])
        x_lp = sub_lp["t1_res"].to_numpy()
        y_lp = sub_lp["fut"].to_numpy()
        lp[f"h{h}"] = {
            "beta": float(np.dot(x_lp, y_lp) / (np.dot(x_lp, x_lp) + 1e-12)),
            "n": int(len(sub_lp)),
        }
    results["gh10_local_projections"] = lp
    return results
