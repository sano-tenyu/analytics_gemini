"""Statistical & causal identification track for G-Simulation."""
from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold

from .contract import assert_no_velocity_columns

STATE_AND_LOAD_COLS = [
    "outs_pre",
    "runner_bitmask_pre",
    "score_diff_pre",
    "li_pre",
    "prior_batter_skill",
    "prior_pitcher_skill",
    "pitch_count_in_app",
    "tto",
]


def build_lag_features(df: pd.DataFrame) -> pd.DataFrame:
    """Construct strictly causal past-only features (no future leak, no velocity)."""
    out = df.copy()
    grp = out.groupby(["game_pk", "inning_topbot"], sort=False)
    out["h_prev1_y"] = grp["y_outcome"].shift(1)
    out["h_prev2_y"] = grp["y_outcome"].shift(2)
    out["h_prev3_mean_z"] = grp["z_minus_p"].transform(
        lambda s: s.shift(1).rolling(3, min_periods=1).mean()
    )
    out["h_prev1_phys_q"] = grp["phys_quality"].shift(1)
    out["h_prev1_li"] = grp["li_pre"].shift(1)
    return out


def run_dml_and_permutation(df: pd.DataFrame, n_perm: int = 100, seed: int = 42) -> Dict[str, float]:
    """Run GroupKFold DML residualization + within-game permutation null."""
    assert_no_velocity_columns(df.columns)
    work = build_lag_features(df).dropna(subset=["h_prev3_mean_z", "y_re24_resid"]).reset_index(drop=True)
    X = work[STATE_AND_LOAD_COLS].to_numpy(dtype=float)
    T = work["h_prev3_mean_z"].to_numpy(dtype=float)
    Y = work["y_re24_resid"].to_numpy(dtype=float)
    groups = work["game_pk"].to_numpy()

    gkf = GroupKFold(n_splits=5)
    t_res = np.zeros_like(T)
    y_res = np.zeros_like(Y)

    for tr, va in gkf.split(X, Y, groups):
        m_t = HistGradientBoostingRegressor(max_depth=4, max_iter=60, random_state=seed)
        m_y = HistGradientBoostingRegressor(max_depth=4, max_iter=60, random_state=seed)
        m_t.fit(X[tr], T[tr])
        m_y.fit(X[tr], Y[tr])
        t_res[va] = T[va] - m_t.predict(X[va])
        y_res[va] = Y[va] - m_y.predict(X[va])

    denom = float(np.dot(t_res, t_res)) + 1e-12
    theta_hat = float(np.dot(t_res, y_res) / denom)

    # Within-game permutation null
    rng = np.random.default_rng(seed)
    perm_thetas = np.empty(n_perm, dtype=float)
    game_indices = [idx for idx in work.groupby("game_pk").indices.values()]
    for b in range(n_perm):
        t_perm = t_res.copy()
        for idx in game_indices:
            t_perm[idx] = rng.permutation(t_perm[idx])
        perm_thetas[b] = float(np.dot(t_perm, y_res) / (np.dot(t_perm, t_perm) + 1e-12))

    p_val = float((np.sum(np.abs(perm_thetas) >= abs(theta_hat)) + 1) / (n_perm + 1))
    return {"dml_theta": theta_hat, "perm_p_value": p_val, "n_obs": float(len(work))}


def run_boundary_placebo(df: pd.DataFrame) -> Dict[str, float]:
    """G-H12 boundary check: phys_quality near 0, compare y_prev=1 vs y_prev=0 on next action/outcome."""
    work = build_lag_features(df).dropna(subset=["h_prev1_y", "h_prev1_phys_q"]).copy()
    boundary = work[work["h_prev1_phys_q"].abs() <= 0.35]
    if len(boundary) < 40:
        return {"boundary_n": float(len(boundary)), "boundary_action_diff": 0.0, "boundary_re24_diff": 0.0}
    pos = boundary[boundary["h_prev1_y"] == 1.0]
    neg = boundary[boundary["h_prev1_y"] == 0.0]
    if len(pos) < 10 or len(neg) < 10:
        return {"boundary_n": float(len(boundary)), "boundary_action_diff": 0.0, "boundary_re24_diff": 0.0}
    act_diff = float(pos["a_first_pitch_swing"].mean() - neg["a_first_pitch_swing"].mean())
    y_diff = float(pos["y_re24_resid"].mean() - neg["y_re24_resid"].mean())
    return {
        "boundary_n": float(len(boundary)),
        "boundary_action_diff": act_diff,
        "boundary_re24_diff": y_diff,
    }


def run_local_projections(df: pd.DataFrame, max_h: int = 5) -> Dict[str, float]:
    """Jorda Local Projections at horizons h=1..max_h on residualized outcome."""
    work = build_lag_features(df).copy()
    grp = work.groupby(["game_pk", "inning_topbot"], sort=False)
    results: Dict[str, float] = {}
    for h in range(1, max_h + 1):
        fut_y = grp["y_re24_resid"].shift(-h + 1)
        sub = work.assign(fut_y=fut_y).dropna(subset=["fut_y", "h_prev3_mean_z"])
        if len(sub) < 50:
            results[f"lp_h{h}"] = 0.0
            continue
        # Simple residualized slope
        x = sub["h_prev3_mean_z"].to_numpy()
        y = sub["fut_y"].to_numpy()
        x_c = x - x.mean()
        y_c = y - y.mean()
        results[f"lp_h{h}"] = float(np.dot(x_c, y_c) / (np.dot(x_c, x_c) + 1e-12))
    return results


def run_statistical_suite(df: pd.DataFrame) -> Dict[str, float]:
    """Execute all statistical & causal checks for one scenario."""
    out: Dict[str, float] = {}
    out.update(run_dml_and_permutation(df))
    out.update(run_boundary_placebo(df))
    out.update(run_local_projections(df))
    return out
