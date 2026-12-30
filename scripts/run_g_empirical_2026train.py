"""Run full G-Statistical-Analysis and G-DL-Analysis on 2026_train (1,377 post-ref games)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_emp.dl_vector import run_dl_and_vector_2026
from g_emp.features import load_2026_train
from g_emp.statistical import (
    run_dml_and_lp,
    run_gh05_pitcher_change,
    run_gh06_half_inning_spillover,
    run_gh12_pitch_boundary,
)


def main() -> None:
    print("Loading 2026_train and building forward-only features...")
    pa, t00 = load_2026_train()
    n_ref = int(pa.loc[pa["is_ref_period"] == 1, "game_pk"].nunique())
    n_eval = int(pa.loc[pa["is_ref_period"] == 0, "game_pk"].nunique())
    print(f"Reference games: {n_ref}, Eval games: {n_eval}, Eval eligible PAs: {int(((pa['is_ref_period']==0)&(pa['is_eligible_pa']==1)).sum())}")

    print("\nRunning Statistical & Causal Suite...")
    gh12 = run_gh12_pitch_boundary(t00, pa)
    gh05 = run_gh05_pitcher_change(pa)
    gh06 = run_gh06_half_inning_spillover(pa)
    dml_lp = run_dml_and_lp(pa, n_perm=200, seed=42)

    stat_out = {
        "n_ref_games": n_ref,
        "n_eval_games": n_eval,
        "gh12_pitch_boundary": gh12,
        "gh05_pitcher_change": gh05,
        "gh06_half_inning": gh06,
        "dml_and_lp": dml_lp,
    }
    (ROOT / "output/g_stat_metrics_2026train_v1.json").write_text(
        json.dumps(stat_out, indent=2, ensure_ascii=False)
    )
    print("Saved statistical suite checkpoint.", flush=True)

    print("Running DL & Vector Space Suite (5 seeds, y_reach)...", flush=True)
    dl_reach = run_dl_and_vector_2026(pa, target_col="y_reach", seeds=(42, 43, 44, 45, 46))
    (ROOT / "output/g_dl_reach_2026train_v1.json").write_text(
        json.dumps(dl_reach, indent=2, ensure_ascii=False)
    )

    print("Running DL & Vector Space Suite (5 seeds, a_first_pitch_swing)...", flush=True)
    dl_fps = run_dl_and_vector_2026(pa, target_col="a_first_pitch_swing", seeds=(42, 43, 44, 45, 46))

    out = {
        **stat_out,
        "dl_y_reach": dl_reach,
        "dl_a_first_pitch_swing": dl_fps,
    }
    out_path = ROOT / "output/g_empirical_metrics_2026train_v1.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"\nSaved empirical metrics to {out_path}")


if __name__ == "__main__":
    main()
