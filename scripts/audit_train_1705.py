"""G-Data-Audit: Audit local column-limited 2026_train files without modeling Y."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_sim.contract import assert_no_velocity_columns

DATA_DIR = Path("/Users/tenyu/未来想像プロジェクト/research_shared/data_local/2026_train")
INVENTORY_PATH = Path("/Users/tenyu/未来想像プロジェクト/research_shared/data_local/data_inventory.csv")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    inv = pd.read_csv(INVENTORY_PATH, dtype={"table": str})
    report: dict = {"tables": {}, "audit_checks": {}}

    dfs: dict[str, pd.DataFrame] = {}
    for _, row in inv.iterrows():
        t_id = row["table"]
        fpath = DATA_DIR / f"table_{t_id}_approved_columns.csv"
        if not fpath.exists():
            raise FileNotFoundError(f"Missing expected file: {fpath}")
        actual_sha = sha256_file(fpath)
        df = pd.read_csv(fpath, low_memory=False)
        assert_no_velocity_columns(df.columns)
        dfs[t_id] = df

        report["tables"][t_id] = {
            "rows_expected": int(row["rows"]),
            "rows_actual": int(len(df)),
            "rows_match": int(row["rows"]) == len(df),
            "games_expected": int(row["games"]),
            "games_actual": int(df["game_pk"].nunique()),
            "games_match": int(row["games"]) == int(df["game_pk"].nunique()),
            "sha256_match": actual_sha == row["sha256"],
            "columns": list(df.columns),
            "missing_counts": {k: int(v) for k, v in df.isna().sum().items() if v > 0},
        }

    t00 = dfs["00"]
    t01 = dfs["01"]
    t04 = dfs["04"]
    t05 = dfs["05"]

    # Date range & season check (must be 2026 only)
    dates = pd.to_datetime(t00["game_date"])
    years = sorted(dates.dt.year.unique().tolist())

    # Uniqueness of (game_pk, at_bat_number, pitch_number) in table_00
    dup_pitches = int(t00.duplicated(subset=["game_pk", "at_bat_number", "pitch_number"]).sum())

    # Eligible PAs & mid-PA pitcher changes
    pa_df = t00.dropna(subset=["events"]).drop_duplicates(subset=["game_pk", "at_bat_number"])
    mid_pa_chg = int((t01["pitcher_change_mid_pa"] == 1).sum()) if "pitcher_change_mid_pa" in t01 else -1

    # Pitch type audit
    pt_counts = t00["pitch_type"].fillna("MISSING").value_counts().to_dict()

    # Called-pitch boundary opportunity count (G-H12 feasibility, NO Y comparison)
    called = t00[t00["description"].isin(["ball", "called_strike"])].dropna(
        subset=["plate_x", "plate_z", "sz_top", "sz_bot"]
    )
    # Zone width ~0.83 ft half-width; boundary within 0.125 ft (~1.5 in) of any edge
    near_x = (called["plate_x"].abs() - 0.83).abs() <= 0.125
    near_top = (called["plate_z"] - called["sz_top"]).abs() <= 0.125
    near_bot = (called["plate_z"] - called["sz_bot"]).abs() <= 0.125
    in_z_vert = (called["plate_z"] >= called["sz_bot"] - 0.125) & (called["plate_z"] <= called["sz_top"] + 0.125)
    in_z_horz = called["plate_x"].abs() <= 0.83 + 0.125
    near_edge = (near_x & in_z_vert) | ((near_top | near_bot) & in_z_horz)

    # Half-inning count & pitcher change count
    n_half_innings = int(t00[["game_pk", "inning", "inning_topbot"]].drop_duplicates().shape[0])
    n_pitcher_changes = int(len(t01))
    n_ph = int((t04["pinch_hitter_flag"] == 1).sum()) if "pinch_hitter_flag" in t04 else 0
    n_pr = int((t04["pinch_runner_flag"] == 1).sum()) if "pinch_runner_flag" in t04 else 0
    n_bunts = int((t05["bunt_attempt_flag"] == 1).sum()) if "bunt_attempt_flag" in t05 else 0

    # Check missingness of key required columns from G_Data_Requirements_v1.csv
    missing_from_projection = [
        "event_order (in table_00)",
        "event_timestamp_utc",
        "RE_pre / WE_pre / LI_pre",
        "launch_angle / exit_velocity",
        "umpire_id",
        "days_rest / back_to_back_flag",
    ]

    report["audit_checks"] = {
        "years_present": years,
        "date_min": str(dates.min().date()),
        "date_max": str(dates.max().date()),
        "duplicate_pitch_keys": dup_pitches,
        "total_pitches": int(len(t00)),
        "total_completed_pas": int(len(pa_df)),
        "total_half_innings": n_half_innings,
        "pitcher_changes_table01": n_pitcher_changes,
        "pitcher_changes_mid_pa": mid_pa_chg,
        "pinch_hitters_table04": n_ph,
        "pinch_runners_table04": n_pr,
        "bunt_attempts_table05": n_bunts,
        "called_pitches_total": int(len(called)),
        "called_pitches_boundary_1_5in": int(near_edge.sum()),
        "pitch_type_top10": dict(list(pt_counts.items())[:10]),
        "missing_from_j_projection": missing_from_projection,
    }

    out_path = ROOT / "output/g_data_audit_metrics_v1.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(json.dumps(report["audit_checks"], indent=2, ensure_ascii=False))
    print(f"\nSaved full audit metrics to {out_path}")


if __name__ == "__main__":
    main()
