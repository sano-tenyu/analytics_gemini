"""Forward-only feature engineering for 2026_train (strictly no future leak, no velocity)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from g_sim.contract import assert_no_velocity_columns

DATA_DIR = Path("/Users/tenyu/未来想像プロジェクト/research_shared/data_local/2026_train")

REACH_EVENTS = frozenset({"single", "double", "triple", "home_run", "walk", "hit_by_pitch"})
STRIKEOUT_EVENTS = frozenset({"strikeout", "strikeout_double_play"})
OUT_EVENTS = frozenset(
    {
        "field_out",
        "strikeout",
        "force_out",
        "grounded_into_double_play",
        "sac_fly",
        "sac_bunt",
        "fielders_choice_out",
        "double_play",
        "strikeout_double_play",
        "sac_fly_double_play",
        "triple_play",
    }
)
SWING_DESCS = frozenset(
    {
        "foul",
        "hit_into_play",
        "swinging_strike",
        "foul_tip",
        "swinging_strike_blocked",
        "foul_bunt",
        "missed_bunt",
        "bunt_foul_tip",
        "swinging_pitchout",
    }
)
FASTBALL_TYPES = frozenset({"FF", "SI", "FC"})


def load_2026_train() -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Load table_00 and table_01, enforce velocity exclusion, and build PA + Pitch tables."""
    t00 = pd.read_csv(DATA_DIR / "table_00_approved_columns.csv", low_memory=False)
    t01 = pd.read_csv(DATA_DIR / "table_01_approved_columns.csv", low_memory=False)
    assert_no_velocity_columns(t00.columns)
    assert_no_velocity_columns(t01.columns)

    t00 = t00.sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)

    # Identify mid-PA pitcher changes to exclude from pure PA outcomes
    mid_pa_keys = set(
        zip(
            t01.loc[t01["pitcher_change_mid_pa"] == 1, "game_pk"],
            t01.loc[t01["pitcher_change_mid_pa"] == 1, "at_bat_number"],
        )
    )

    # Runner bitmask and half-inning ID
    t00["runner_bitmask_pre"] = (
        t00["on_1b"].notna().astype(int)
        + 2 * t00["on_2b"].notna().astype(int)
        + 4 * t00["on_3b"].notna().astype(int)
    )
    t00["bat_score_pre"] = np.where(
        t00["inning_topbot"] == "Top", t00["away_score"], t00["home_score"]
    )
    t00["fld_score_pre"] = np.where(
        t00["inning_topbot"] == "Top", t00["home_score"], t00["away_score"]
    )
    t00["score_diff_pre"] = t00["bat_score_pre"] - t00["fld_score_pre"]
    t00["bat_score_post"] = np.where(
        t00["inning_topbot"] == "Top", t00["post_away_score"], t00["post_home_score"]
    )
    t00["runs_on_pitch"] = (t00["bat_score_post"] - t00["bat_score_pre"]).clip(lower=0)

    # Pitch-level action flags (NaN where coordinates or pitch_type are missing)
    has_loc = t00["plate_x"].notna() & t00["plate_z"].notna() & t00["sz_top"].notna() & t00["sz_bot"].notna()
    in_zone = (
        has_loc
        & (t00["plate_x"].abs() <= 0.83)
        & (t00["plate_z"] >= t00["sz_bot"])
        & (t00["plate_z"] <= t00["sz_top"])
    )
    t00["a_in_zone"] = np.where(has_loc, in_zone.astype(float), np.nan)
    t00["a_swing"] = t00["description"].isin(SWING_DESCS).astype(float)
    t00["a_chase"] = np.where(has_loc & (~in_zone), t00["a_swing"], np.nan)
    t00["a_fastball"] = np.where(
        t00["pitch_type"].notna(), t00["pitch_type"].isin(FASTBALL_TYPES).astype(float), np.nan
    )

    # Build PA-level table from first pitch (pre-state) and last pitch (outcome)
    pa_first = (
        t00.groupby(["game_pk", "at_bat_number"], sort=False)
        .first()
        .reset_index()
    )
    pa_last = (
        t00.groupby(["game_pk", "at_bat_number"], sort=False)
        .last()
        .reset_index()
    )
    pa = pa_first[
        [
            "game_pk",
            "game_date",
            "at_bat_number",
            "inning",
            "inning_topbot",
            "batter",
            "pitcher",
            "stand",
            "p_throws",
            "home_team",
            "away_team",
            "outs_when_up",
            "runner_bitmask_pre",
            "score_diff_pre",
            "a_swing",
            "a_in_zone",
            "a_fastball",
        ]
    ].rename(
        columns={
            "outs_when_up": "outs_pre",
            "a_swing": "a_first_pitch_swing",
            "a_in_zone": "a_first_pitch_zone",
            "a_fastball": "a_first_pitch_fb",
        }
    )
    pa["events"] = pa_last["events"]
    pa["runs_scored"] = pa_last["bat_score_post"] - pa_first["bat_score_pre"]
    pa["runs_scored"] = pa["runs_scored"].clip(lower=0)

    # Exclude truncated_pa, intent_walk, and mid-PA pitcher changes
    pa["is_mid_pa_chg"] = [
        1 if (g, ab) in mid_pa_keys else 0 for g, ab in zip(pa["game_pk"], pa["at_bat_number"])
    ]
    pa["is_eligible_pa"] = (
        pa["events"].notna()
        & (~pa["events"].isin(["truncated_pa", "intent_walk", "catcher_interf"]))
        & (pa["is_mid_pa_chg"] == 0)
    ).astype(int)

    pa["y_reach"] = np.where(
        pa["is_eligible_pa"] == 1, pa["events"].isin(REACH_EVENTS).astype(float), np.nan
    )
    pa["y_strikeout"] = np.where(
        pa["is_eligible_pa"] == 1, pa["events"].isin(STRIKEOUT_EVENTS).astype(float), np.nan
    )

    # Appearance-level pitch count & BF (strictly pre-PA)
    pa["n_pitches_pa"] = t00.groupby(["game_pk", "at_bat_number"], sort=False).size().to_numpy()
    pa["pitch_count_in_app"] = (
        pa.groupby(["game_pk", "pitcher"], sort=False)["n_pitches_pa"].cumsum() - pa["n_pitches_pa"]
    )
    pa["bf_in_app"] = pa.groupby(["game_pk", "pitcher"], sort=False).cumcount()
    pa["tto"] = 1 + pa["bf_in_app"] // 9

    # Half-inning end flag and remaining runs in half-inning (for reference RE table)
    pa["half_runs_total"] = pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False)[
        "runs_scored"
    ].transform("sum")
    pa["half_runs_cum_pre"] = (
        pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False)["runs_scored"].cumsum()
        - pa["runs_scored"]
    )
    pa["rem_runs_in_half"] = pa["half_runs_total"] - pa["half_runs_cum_pre"]
    pa["is_inning_end"] = (
        pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False).cumcount(ascending=False) == 0
    ).astype(int)

    # Pitcher change flag from table_01
    chg_keys = set(zip(t01["game_pk"], t01["at_bat_number"]))
    pa["is_pitcher_change"] = [
        1 if (g, ab) in chg_keys else 0 for g, ab in zip(pa["game_pk"], pa["at_bat_number"])
    ]

    # Split first 328 games as fixed reference period (through 2026-04-19)
    games_sorted = pa[["game_pk", "game_date"]].drop_duplicates().sort_values(["game_date", "game_pk"])
    ref_games = set(games_sorted.iloc[:328]["game_pk"])
    pa["is_ref_period"] = pa["game_pk"].isin(ref_games).astype(int)

    # Build RE_pre and empirical LI_pre strictly on reference 328 games
    ref_pa = pa[(pa["is_ref_period"] == 1) & (pa["is_eligible_pa"] == 1)]
    re_table = ref_pa.groupby(["outs_pre", "runner_bitmask_pre"])["rem_runs_in_half"].mean().to_dict()
    global_re = float(ref_pa["rem_runs_in_half"].mean())
    pa["RE_pre"] = [
        re_table.get((o, r), global_re) for o, r in zip(pa["outs_pre"], pa["runner_bitmask_pre"])
    ]

    # RE_post: next PA's RE_pre in same half-inning, or 0.0 if inning ended
    next_re = pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False)["RE_pre"].shift(-1)
    pa["RE_post"] = np.where(pa["is_inning_end"] == 1, 0.0, next_re.fillna(0.0))
    pa["y_re24"] = (pa["RE_post"] - pa["RE_pre"]) + pa["runs_scored"]

    # Empirical LI_pre from reference games (high leverage = close score in late innings + runners)
    pa["abs_diff_bin"] = pa["score_diff_pre"].abs().clip(upper=4)
    pa["late_flag"] = (pa["inning"] >= 7).astype(int)
    ref_pa_re = pa[(pa["is_ref_period"] == 1) & (pa["is_eligible_pa"] == 1)]
    li_var = (
        ref_pa_re.groupby(["late_flag", "abs_diff_bin"])["y_re24"]
        .apply(lambda s: float(s.abs().mean()))
        .to_dict()
    )
    global_li = float(ref_pa_re["y_re24"].abs().mean()) + 1e-6
    pa["LI_pre"] = [
        li_var.get((lf, db), global_li) / global_li
        for lf, db in zip(pa["late_flag"], pa["abs_diff_bin"])
    ]

    # Strictly prior-day rolling player skills (using game_date < current game_date)
    pa = _add_prior_day_skills(pa)

    # Merge key PA-level context onto t00 for pitch-level G-H12 / G-H08 analysis
    t00 = t00.merge(
        pa[
            [
                "game_pk",
                "at_bat_number",
                "is_ref_period",
                "is_eligible_pa",
                "RE_pre",
                "LI_pre",
                "y_reach",
                "y_re24",
                "a_first_pitch_swing",
                "prior_batter_reach",
                "prior_pitcher_reach",
                "pitch_count_in_app",
                "tto",
            ]
        ],
        on=["game_pk", "at_bat_number"],
        how="left",
    )
    return pa, t00


