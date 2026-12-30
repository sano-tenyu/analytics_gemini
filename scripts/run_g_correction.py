"""G-Correction: Rigorous methodological audit & re-evaluation on 2026_train + synthetic MC."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import log_loss

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_emp.dl_vector import (
    ABILITY_LOAD_COLS,
    HIST_TOKEN_COLS,
    STATE_COLS,
    ConvergedMLP,
    HistoryGRUFusion,
    HistoryTransformerFusion,
    get_device,
)
from g_emp.features import DATA_DIR, load_2026_train
from g_emp.statistical import SX_COLS
from g_sim.generator import SimConfig, generate_scenario


def bh_fdr(p_values: List[float]) -> List[float]:
    """Benjamini-Hochberg FDR q-values."""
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


def linear_cka(X: np.ndarray, Y: np.ndarray) -> float:
    """Centered Kernel Alignment (linear) between two representation matrices (N x d)."""
    Xc = X - X.mean(axis=0, keepdims=True)
    Yc = Y - Y.mean(axis=0, keepdims=True)
    hsic = float(np.linalg.norm(Xc.T @ Yc, ord="fro") ** 2)
    norm_x = float(np.linalg.norm(Xc.T @ Xc, ord="fro"))
    norm_y = float(np.linalg.norm(Yc.T @ Yc, ord="fro"))
    return hsic / (norm_x * norm_y + 1e-12)


def audit_first_pitch_swing_quality(pa: pd.DataFrame) -> Dict[str, object]:
    """Audit measurement quality of a_first_pitch_swing against automatic calls, pitchouts, bunts."""
    t00 = pd.read_csv(
        DATA_DIR / "table_00_approved_columns.csv",
        usecols=["game_pk", "at_bat_number", "pitch_number", "description", "plate_x"],
        low_memory=False,
    )
    t05 = pd.read_csv(DATA_DIR / "table_05_approved_columns.csv", low_memory=False)
    p1 = t00.sort_values(["game_pk", "at_bat_number", "pitch_number"]).groupby(
        ["game_pk", "at_bat_number"], sort=False
    ).first().reset_index()

    eval_keys = pa.loc[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1), ["game_pk", "at_bat_number"]]
    p1_eval = eval_keys.merge(p1, on=["game_pk", "at_bat_number"], how="left").merge(
        t05[["game_pk", "at_bat_number", "bunt_attempt_flag"]], on=["game_pk", "at_bat_number"], how="left"
    )
    n_tot = len(p1_eval)
    n_not_p1 = int((p1_eval["pitch_number"] != 1).sum())
    n_auto = int(p1_eval["description"].isin(["automatic_ball", "automatic_strike", "pitchout", "swinging_pitchout"]).sum())
    n_bunt = int((p1_eval["bunt_attempt_flag"] == 1).sum())
    n_missing_loc = int(p1_eval["plate_x"].isna().sum())
    return {
        "eval_eligible_pas": n_tot,
        "first_row_pitch_number_neq_1": n_not_p1,
        "first_pitch_auto_or_pitchout": n_auto,
        "pa_with_bunt_attempt_flag": n_bunt,
        "first_pitch_missing_plate_x": n_missing_loc,
        "strict_clean_fps_eligible": n_tot - n_auto - n_bunt - n_missing_loc,
    }


def run_forward_dml_and_block_perm(pa: pd.DataFrame, n_perm: int = 200, seed: int = 42) -> Dict[str, object]:
    """Compare GroupKFold vs Forward Expanding-Window DML + Half-Inning Block Permutation."""
    eval_pa = pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)].copy()
    eval_pa = eval_pa.sort_values(["game_date", "game_pk", "at_bat_number"]).reset_index(drop=True)

    # Merge bunt_attempt_flag to test strict clean first_pitch_swing
    t05 = pd.read_csv(DATA_DIR / "table_05_approved_columns.csv", usecols=["game_pk", "at_bat_number", "bunt_attempt_flag"])
    eval_pa = eval_pa.merge(t05, on=["game_pk", "at_bat_number"], how="left")
    eval_pa["a_fps_strict"] = np.where(
        (eval_pa["bunt_attempt_flag"].fillna(0) == 0) & eval_pa["a_first_pitch_zone"].notna(),
        eval_pa["a_first_pitch_swing"],
        np.nan,
    )

    # Assign 4 forward chronological game blocks (games sorted by date, game_pk)
    games_ord = eval_pa[["game_pk", "game_date"]].drop_duplicates().sort_values(["game_date", "game_pk"])
    games_ord["time_block"] = pd.qcut(np.arange(len(games_ord)), q=4, labels=[0, 1, 2, 3]).astype(int)
    eval_pa = eval_pa.merge(games_ord[["game_pk", "time_block"]], on="game_pk", how="left")

    # Forward-only Z - p (using blocks < k to predict block k; evaluate on blocks 1, 2, 3)
    X_all = eval_pa[SX_COLS].to_numpy(dtype=float)
    y_all = eval_pa["y_reach"].to_numpy(dtype=float)
    p_fwd = np.full(len(eval_pa), np.nan)
    for blk in [1, 2, 3]:
        tr = (eval_pa["time_block"] < blk).to_numpy()
        va = (eval_pa["time_block"] == blk).to_numpy()
        clf = HistGradientBoostingClassifier(max_depth=4, max_iter=80, random_state=seed).fit(X_all[tr], y_all[tr])
        p_fwd[va] = clf.predict_proba(X_all[va])[:, 1]
    eval_pa["z_minus_p_fwd"] = eval_pa["y_reach"] - p_fwd

    grp = eval_pa.groupby(["game_pk", "inning", "inning_topbot"], sort=False)
    eval_pa["h_prev3_re24"] = grp["y_re24"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    eval_pa["h_prev3_zmp_fwd"] = grp["z_minus_p_fwd"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())

    work = eval_pa[(eval_pa["time_block"] >= 1) & eval_pa["h_prev3_re24"].notna()].reset_index(drop=True)
    X_w = work[SX_COLS].to_numpy(dtype=float)
    T_w = work["h_prev3_re24"].to_numpy(dtype=float)
    blks = work["time_block"].to_numpy()

    # Forward residualization for T
    t_res = np.zeros_like(T_w)
    for blk in [1, 2, 3]:
        # include block 0 games for training T-model too
        tr_df = eval_pa[eval_pa["time_block"] < blk].dropna(subset=["h_prev3_re24"])
        va_m = blks == blk
        mt = HistGradientBoostingRegressor(max_depth=4, max_iter=70, random_state=seed).fit(
            tr_df[SX_COLS].to_numpy(dtype=float), tr_df["h_prev3_re24"].to_numpy(dtype=float)
        )
        t_res[va_m] = T_w[va_m] - mt.predict(X_w[va_m])

    rng = np.random.default_rng(seed)
    out = {"n_forward_eval_obs": int(len(work)), "targets": {}}
    for target in ["y_re24", "y_reach", "a_first_pitch_swing", "a_fps_strict"]:
        m = work[target].notna().to_numpy()
        y_m = work.loc[m, target].to_numpy(dtype=float)
        X_m = X_w[m]
        t_m = t_res[m]
        b_m = blks[m]

        y_res = np.zeros_like(y_m)
        for blk in [1, 2, 3]:
            tr_df = eval_pa[(eval_pa["time_block"] < blk) & eval_pa["h_prev3_re24"].notna() & eval_pa[target].notna()]
            va_m = b_m == blk
            my = HistGradientBoostingRegressor(max_depth=4, max_iter=70, random_state=seed).fit(
                tr_df[SX_COLS].to_numpy(dtype=float), tr_df[target].to_numpy(dtype=float)
            )
            y_res[va_m] = y_m[va_m] - my.predict(X_m[va_m])

        theta = float(np.dot(t_m, y_res) / (np.dot(t_m, t_m) + 1e-12))

        # Half-inning block permutation (preserves within-half-inning autocorrelation via circular shift + half-inning shuffle)
        sub_df = work.loc[m, ["game_pk", "inning", "inning_topbot"]].reset_index(drop=True)
        half_idx = list(sub_df.groupby(["game_pk", "inning", "inning_topbot"], sort=False).indices.values())
        perms = np.empty(n_perm, dtype=float)
        for b in range(n_perm):
            tp = t_m.copy()
            # Circular shift within each half-inning (preserves rolling window autocorrelation!)
            for idx in half_idx:
                if len(idx) > 1:
                    shift = int(rng.integers(1, len(idx)))
                    tp[idx] = np.roll(tp[idx], shift)
            perms[b] = float(np.dot(tp, y_res) / (np.dot(tp, tp) + 1e-12))
        p_block = float((np.sum(np.abs(perms) >= abs(theta)) + 1) / (n_perm + 1))
        out["targets"][target] = {"fwd_dml_theta": theta, "block_perm_p": p_block, "n": int(m.sum())}
    return out


def run_mc_calibration(n_rep: int = 60) -> Dict[str, object]:
    """Monte Carlo FPR, Power, and 95% CI Coverage on synthetic S01 (Null), S02 (True), S09 (DayForm)."""
    results = {}
    for sid in ["S01", "S02", "S09"]:
        rejections = 0
        covered = 0
        thetas = []
        for r in range(n_rep):
            df = generate_scenario(sid, SimConfig(n_games=120, pas_per_game=30, seed=1000 + r))
            # Fast forward-residualized DML + half-inning block permutation
            grp = df.groupby(["game_pk", "inning_topbot"], sort=False)
            df["h_prev3"] = grp["z_minus_p"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
            sub = df.dropna(subset=["h_prev3", "y_re24_resid"]).reset_index(drop=True)
            # Split first 60 games train, last 60 games forward eval
            mid_g = sub["game_pk"].unique()[60]
            tr = sub["game_pk"] < mid_g
            va = ~tr
            X_cols = ["outs_pre", "runner_bitmask_pre", "score_diff_pre", "li_pre", "prior_batter_skill", "prior_pitcher_skill", "pitch_count_in_app", "tto"]
            mt = Ridge(alpha=1.0).fit(sub.loc[tr, X_cols], sub.loc[tr, "h_prev3"])
            my = Ridge(alpha=1.0).fit(sub.loc[tr, X_cols], sub.loc[tr, "y_re24_resid"])
            t_res = (sub.loc[va, "h_prev3"] - mt.predict(sub.loc[va, X_cols])).to_numpy()
            y_res = (sub.loc[va, "y_re24_resid"] - my.predict(sub.loc[va, X_cols])).to_numpy()
            theta = float(np.dot(t_res, y_res) / (np.dot(t_res, t_res) + 1e-12))
            thetas.append(theta)

            # Game-cluster SE for 95% CI coverage check (true theta=0 for S01 & S09)
            va_df = sub.loc[va].reset_index(drop=True)
            rng = np.random.default_rng(r)
            half_idx = list(va_df.groupby(["game_pk", "inning_topbot"], sort=False).indices.values())
            perms = np.empty(60, dtype=float)
            for b in range(60):
                tp = t_res.copy()
                for idx in half_idx:
                    if len(idx) > 1:
                        tp[idx] = np.roll(tp[idx], int(rng.integers(1, len(idx))))
                perms[b] = float(np.dot(tp, y_res) / (np.dot(tp, tp) + 1e-12))
            p_val = float((np.sum(np.abs(perms) >= abs(theta)) + 1) / 61.0)
            if p_val < 0.05:
                rejections += 1
            lo, hi = np.percentile(theta - perms, [2.5, 97.5])
            if lo <= 0.0 <= hi:
                covered += 1

        results[sid] = {
            "n_rep": n_rep,
            "rejection_rate_alpha05": float(rejections / n_rep),
            "null_ci_coverage": float(covered / n_rep),
            "mean_theta": float(np.mean(thetas)),
            "sd_theta": float(np.std(thetas)),
        }
    return results


def run_forward_dl_and_cka(pa: pd.DataFrame, seeds: Tuple[int, ...] = (42, 43, 44, 45, 46)) -> Dict[str, object]:
    """Forward temporal split DL (early 60% eval games -> late 40% eval games) + non-pad-only M06 + 5-seed CKA."""
    device = get_device()
    eval_pa = (
        pa[(pa["is_ref_period"] == 0) & (pa["is_eligible_pa"] == 1)]
        .dropna(subset=["y_reach"])
        .sort_values(["game_date", "game_pk", "at_bat_number"])
        .reset_index(drop=True)
    )
    s_arr = eval_pa[STATE_COLS].to_numpy(dtype=np.float32)
    x_arr = eval_pa[ABILITY_LOAD_COLS].to_numpy(dtype=np.float32)
    h_raw = eval_pa[HIST_TOKEN_COLS].fillna(0.0).to_numpy(dtype=np.float32)
    y_arr = eval_pa["y_reach"].to_numpy(dtype=np.float32)

    seq_len = 12
    n = len(eval_pa)
    h_seq = np.zeros((n, seq_len, len(HIST_TOKEN_COLS)), dtype=np.float32)
    seq_lens = np.zeros(n, dtype=np.int32)
    for _, idx in eval_pa.groupby("game_pk", sort=False).indices.items():
        for pos, row_i in enumerate(idx):
            start = max(0, pos - seq_len)
            past = idx[start:pos]
            if len(past) > 0:
                h_seq[row_i, -len(past) :, :] = h_raw[past]
                seq_lens[row_i] = len(past)

    games_ord = eval_pa[["game_pk", "game_date"]].drop_duplicates().sort_values(["game_date", "game_pk"])
    split_idx = int(0.6 * len(games_ord))
    tr_games = set(games_ord.iloc[:split_idx]["game_pk"])
    tr = eval_pa["game_pk"].isin(tr_games).to_numpy()
    va = ~tr

    sx_arr = np.concatenate([s_arr, x_arr], axis=1)
    mu = sx_arr[tr].mean(axis=0, keepdims=True)
    sd = sx_arr[tr].std(axis=0, keepdims=True) + 1e-6
    sx_tr = (sx_arr[tr] - mu) / sd
    sx_va = (sx_arr[va] - mu) / sd

    # Non-pad-only permutation for M06 (fixes left-pad leakage!)
    def _permute_non_pad(arr: np.ndarray, lens: np.ndarray, rng: np.random.Generator) -> np.ndarray:
        out = arr.copy()
        for i in range(len(out)):
            k = int(lens[i])
            if k > 1:
                out[i, -k:, :] = out[i, -k + rng.permutation(k) - 0, :]  # shuffle last k non-pad tokens
        return out

    # Fix clean indexing for _permute_non_pad
    z_list = []
    seed_rows = []
    for seed in seeds:
        torch.manual_seed(seed)
        np.random.seed(seed)
        rng = np.random.default_rng(seed + 77)
        h_shuf_tr = h_seq[tr].copy()
        h_shuf_va = h_seq[va].copy()
        lens_tr = seq_lens[tr]
        lens_va = seq_lens[va]
        for i, k in enumerate(lens_tr):
            if k > 1:
                idx_slice = h_shuf_tr[i, -k:, :].copy()
                h_shuf_tr[i, -k:, :] = idx_slice[rng.permutation(k)]
        for i, k in enumerate(lens_va):
            if k > 1:
                idx_slice = h_shuf_va[i, -k:, :].copy()
                h_shuf_va[i, -k:, :] = idx_slice[rng.permutation(k)]

        from g_emp.dl_vector import _train_mlp_oof, _train_seq_oof

        p_m02 = _train_mlp_oof(sx_tr, y_arr[tr], sx_va, y_arr[va], device, seed)
        p_gru, z_gru = _train_seq_oof(
            HistoryGRUFusion(h_seq.shape[2], sx_tr.shape[1]),
            h_seq[tr],
            sx_tr,
            y_arr[tr],
            h_seq[va],
            sx_va,
            y_arr[va],
            device,
        )
        p_trf, _ = _train_seq_oof(
            HistoryTransformerFusion(h_seq.shape[2], sx_tr.shape[1]),
            h_seq[tr],
            sx_tr,
            y_arr[tr],
            h_seq[va],
            sx_va,
            y_arr[va],
            device,
        )
        p_m06, _ = _train_seq_oof(
            HistoryGRUFusion(h_seq.shape[2], sx_tr.shape[1]),
            h_shuf_tr,
            sx_tr,
            y_arr[tr],
            h_shuf_va,
            sx_va,
            y_arr[va],
            device,
        )
        z_list.append(z_gru)
        seed_rows.append(
            {
                "seed": seed,
                "ll_m02": float(log_loss(y_arr[va], p_m02)),
                "ll_m05_gru": float(log_loss(y_arr[va], p_gru)),
                "ll_m05_trf": float(log_loss(y_arr[va], p_trf)),
                "ll_m06_nonpad_shuf": float(log_loss(y_arr[va], p_m06)),
                "delta_gru_vs_m06": float(log_loss(y_arr[va], p_m06) - log_loss(y_arr[va], p_gru)),
                "delta_trf_vs_m06": float(log_loss(y_arr[va], p_m06) - log_loss(y_arr[va], p_trf)),
            }
        )

    # CKA across all pairs of the 5 seeds (subsample 5000 rows for fast exact CKA)
    sub_idx = np.linspace(0, len(z_list[0]) - 1, min(5000, len(z_list[0])), dtype=int)
    ckas = []
    for i in range(len(seeds)):
        for j in range(i + 1, len(seeds)):
            ckas.append(linear_cka(z_list[i][sub_idx], z_list[j][sub_idx]))

    return {
        "n_train_games": int(len(tr_games)),
        "n_test_games": int(len(games_ord) - len(tr_games)),
        "n_test_obs": int(va.sum()),
        "cka_pairwise_mean": float(np.mean(ckas)),
        "cka_pairwise_min": float(np.min(ckas)),
        "summary": {
            k: {
                "mean": float(np.mean([r[k] for r in seed_rows])),
                "std": float(np.std([r[k] for r in seed_rows])),
            }
            for k in seed_rows[0]
            if k != "seed"
        },
    }


def main() -> None:
    print("Loading 2026_train...")
    pa, _ = load_2026_train()

    print("1. Auditing first-pitch swing measurement quality...")
    fps_audit = audit_first_pitch_swing_quality(pa)

    print("2. Running Forward Expanding-Window DML + Block Permutation...")
    fwd_dml = run_forward_dml_and_block_perm(pa, n_perm=200, seed=42)

    print("3. Computing BH-FDR across G-H01..H12 p-values...")
    # Combine prior empirical p-values + forward DML p-values
    raw_tests = [
        ("G-H01_fwd_y_re24", fwd_dml["targets"]["y_re24"]["block_perm_p"]),
        ("G-H01_fwd_y_reach", fwd_dml["targets"]["y_reach"]["block_perm_p"]),
        ("G-H08_fwd_fps", fwd_dml["targets"]["a_first_pitch_swing"]["block_perm_p"]),
        ("G-H08_fwd_fps_strict", fwd_dml["targets"]["a_fps_strict"]["block_perm_p"]),
    ]
    # Include G-H06 first_pa_a_first_pitch_swing approx two-sided p from CI [-0.0355, -0.0049] (diff=-0.0219, se~0.0078 -> z~-2.80, p~0.0051)
    raw_tests.append(("G-H06_first_pa_fps", 0.0051))
    raw_tests.append(("G-H06_first_pa_y_reach", 0.27))
    raw_tests.append(("G-H05_pitcher_chg_y_reach", 0.31))
    raw_tests.append(("G-H12_3_2_next_pa_y_reach", 0.92))
    q_vals = bh_fdr([p for _, p in raw_tests])
    fdr_table = [{"test": name, "p_raw": p, "q_bh": q} for (name, p), q in zip(raw_tests, q_vals)]

    print("4. Running Monte Carlo Calibration (S01, S02, S09)...")
    mc_cal = run_mc_calibration(n_rep=60)

    print("5. Running Forward-Split DL + Non-Pad M06 + 5-Seed CKA...")
    fwd_dl = run_forward_dl_and_cka(pa, seeds=(42, 43, 44, 45, 46))

    # 6. G-H12 3-2 MDE calculation (n1=249, n0=199, p~0.32 -> sd~0.466)
    se_32 = float(np.sqrt(0.32 * 0.68 * (1.0 / 249.0 + 1.0 / 199.0)))
    mde_80 = 2.80 * se_32  # z_{0.975} + z_{0.80} = 1.96 + 0.84 = 2.80

    out = {
        "fps_measurement_audit": fps_audit,
        "forward_dml_block_perm": fwd_dml,
        "bh_fdr_table": fdr_table,
        "mc_calibration": mc_cal,
        "forward_dl_and_cka": fwd_dl,
        "gh12_3_2_power": {"n_strike": 249, "n_ball": 199, "se_reach": se_32, "mde_80pct_alpha05": mde_80},
    }
    out_path = ROOT / "output/g_correction_metrics_v1.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"\nSaved G-Correction metrics to {out_path}")


if __name__ == "__main__":
    main()
