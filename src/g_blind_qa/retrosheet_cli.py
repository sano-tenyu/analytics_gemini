"""Setup-Transfer-3: Retrosheet ZIP/CSV CLI adapter with strict synthetic/production separation."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import stat
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.g_blind_qa.fixture_session import ContractStop
from src.g_blind_qa.ic02a_builder import build_ic02a_opportunities
from src.g_blind_qa.qa_aggregator import (
    summarize_measurement_blinded,
    summarize_support_blinded,
    suppress_small_cell,
    validate_whitelisted_output,
)
from src.g_blind_qa.retrosheet_parser import reject_velocity_columns

_DEFAULT_CONTRACT = ROOT / "output" / "G_K_N5_Blind_QA_Setup_Input_Output_Contract.json"
_FORBIDDEN_PATH_TOKENS = ("final360", "final_360", "mixed", "combined", "all_games", "all_season")


def _load_contract(contract_path: Path) -> dict:
    return json.loads(contract_path.read_text(encoding="utf-8"))


def _validate_input_file(path: Path) -> None:
    """Fail-closed path validation: no symlinks, no hardlinks, no forbidden partitions."""
    low = str(path).lower()
    if any(tok in low for tok in _FORBIDDEN_PATH_TOKENS):
        raise ContractStop("FORBIDDEN_INPUT_PARTITION")
    if path.is_symlink():
        raise ContractStop("SYMLINK_DENIED")
    if not path.exists():
        raise ContractStop("INPUT_NOT_FOUND")
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise ContractStop("FILE_BOUNDARY")


def load_retrosheet_zip_rows(zip_path: Path, year: int, synthetic_only: bool = True) -> tuple[list[dict], dict]:
    """Load regular-season plays and gameinfo from a Retrosheet-schema ZIP."""
    _validate_input_file(zip_path)
    if year not in {2022, 2023, 2024, 2025}:
        raise ContractStop("UNAPPROVED_YEAR_PARTITION")

    with zipfile.ZipFile(zip_path, "r") as zf:
        plays_name = f"{year}plays.csv"
        games_name = f"{year}gameinfo.csv"
        if plays_name not in zf.namelist():
            raise ContractStop("SCHEMA_DENIED")

        with zf.open(plays_name) as pf:
            reader = csv.DictReader(io.TextIOWrapper(pf, encoding="utf-8"))
            if not reader.fieldnames:
                raise ContractStop("SCHEMA_DENIED")
            reject_velocity_columns(reader.fieldnames)
            plays = [row for row in reader if row.get("gametype", "regular") == "regular"]

        game_meta: dict[str, dict] = {}
        if games_name in zf.namelist():
            with zf.open(games_name) as gf:
                g_reader = csv.DictReader(io.TextIOWrapper(gf, encoding="utf-8"))
                for grow in g_reader:
                    game_meta[str(grow.get("gid", ""))] = grow

    if synthetic_only and any(not str(r.get("gid", "")).startswith("TEST-") for r in plays):
        raise ContractStop("REAL_DATA_DENIED_IN_SYNTHETIC_MODE")
    return plays, game_meta


def run_blind_qa_cli(
    zip_path: Path,
    year: int,
    output_dir: Path,
    mode: str = "synthetic",
    contract_path: Path = _DEFAULT_CONTRACT,
) -> dict:
    """Execute blinded QA summary on a Retrosheet-schema ZIP.

    Production mode is hard-blocked until contract `approval.live_qa` is True
    and `vm_isolation_policy.network_during_qa == "disabled"`.
    """
    contract = _load_contract(contract_path)
    if mode == "production":
        if not contract.get("approval", {}).get("live_qa", False):
            raise ContractStop("PRODUCTION_MODE_UNAPPROVED")
        if contract.get("vm_isolation_policy", {}).get("network_during_qa") != "disabled":
            raise ContractStop("NETWORK_DENIED")
    elif mode != "synthetic":
        raise ContractStop("MODE_DENIED")

    plays, game_meta = load_retrosheet_zip_rows(zip_path, year=year, synthetic_only=(mode == "synthetic"))
    by_game: dict[str, list[dict]] = {}
    for row in plays:
        by_game.setdefault(str(row["gid"]), []).append(row)

    all_sup = []
    all_meas = []
    for gid, rows in by_game.items():
        sup, meas = build_ic02a_opportunities(rows, season=year, game_meta=game_meta.get(gid))
        all_sup.extend(sup)
        all_meas.extend(meas)

    sup_sum = summarize_support_blinded(all_sup, season=year)
    meas_sum = summarize_measurement_blinded(all_meas)

    payload = {
        "season": year,
        "annual_games": suppress_small_cell(sup_sum.canonical_games),
        "observed_opportunities": suppress_small_cell(sup_sum.origin_halves),
        "state_match": suppress_small_cell(sup_sum.state_valid_halves),
        "history_five": suppress_small_cell(sup_sum.history_5pa_valid),
        "first_pitch_recovery": meas_sum["recovery_rate"],
        "support_yield": (
            sup_sum.supported_opportunities / sup_sum.origin_halves
            if sup_sum.origin_halves > 0 else None
        ),
        "effective_n": {
            "kish_ess": sup_sum.kish_ess,
            "exposure_info_ess": sup_sum.exposure_info_ess,
        },
        "exclusion_counts": {k: suppress_small_cell(v) for k, v in sup_sum.exclusion_counts.items()},
    }
    validate_whitelisted_output(payload)

    output_dir.mkdir(parents=True, exist_ok=True)
    out_file = output_dir / f"blind_qa_summary_{year}_{mode}.json"
    out_file.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")

    audit_file = output_dir / f"audit_{year}_{mode}.jsonl"
    audit_entry = {
        "mode": mode,
        "season": year,
        "zip_sha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(),
        "contract_sha256": hashlib.sha256(contract_path.read_bytes()).hexdigest(),
        "decision": "allow",
    }
    audit_file.write_text(json.dumps(audit_entry, ensure_ascii=True) + "\n", encoding="utf-8")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Blind-QA Retrosheet ZIP CLI (synthetic/production separated)")
    parser.add_argument("--zip", required=True, type=Path, help="Path to {year}csvs.zip")
    parser.add_argument("--year", required=True, type=int, help="Season year (2022-2025)")
    parser.add_argument("--output-dir", required=True, type=Path, help="Approved output directory")
    parser.add_argument("--mode", default="synthetic", choices=["synthetic", "production"])
    parser.add_argument("--contract", default=_DEFAULT_CONTRACT, type=Path)
    args = parser.parse_args(argv)
    result = run_blind_qa_cli(args.zip, args.year, args.output_dir, mode=args.mode, contract_path=args.contract)
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
