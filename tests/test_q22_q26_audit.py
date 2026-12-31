"""Unit tests for Q22-Q26 CR1 inference and dynamic BH-FDR recomputation."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_q22_q26_audit import bh_fdr, cr1_diff_inference, cr1_slope_inference


class Q22Q26Tests(unittest.TestCase):
    def test_cr1_slope_and_diff_run(self):
        rng = np.random.default_rng(1)
        g = np.repeat(np.arange(50), 20)
        t = rng.normal(size=1000)
        y = 0.2 * t + rng.normal(size=1000)
        res = cr1_slope_inference(t, y, g)
        self.assertAlmostEqual(res["theta"], 0.2, delta=0.1)
        self.assertLess(res["p_cr1"], 0.05)

        grp = (rng.random(1000) > 0.5).astype(int)
        res_d = cr1_diff_inference(y, grp, g)
        self.assertIn("p_cr1", res_d)

    def test_q22_q26_json_valid_if_present(self):
        p = ROOT / "output/g_q22_q26_audit_v1.json"
        if p.exists():
            d = json.loads(p.read_text())
            self.assertEqual(len(d["q23_bh_fdr_recomputed"]), 7)
            for row in d["q23_bh_fdr_recomputed"]:
                self.assertIsNotNone(row["p_exact_computed"])
                self.assertGreaterEqual(row["q_bh_recomputed"], row["p_exact_computed"] - 1e-12)


if __name__ == "__main__":
    unittest.main(verbosity=2)
