"""Gemini Blind-QA-Setup synthetic contract & rejection tests (26 tests)."""
from __future__ import annotations

import json
import os
import sys
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_blind_qa.fixture_session import BlindQAFixtureSession, ContractStop

SPLIT_HEADER = "synthetic_game_id,year,split,last_seen_date\n"
FIT = "TEST-G0001,2022,reference_fit,2022-07-01\n"
CAL = "TEST-G0002,2022,reference_calibration,2022-10-01\n"
CONFIRM = "TEST-G0003,2023,confirm,2023-04-01\n"
MEASUREMENT = "fixture_pair,year,reconstructed,independent_reference\nTEST-R0001,2023,swing,take\n"


class GeminiBlindQASetupTests(unittest.TestCase):
    def setUp(self):
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        self.session = contexts.enter_context(BlindQAFixtureSession())

    def make(self, name: str, contents: str) -> Path:
        path = self.session.root / name
        path.write_text(contents, encoding="utf-8")
        return path

    def stop(self, code: str, fn, *args) -> None:
        with self.assertRaisesRegex(ContractStop, f"^{code}$"):
            fn(*args)

    def test_01_exact_typed_synthetic_split_accepted(self):
        self.make("split_games.csv", SPLIT_HEADER + FIT + CAL + CONFIRM)
        self.session.validate_fixed_split()

    def test_02_allowed_measurement_lane_separate(self):
        self.make("measurement_pairs.csv", MEASUREMENT)
        self.assertEqual(len(self.session.read_fixture("measurement_pairs.csv", "measurement")), 1)
        self.stop("INPUT_DENIED", self.session.read_fixture, "measurement_pairs.csv", "support")

    def test_03_unknown_input_denied_before_read(self):
        self.make("not_approved.csv", MEASUREMENT)
        with patch.object(self.session, "_read_bytes") as reader:
            self.stop("INPUT_DENIED", self.session.read_fixture, "not_approved.csv", "measurement")
            reader.assert_not_called()

    def test_04_protected_final360_denied_before_read(self):
        self.make("final_360.csv", "synthetic placeholder")
        with patch.object(self.session, "_read_bytes") as reader:
            self.stop("INPUT_DENIED", self.session.read_fixture, "final_360.csv", "split")
            reader.assert_not_called()

    def test_05_absolute_host_path_denied(self):
        path = self.make("split_games.csv", SPLIT_HEADER + FIT + CAL + CONFIRM)
        self.stop("INPUT_DENIED", self.session.read_fixture, str(path), "split")

    def test_06_symlink_input_denied(self):
        dest = self.make("fixture_other.csv", SPLIT_HEADER + FIT + CAL + CONFIRM)
        (self.session.root / "split_games.csv").symlink_to(dest)
        self.stop("READ_DENIED", self.session.read_fixture, "split_games.csv", "split")

    def test_07_hardlink_input_denied(self):
        dest = self.make("fixture_other.csv", SPLIT_HEADER + FIT + CAL + CONFIRM)
        os.link(dest, self.session.root / "split_games.csv")
        self.stop("FILE_BOUNDARY", self.session.read_fixture, "split_games.csv", "split")

    def test_08_mixed_full_season_denied(self):
        self.make("split_games.csv", SPLIT_HEADER + FIT + CAL + CONFIRM + "TEST-G0004,2026,final_360,2026-09-27\n")
        self.stop("PARTITION_DENIED", self.session.validate_fixed_split)

    def test_09_extra_input_column_denied(self):
        self.make("measurement_pairs.csv", "fixture_pair,year,reconstructed,independent_reference,extra\nTEST-R0001,2023,swing,take,hidden\n")
        self.stop("SCHEMA_DENIED", self.session.read_fixture, "measurement_pairs.csv", "measurement")

    def test_10_speed_column_denied(self):
        self.make("support_events.csv", "fixture_opportunity,year,has_next_opportunity,history_complete,classifiable_flag,u_bin,release_speed\nTEST-R0001,2023,yes,yes,yes,below_zero,0\n")
        self.stop("SCHEMA_DENIED", self.session.read_fixture, "support_events.csv", "support")

    def test_11_y_column_denied_in_support(self):
        self.make("support_events.csv", "fixture_opportunity,year,has_next_opportunity,history_complete,classifiable_flag,u_bin,swing\nTEST-R0001,2023,yes,yes,yes,below_zero,swing\n")
        self.stop("SCHEMA_DENIED", self.session.read_fixture, "support_events.csv", "support")

    def test_12_reference_confirmation_overlap_denied(self):
        self.make("split_games.csv", SPLIT_HEADER + FIT + CAL + "TEST-G0001,2023,confirm,2023-04-01\n")
        self.stop("SPLIT_OVERLAP", self.session.validate_fixed_split)

    def test_13_fit_and_calibration_same_day_denied(self):
        self.make("split_games.csv", SPLIT_HEADER + FIT + "TEST-G0002,2022,reference_calibration,2022-07-01\n" + CONFIRM)
        self.stop("TIME_DENIED", self.session.validate_fixed_split)

    def test_14_reference_time_crosses_confirmation_denied(self):
        self.make("split_games.csv", SPLIT_HEADER + FIT + "TEST-G0002,2022,reference_calibration,2023-05-01\n" + CONFIRM)
        self.stop("TIME_DENIED", self.session.validate_fixed_split)

    def test_15_production_mode_denied(self):
        self.session.contract["prototype"]["mode"] = "live"
        self.stop("MODE_DENIED", self.session.validate_fixed_split)

    def test_16_individual_output_denied(self):
        self.stop("OUTPUT_DENIED", self.session.write_report, [{"game_id": "TEST-G0001", "swing": 1}])
        self.assertFalse((self.session.root / "report.json").exists())

    def test_17_effect_or_significance_field_denied(self):
        row = self.session.aggregate_fixture(2023, "observed_opportunities", 100, 150, 30)
        row.update(effect=0.1, p_value=0.03, q_value=0.05)
        self.stop("OUTPUT_DENIED", self.session.write_report, [row])

    def test_18_extra_granularity_denied(self):
        row = self.session.aggregate_fixture(2023, "observed_opportunities", 100, 150, 30)
        row["game_date"] = "2023-04-01"
        self.stop("OUTPUT_DENIED", self.session.write_report, [row])

    def test_19_small_cells_and_complements_withheld(self):
        small = self.session.aggregate_fixture(2023, "observed_opportunities", 19, 200, 25)
        perfect = self.session.aggregate_fixture(2023, "swing_measurement_agreement", 199, 200, 30)
        self.assertEqual(small["status"], "withheld")
        self.assertEqual(perfect["status"], "withheld")
        self.assertIsNone(small["lower"])
        self.assertIsNone(perfect["upper"])
        self.session.write_report([small, perfect])

    def test_20_count_and_rate_reports_are_bands(self):
        count = self.session.aggregate_fixture(2023, "observed_opportunities", 93, 160, 35)
        rate = self.session.aggregate_fixture(2023, "support_yield", 93, 160, 35)
        self.assertEqual((count["lower"], count["upper"]), (90, 100))
        self.assertEqual((rate["lower"], rate["upper"]), (0.55, 0.60))
        self.session.write_report([count, rate])

    def test_21_unauthenticated_numeric_output_rejected(self):
        row = self.session.aggregate_fixture(2023, "observed_opportunities", 100, 150, 30)
        row["lower"] = 193.3452
        self.stop("OUTPUT_DENIED", self.session.write_report, [row])

    def test_22_repeat_aggregate_denied(self):
        self.session.aggregate_fixture(2023, "support_yield", 80, 160, 35)
        self.stop("RELEASE_REPEAT", self.session.aggregate_fixture, 2023, "support_yield", 81, 160, 35)

    def test_23_report_is_atomic_and_refuses_overwrite(self):
        row = self.session.aggregate_fixture(2023, "support_yield", 80, 160, 35)
        old = self.make("report.json", "existing fixture report")
        self.stop("WRITE_DENIED", self.session.write_report, [row])
        self.assertEqual(old.read_text(), "existing fixture report")

    def test_24_error_is_safe_stop_and_sanitized_log(self):
        self.make("measurement_pairs.csv", "fixture_pair,year,reconstructed,independent_reference\nTEST-R0001,2023,sensitive_payload,take\n")
        self.stop("SCHEMA_DENIED", self.session.read_fixture, "measurement_pairs.csv", "measurement")
        with patch.object(self.session, "_read_bytes") as reader:
            self.stop("SESSION_STOPPED", self.session.read_fixture, "measurement_pairs.csv", "measurement")
            reader.assert_not_called()
        self.session.write_audit()
        entry = (self.session.root / "audit.jsonl").read_text()
        self.assertNotIn("sensitive_payload", entry)
        self.assertNotIn("measurement_pairs", entry)
        self.assertEqual(set(json.loads(entry)), {"step", "decision", "code"})
        self.assertFalse((self.session.root / "report.json").exists())

    def test_25_code_hash_tamper_detected(self):
        with self.assertRaisesRegex(ContractStop, "^CODE_HASH_MISMATCH$"):
            BlindQAFixtureSession(expected_contract_sha256="0" * 64)

    def test_26_network_enabled_during_qa_denied(self):
        self.session.contract["vm_isolation_policy"]["network_during_qa"] = "enabled"
        self.stop("NETWORK_DENIED", self.session.validate_fixed_split)


if __name__ == "__main__":
    unittest.main(verbosity=2)
