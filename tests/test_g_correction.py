"""Unit tests for G-Correction (BH-FDR, CKA, non-pad permutation)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_g_correction import bh_fdr, linear_cka


class GCorrectionTests(unittest.TestCase):
    def test_bh_fdr_monotone_and_bounded(self):
        qs = bh_fdr([0.005, 0.01, 0.50, 0.90])
        self.assertTrue(all(0.0 <= q <= 1.0 for q in qs))
        self.assertLessEqual(qs[0], qs[1])
        self.assertLessEqual(qs[1], qs[2])

    def test_cka_identity_is_one(self):
        rng = np.random.default_rng(0)
        X = rng.normal(size=(100, 16))
        self.assertAlmostEqual(linear_cka(X, X), 1.0, places=6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
