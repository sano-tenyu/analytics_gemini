"""Unit tests for forward-only 2026_train feature pipeline (no leak, no velocity)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_emp.features import load_2026_train
from g_sim.contract import assert_no_velocity_columns


class EmpiricalPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pa, cls.t00 = load_2026_train()

    def test_no_velocity_columns(self):
        assert_no_velocity_columns(self.pa.columns)
        assert_no_velocity_columns(self.t00.columns)

    def test_reference_eval_split_counts(self):
        n_ref = self.pa.loc[self.pa["is_ref_period"] == 1, "game_pk"].nunique()
        n_eval = self.pa.loc[self.pa["is_ref_period"] == 0, "game_pk"].nunique()
        self.assertEqual(n_ref, 328)
        self.assertEqual(n_eval, 1377)

    def test_ineligible_pas_excluded(self):
        bad = self.pa[self.pa["events"].isin(["truncated_pa", "intent_walk"]) | (self.pa["is_mid_pa_chg"] == 1)]
        self.assertTrue((bad["is_eligible_pa"] == 0).all())
        self.assertTrue(bad["y_reach"].isna().all())

    def test_prior_skill_no_same_day_leak(self):
        # First game of a batter in eval period must not include that game's outcome
        elig = self.pa[self.pa["is_eligible_pa"] == 1]
        ref_mean = elig.loc[elig["is_ref_period"] == 1, "y_reach"].mean()
        first_day = elig.sort_values(["batter", "game_date"]).groupby("batter").first()
        self.assertTrue(((first_day["prior_batter_reach"] - ref_mean).abs() < 1e-9).all())


if __name__ == "__main__":
    unittest.main(verbosity=2)
