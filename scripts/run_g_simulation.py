"""Run all 13 G-Simulation scenarios (S01-S13) across statistical and DL/vector pipelines."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_sim.contract import validate_dataframe_contract
from g_sim.dl_pipeline import run_dl_suite
from g_sim.generator import SCENARIO_DESCRIPTIONS, SimConfig, generate_scenario
from g_sim.statistical_pipeline import run_statistical_suite


def main() -> None:
    cfg = SimConfig(n_games=240, pas_per_game=36, seed=42)
    results = {}
    for sid, desc in SCENARIO_DESCRIPTIONS.items():
        df = generate_scenario(sid, cfg)
        validate_dataframe_contract(df)
        stat_res = run_statistical_suite(df)
        dl_res = run_dl_suite(df, seed=42)
        results[sid] = {
            "description": desc,
            "n_rows": len(df),
            "statistical": stat_res,
            "dl_vector": dl_res,
        }
        print(
            f"{sid}: dml_theta={stat_res['dml_theta']:+.4f} (p={stat_res['perm_p_value']:.3f}) | "
            f"M02={dl_res['loss_m02_sx']:.4f} M05_GRU={dl_res['loss_m05_gru']:.4f} "
            f"M06_Shuf={dl_res['loss_m06_shuffled']:.4f} | "
            f"R_pos={dl_res['R_pos']:.3f} cos={dl_res['cos_pos_neg']:+.3f}"
        )

    out_path = ROOT / "output/g_simulation_metrics_v1.json"
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"\nSaved metrics to {out_path}")


if __name__ == "__main__":
    main()
