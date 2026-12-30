"""G-H12 exact (balls, strikes) count-matched pitch-call boundary analysis on 2026_train."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_emp.features import load_2026_train


def count_stratified_diff(
    df: pd.DataFrame, target: str, grp_col: str, strata_cols: list[str], n_boot: int = 300, seed: int = 42
) -> dict:
    """Compute exact strata-weighted ATE (precision-weighted across count cells) + game-cluster CI."""
    sub = df.dropna(subset=[target, grp_col] + strata_cols).copy()
    # Keep only strata with both grp==1 and grp==0 >= 5
    counts = sub.groupby(strata_cols + [grp_col]).size().unstack(fill_value=0)
    valid_strata = counts[(counts.get(0, 0) >= 5) & (counts.get(1, 0) >= 5)].index
    sub = sub.set_index(strata_cols).loc[valid_strata].reset_index()

    def _calc(dframe: pd.DataFrame) -> float:
        g = dframe.groupby(strata_cols + [grp_col])[target].agg(["mean", "count"]).unstack()
        n1 = g["count"][1]
        n0 = g["count"][0]
        w = (n1 * n0) / (n1 + n0)
        diff = g["mean"][1] - g["mean"][0]
        return float((w * diff).sum() / w.sum())

    est = _calc(sub)
    rng = np.random.default_rng(seed)
    games = sub["game_pk"].unique()
    game_groups = {g: grp for g, grp in sub.groupby("game_pk", sort=False)}
    boots = np.empty(n_boot, dtype=float)
    n_g = len(games)
    for b in range(n_boot):
        sampled = rng.choice(games, size=n_g, replace=True)
        bdf = pd.concat([game_groups[g] for g in sampled], ignore_index=True)
        boots[b] = _calc(bdf)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"adj_diff": est, "ci_low": float(lo), "ci_high": float(hi), "n": int(len(sub))}


def main() -> None:
    pa, t00 = load_2026_train()
    work = t00[t00["is_ref_period"] == 0].copy()
    work["next_pitch_in_zone"] = work.groupby(["game_pk", "at_bat_number"])["a_in_zone"].shift(-1)
    work["next_pitch_fb"] = work.groupby(["game_pk", "at_bat_number"])["a_fastball"].shift(-1)
    work["next_pitch_swing"] = work.groupby(["game_pk", "at_bat_number"])["a_swing"].shift(-1)
    work["next_pitch_chase"] = work.groupby(["game_pk", "at_bat_number"])["a_chase"].shift(-1)

    called = work[work["description"].isin(["ball", "called_strike"])].dropna(
        subset=["plate_x", "plate_z", "sz_top", "sz_bot"]
    ).copy()
    near_x = (called["plate_x"].abs() - 0.83).abs() <= 0.083
    near_top = (called["plate_z"] - called["sz_top"]).abs() <= 0.083
    near_bot = (called["plate_z"] - called["sz_bot"]).abs() <= 0.083
    in_zv = (called["plate_z"] >= called["sz_bot"] - 0.083) & (called["plate_z"] <= called["sz_top"] + 0.083)
    in_zh = called["plate_x"].abs() <= 0.83 + 0.083
    bnd = called[(near_x & in_zv) | ((near_top | near_bot) & in_zh)].copy()
    bnd["is_called_strike"] = (bnd["description"] == "called_strike").astype(int)

    # 1. Exact count-matched next-pitch effects (within same balls, strikes)
    # Note: strikes==2 called_strike ends the PA, so next_pitch is automatically restricted to strikes<2
    next_pitch_res = {}
    for target in ["next_pitch_in_zone", "next_pitch_fb", "next_pitch_swing", "next_pitch_chase"]:
        next_pitch_res[target] = count_stratified_diff(
            bnd, target, "is_called_strike", ["balls", "strikes"], n_boot=200, seed=42
        )

    # 2. Exact count-matched next-PA effects (terminal boundary pitches: 2-strike K vs 3-ball BB)
    eval_pa = pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)].copy()
    bnd_last = (
        bnd.dropna(subset=["events"])
        .groupby(["game_pk", "at_bat_number"], sort=False)
        .last()
        .reset_index()[["game_pk", "at_bat_number", "is_called_strike", "balls", "strikes"]]
        .rename(columns={"balls": "bnd_balls", "strikes": "bnd_strikes"})
    )
    eval_pa = eval_pa.merge(bnd_last, on=["game_pk", "at_bat_number"], how="left")
    eval_pa["prev_bnd_strike"] = eval_pa.groupby(["game_pk", "inning", "inning_topbot"])["is_called_strike"].shift(1)
    eval_pa["prev_bnd_balls"] = eval_pa.groupby(["game_pk", "inning", "inning_topbot"])["bnd_balls"].shift(1)
    eval_pa["prev_bnd_strikes"] = eval_pa.groupby(["game_pk", "inning", "inning_topbot"])["bnd_strikes"].shift(1)
    pa_bnd = eval_pa.dropna(subset=["prev_bnd_strike"]).copy()
    pa_bnd["prev_bnd_strike"] = pa_bnd["prev_bnd_strike"].astype(int)

    # Check 3-2 full count ONLY (exact same pre-count AND terminal pitch!)
    full_cnt = pa_bnd[(pa_bnd["prev_bnd_balls"] == 3) & (pa_bnd["prev_bnd_strikes"] == 2)].copy()
    full_res = {}
    for target in ["y_reach", "y_re24", "a_first_pitch_swing"]:
        sub = full_cnt.dropna(subset=[target])
        g1 = sub[sub["prev_bnd_strike"] == 1]
        g0 = sub[sub["prev_bnd_strike"] == 0]
        diff = float(g1[target].mean() - g0[target].mean())
        se = float(np.sqrt(g1[target].var() / max(1, len(g1)) + g0[target].var() / max(1, len(g0))))
        full_res[target] = {
            "diff": diff,
            "ci_low": diff - 1.96 * se,
            "ci_high": diff + 1.96 * se,
            "n_strike": int(len(g1)),
            "n_ball": int(len(g0)),
        }

    out = {
        "next_pitch_count_stratified": next_pitch_res,
        "next_pa_full_count_3_2_only": full_res,
    }
    out_path = ROOT / "output/g_gh12_count_matched_v1.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
