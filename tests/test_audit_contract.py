"""Tests for real-data audit contract and velocity exclusion on 2026_train."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_sim.contract import assert_no_velocity_columns


class DataAuditContractTests(unittest.TestCase):
    def test_audit_metrics_generated_and_clean(self):
        metrics_path = ROOT / "output/g_data_audit_metrics_v1.json"
        self.assertTrue(metrics_path.exists(), "Run scripts/audit_train_1705.py first")
        data = json.loads(metrics_path.read_text())

        for t_id, info in data["tables"].items():
            with self.subTest(table=t_id):
                self.assertTrue(info["rows_match"])
                self.assertTrue(info["games_match"])
                self.assertTrue(info["sha256_match"])
                assert_no_velocity_columns(info["columns"])

        checks = data["audit_checks"]
        self.assertEqual(checks["years_present"], [2026])
        self.assertEqual(checks["duplicate_pitch_keys"], 0)
        self.assertGreater(checks["called_pitches_boundary_1_5in"], 10000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
