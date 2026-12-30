"""Unit tests for G-Correction-Final 2,000-rep MC calibration & ESS helpers."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_g_correction_final import fast_mc_calibration


class GCorrectionFinalTests(unittest.TestCase):
    def test_fast_mc_smoke(self):
        res = fast_mc_calibration("S01_null", n_rep=30, n_games=60, n_boot=50, seed_base=99999)
        self.assertEqual(res["n_rep"], 30)
        self.assertGreaterEqual(res["ci95_coverage_of_zero"], 0.70)

    def test_final_metrics_if_present(self):
        p = ROOT / "output/g_correction_final_metrics_v1.json"
        if p.exists():
            d = json.loads(p.read_text())
            s01 = d["mc_calibration_2000rep"]["S01_null_600g"]
            self.assertLessEqual(s01["fpr_or_power_boot_alpha05"], 0.065)
            self.assertGreaterEqual(s01["ci95_coverage_of_zero"], 0.93)


if __name__ == "__main__":
    unittest.main(verbosity=2)
