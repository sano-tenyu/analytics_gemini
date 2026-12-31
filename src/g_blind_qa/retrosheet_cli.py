"""Setup-Transfer-3 / Remediation-2,5,6: Retrosheet ZIP CLI with pre-open guards, mode separation, and banded blinded output."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import stat
import sys
from tempfile import TemporaryDirectory
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.g_blind_qa.fixture_session import ContractStop
from src.g_blind_qa.ic02a_builder import build_ic02a_opportunities
from src.g_blind_qa.qa_aggregator import (
    band_count,
    band_rate,
    summarize_measurement_blinded,
    summarize_support_blinded,
    validate_whitelisted_output,
)
from src.g_blind_qa.retrosheet_parser import reject_velocity_columns

_DEFAULT_CONTRACT = ROOT / "output" / "G_K_N5_Blind_QA_Setup_Input_Output_Contract.json"
_FORBIDDEN_PATH_TOKENS = ("final360", "final_360", "mixed", "combined", "all_games", "all_season")
_MAX_ZIP_BYTES = 128 * 1024 * 1024


def _load_and_verify_contract(contract_path: Path, expected_sha256: str | None = None) -> tuple[dict, str]:
    raw = contract_path.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and actual_sha != expected_sha256:
        raise ContractStop("CODE_HASH_MISMATCH")
    return json.loads(raw.decode("utf-8")), actual_sha


def _validate_input_file_pre_open(path: Path, allowed_root: Path | None = None) -> None:
    """Strict pre-open boundary check: root confinement, no traversal, no symlinks/hardlinks, no forbidden partitions."""
    raw_str = str(path)
    low = raw_str.lower()
    if any(tok in low for tok in _FORBIDDEN_PATH_TOKENS):
        raise ContractStop("FORBIDDEN_INPUT_PARTITION")
    if ".." in path.parts:
        raise ContractStop("PATH_TRAVERSAL_DENIED")
    if path.is_symlink():
        raise ContractStop("SYMLINK_DENIED")
    if not path.exists():
        raise ContractStop("INPUT_NOT_FOUND")
    resolved = path.resolve()
    if allowed_root is not None:
        root_res = allowed_root.resolve()
        if not resolved.is_relative_to(root_res):
            raise ContractStop("INPUT_OUTSIDE_ALLOWED_ROOT")
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > _MAX_ZIP_BYTES:
        raise ContractStop("FILE_BOUNDARY")


def load_retrosheet_zip_rows(
    zip_path: Path,
    year: int,
    synthetic_only: bool = True,
    allowed_root: Path | None = None,
) -> tuple[list[dict], dict]:
    """Load regular-season plays and gameinfo from a Retrosheet-schema ZIP after pre-open checks."""
    _validate_input_file_pre_open(zip_path, allowed_root=allowed_root)
    if year not in {2022, 2023, 2024, 2025}:
        raise ContractStop("UNAPPROVED_YEAR_PARTITION")

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            # Reject zip-slip traversal or symlink entries inside archive
            if ".." in Path(info.filename).parts or info.filename.startswith("/"):
                raise ContractStop("ARCHIVE_TRAVERSAL_DENIED")
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ContractStop("ARCHIVE_SYMLINK_DENIED")

        plays_name = f"{year}plays.csv"
        games_name = f"{year}gameinfo.csv"
        if plays_name not in zf.namelist():
            raise ContractStop("SCHEMA_DENIED")

        with zf.open(plays_name) as pf:
            reader = csv.DictReader(io.TextIOWrapper(pf, encoding="utf-8"))
            if not reader.fieldnames:
                raise ContractStop("SCHEMA_DENIED")
            reject_velocity_columns(reader.fieldnames)
            plays = [row for row in reader if row.get("gametype") == "regular"]

        game_meta: dict[str, dict] = {}
        if games_name in zf.namelist():
            with zf.open(games_name) as gf:
                g_reader = csv.DictReader(io.TextIOWrapper(gf, encoding="utf-8"))
                for grow in g_reader:
                    game_meta[str(grow.get("gid", ""))] = grow

    if synthetic_only and any(not str(r.get("gid", "")).startswith("TEST-") for r in plays):
        raise ContractStop("REAL_DATA_DENIED_IN_SYNTHETIC_MODE")
    return plays, game_meta


def _write_atomic_exclusive(target_path: Path, content: str) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target_path.parent) as held:
        staged = Path(held) / "staged"
        staged.touch(mode=0o600, exist_ok=False)
        staged.write_text(content, encoding="utf-8")
        os.link(staged, target_path)


def run_blind_qa_cli(
    zip_path: Path,
    year: int,
    output_dir: Path,
    mode: str = "synthetic",
    qa_stage: str = "blind_qa_2",
    contract_path: Path = _DEFAULT_CONTRACT,
    expected_contract_sha256: str | None = None,
    allowed_root: Path | None = None,
) -> dict:
    """Execute blinded QA summary on a Retrosheet-schema ZIP.

    - `qa_stage == "blind_qa_1"`: p_pre-independent structural/first-pitch QA only (U/support omitted).
    - `qa_stage == "blind_qa_2"`: p_pre-coupled support & ESS QA.
    - `mode == "production"`: hard-blocked unless `approval.live_qa == True`,
      `approval.vm_built == True`, `network_during_qa == "disabled"`, and `expected_contract_sha256` matches.
    """
    contract, contract_sha = _load_and_verify_contract(contract_path, expected_sha256=expected_contract_sha256)
    if mode == "production":
        approval = contract.get("approval", {})
        if not (approval.get("live_qa", False) and approval.get("vm_built", False)):
            raise ContractStop("PRODUCTION_MODE_UNAPPROVED")
        if contract.get("vm_isolation_policy", {}).get("network_during_qa") != "disabled":
            raise ContractStop("NETWORK_DENIED")
        if expected_contract_sha256 is None:
            raise ContractStop("CONTRACT_HASH_REQUIRED")
    elif mode != "synthetic":
        raise ContractStop("MODE_DENIED")

    plays, game_meta = load_retrosheet_zip_rows(
        zip_path, year=year, synthetic_only=(mode == "synthetic"), allowed_root=allowed_root
    )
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

    min_games = int(contract.get("release", {}).get("minimum_underlying_games", 20))
    min_cell = int(contract.get("release", {}).get("minimum_cell", 20))
    eligible_games = sup_sum.canonical_games >= min_games

    # M28 & Audit-4: suppress rates when below minimum_games/minimum_cell, and always band counts/rates
    fp_band = (
        band_rate(int(meas_sum["recovered"] or 0), int(meas_sum["total"] or 0), minimum_cell=min_cell)
        if eligible_games else None
    )

    if qa_stage == "blind_qa_1":
        payload = {
            "season": year,
            "qa_mode": "blind_qa_1",
            "annual_games": band_count(sup_sum.canonical_games, minimum_cell=min_cell),
            "observed_opportunities": band_count(sup_sum.origin_halves, minimum_cell=min_cell) if eligible_games else None,
            "state_match": band_count(sup_sum.state_valid_halves, minimum_cell=min_cell) if eligible_games else None,
            "first_pitch_recovery": fp_band,
        }
    elif qa_stage == "blind_qa_2":
        sup_band = (
            band_rate(sup_sum.supported_opportunities, sup_sum.origin_halves, minimum_cell=min_cell)
            if eligible_games else None
        )
        payload = {
            "season": year,
            "qa_mode": "blind_qa_2",
            "annual_games": band_count(sup_sum.canonical_games, minimum_cell=min_cell),
            "observed_opportunities": band_count(sup_sum.origin_halves, minimum_cell=min_cell) if eligible_games else None,
            "state_match": band_count(sup_sum.state_valid_halves, minimum_cell=min_cell) if eligible_games else None,
            "history_five": band_count(sup_sum.history_5pa_valid, minimum_cell=min_cell) if eligible_games else None,
            "first_pitch_recovery": fp_band,
            "support_yield": sup_band,
            "effective_n": {
                "kish_ess": band_count(int(sup_sum.kish_ess), minimum_cell=min_cell) if (eligible_games and sup_sum.kish_ess is not None) else None,
                "exposure_info_ess": band_count(int(sup_sum.exposure_info_ess), minimum_cell=min_cell) if (eligible_games and sup_sum.exposure_info_ess is not None) else None,
            },
        }
    else:
        raise ContractStop("MODE_DENIED")

    validate_whitelisted_output(payload)

    out_file = output_dir / f"blind_qa_summary_{year}_{qa_stage}_{mode}.json"
    _write_atomic_exclusive(out_file, json.dumps(payload, ensure_ascii=True, indent=2))

    audit_file = output_dir / f"audit_{year}_{qa_stage}_{mode}.jsonl"
    audit_entry = {
        "mode": mode,
        "qa_stage": qa_stage,
        "season": year,
        "contract_sha256": contract_sha,
        "decision": "allow",
    }
    _write_atomic_exclusive(audit_file, json.dumps(audit_entry, ensure_ascii=True) + "\n")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Blind-QA Retrosheet ZIP CLI (synthetic/production separated)")
    parser.add_argument("--zip", required=True, type=Path, help="Path to {year}csvs.zip")
    parser.add_argument("--year", required=True, type=int, help="Season year (2022-2025)")
    parser.add_argument("--output-dir", required=True, type=Path, help="Approved output directory")
    parser.add_argument("--mode", default="synthetic", choices=["synthetic", "production"])
    parser.add_argument("--qa-stage", default="blind_qa_2", choices=["blind_qa_1", "blind_qa_2"])
    parser.add_argument("--contract", default=_DEFAULT_CONTRACT, type=Path)
    parser.add_argument("--expected-contract-sha256", default=None)
    parser.add_argument("--allowed-root", default=None, type=Path)
    args = parser.parse_args(argv)
    result = run_blind_qa_cli(
        args.zip, args.year, args.output_dir,
        mode=args.mode, qa_stage=args.qa_stage,
        contract_path=args.contract,
        expected_contract_sha256=args.expected_contract_sha256,
        allowed_root=args.allowed_root,
    )
    if args.mode == "synthetic":
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(json.dumps({"status": "BLIND_QA_WRITTEN", "qa_stage": args.qa_stage}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