def _add_prior_day_skills(pa: pd.DataFrame) -> pd.DataFrame:
    """Compute shrunk prior-day batter and pitcher reach/K rates (zero same-day/future leak)."""
    elig = pa[pa["is_eligible_pa"] == 1].copy()
    prior_mean_reach = float(elig.loc[elig["is_ref_period"] == 1, "y_reach"].mean())
    prior_mean_k = float(elig.loc[elig["is_ref_period"] == 1, "y_strikeout"].mean())
    shrink = 40.0

    # Daily aggregates per batter & pitcher
    bat_day = (
        elig.groupby(["batter", "game_date"], sort=True)
        .agg(n=("y_reach", "count"), r_sum=("y_reach", "sum"), k_sum=("y_strikeout", "sum"))
        .reset_index()
        .sort_values(["batter", "game_date"])
    )
    bat_day["cum_n"] = bat_day.groupby("batter")["n"].cumsum() - bat_day["n"]
    bat_day["cum_r"] = bat_day.groupby("batter")["r_sum"].cumsum() - bat_day["r_sum"]
    bat_day["cum_k"] = bat_day.groupby("batter")["k_sum"].cumsum() - bat_day["k_sum"]
    bat_day["prior_batter_reach"] = (bat_day["cum_r"] + shrink * prior_mean_reach) / (
        bat_day["cum_n"] + shrink
    )
    bat_day["prior_batter_k"] = (bat_day["cum_k"] + shrink * prior_mean_k) / (
        bat_day["cum_n"] + shrink
    )

    pit_day = (
        elig.groupby(["pitcher", "game_date"], sort=True)
        .agg(n=("y_reach", "count"), r_sum=("y_reach", "sum"), k_sum=("y_strikeout", "sum"))
        .reset_index()
        .sort_values(["pitcher", "game_date"])
    )
    pit_day["cum_n"] = pit_day.groupby("pitcher")["n"].cumsum() - pit_day["n"]
    pit_day["cum_r"] = pit_day.groupby("pitcher")["r_sum"].cumsum() - pit_day["r_sum"]
    pit_day["cum_k"] = pit_day.groupby("pitcher")["k_sum"].cumsum() - pit_day["k_sum"]
    pit_day["prior_pitcher_reach"] = (pit_day["cum_r"] + shrink * prior_mean_reach) / (
        pit_day["cum_n"] + shrink
    )
    pit_day["prior_pitcher_k"] = (pit_day["cum_k"] + shrink * prior_mean_k) / (
        pit_day["cum_n"] + shrink
    )

    pa = pa.merge(
        bat_day[["batter", "game_date", "prior_batter_reach", "prior_batter_k"]],
        on=["batter", "game_date"],
        how="left",
    ).merge(
        pit_day[["pitcher", "game_date", "prior_pitcher_reach", "prior_pitcher_k"]],
        on=["pitcher", "game_date"],
        how="left",
    )
    pa["prior_batter_reach"] = pa["prior_batter_reach"].fillna(prior_mean_reach)
    pa["prior_batter_k"] = pa["prior_batter_k"].fillna(prior_mean_k)
    pa["prior_pitcher_reach"] = pa["prior_pitcher_reach"].fillna(prior_mean_reach)
    pa["prior_pitcher_k"] = pa["prior_pitcher_k"].fillna(prior_mean_k)
    return pa
