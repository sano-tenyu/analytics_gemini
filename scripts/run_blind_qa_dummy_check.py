#!/usr/bin/env python3
"""Run synthetic dummy Blind-QA check using BlindQAFixtureSession.

Only operates on synthetic dummy inputs inside an isolated TemporaryDirectory;
never touches real data.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.g_blind_qa.fixture_session import BlindQAFixtureSession


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    contract_path = ROOT / "output" / "G_K_N5_Blind_QA_Setup_Input_Output_Contract.json"
    session_src = ROOT / "src" / "g_blind_qa" / "fixture_session.py"
    contract_sha = sha256_file(contract_path)
    session_sha = sha256_file(session_src)

    with BlindQAFixtureSession(expected_contract_sha256=contract_sha) as session:
        # 1. split_games.csv (reference_fit < reference_calibration < confirm)
        with (session.root / "split_games.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["synthetic_game_id", "year", "split", "last_seen_date"])
            w.writerow(["TEST-G0001", "2022", "reference_fit", "2022-05-01"])
            w.writerow(["TEST-G0002", "2022", "reference_calibration", "2022-09-01"])
            w.writerow(["TEST-G0003", "2023", "confirm", "2023-05-01"])
            w.writerow(["TEST-G0004", "2024", "confirm", "2024-05-01"])
            w.writerow(["TEST-G0005", "2025", "confirm", "2025-05-01"])

        # 2. support_events.csv (no Y outcome column)
        with (session.root / "support_events.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["fixture_opportunity", "year", "has_next_opportunity", "history_complete", "classifiable_flag", "u_bin"])
            for i in range(1, 26):
                w.writerow([f"TEST-R{i:04d}", "2023", "yes", "yes", "yes", "below_zero" if i % 2 else "zero_or_above"])

        # 3. measurement_pairs.csv (no U exposure column)
        with (session.root / "measurement_pairs.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["fixture_pair", "year", "reconstructed", "independent_reference"])
            for i in range(1, 26):
                w.writerow([f"TEST-R{i:04d}", "2023", "swing" if i % 2 else "take", "swing" if i % 2 else "take"])

        session.validate_fixed_split()
        support_rows = session.read_fixture("support_events.csv", "support")
        meas_rows = session.read_fixture("measurement_pairs.csv", "measurement")

        agg_rows = [
            session.aggregate_fixture(2023, "observed_opportunities", 124, 150, 30),
            session.aggregate_fixture(2023, "swing_measurement_agreement", 196, 200, 50),
            session.aggregate_fixture(2023, "support_yield", 10, 100, 10),  # below minimum_cell -> withheld
        ]
        session.write_report(agg_rows)
        session.write_audit()

        report_data = json.loads((session.root / "report.json").read_text(encoding="utf-8"))
        audit_lines = (session.root / "audit.jsonl").read_text(encoding="utf-8").strip().splitlines()

        print(json.dumps({
            "status": "DUMMY_QA_PASS",
            "support_rows": len(support_rows),
            "measurement_rows": len(meas_rows),
            "report_rows": len(report_data),
            "released_metrics": [r["metric_id"] for r in report_data if r["status"] == "released"],
            "withheld_metrics": [r["metric_id"] for r in report_data if r["status"] == "withheld"],
            "audit_log_entries": len(audit_lines),
            "contract_sha256": contract_sha,
            "fixture_session_sha256": session_sha,
        }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
