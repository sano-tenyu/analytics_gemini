"""Setup-Transfer-3 / Remediation-III: Retrosheet ZIP CLI with QA-1 schema isolation, QA-2 hard lock, and 1-time release."""
from __future__ import annotations

import argparse
import csv
import fcntl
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
from src.g_blind_qa.ic02a_builder import build_ic02a_opportunities, build_qa1_structure_and_measurement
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
_MAX_UNCOMPRESSED_BYTES = 512 * 1024 * 1024

QA1_ALLOWED_PLAY_COLUMNS: frozenset[str] = frozenset({
    "gid", "pn", "inning", "top_bot", "vis_home", "batteam", "pitteam",
    "score_v", "score_h", "batter", "pitcher", "pitches", "nump", "pa",
    "single", "double", "triple", "hr", "walk", "iw", "hbp", "k",
    "sh", "sf", "fc", "roe", "xi", "othout", "noout", "gdp", "othdp", "tp",
    "outs_pre", "outs_post", "br1_pre", "br2_pre", "br3_pre",
    "br1_post", "br2_post", "br3_post", "runs", "gametype", "pbp",
})


def _load_and_verify_contract(contract_path: Path, expected_sha256: str | None = None) -> tuple[dict, str]:
    raw = contract_path.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and actual_sha != expected_sha256:
        raise ContractStop("CODE_HASH_MISMATCH")
    return json.loads(raw.decode("utf-8")), actual_sha


def _open_verified_regular_file(path: Path, allowed_root: Path | None = None) -> bytes:
    """Single safe open via O_NOFOLLOW (TOCTOU-resistant), enforcing root, size, and non-symlink."""
    low = str(path).lower()
    if any(tok in low for tok in _FORBIDDEN_PATH_TOKENS):
        raise ContractStop("FORBIDDEN_INPUT_PARTITION")
    if ".." in path.parts:
        raise ContractStop("PATH_TRAVERSAL_DENIED")
    if path.is_symlink():
        raise ContractStop("SYMLINK_DENIED")
    if not path.exists():
        raise ContractStop("INPUT_NOT_FOUND")
    if allowed_root is not None:
        if not path.resolve().is_relative_to(allowed_root.resolve()):
            raise ContractStop("INPUT_OUTSIDE_ALLOWED_ROOT")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError as exc:
        raise ContractStop("SYMLINK_DENIED") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > _MAX_ZIP_BYTES:
            raise ContractStop("FILE_BOUNDARY")
        with os.fdopen(fd, "rb") as stream:
            fd = -1
            data = stream.read(_MAX_ZIP_BYTES + 1)
            if len(data) > _MAX_ZIP_BYTES:
                raise ContractStop("FILE_BOUNDARY")
            return data
    finally:
        if fd != -1:
            os.close(fd)


def load_retrosheet_zip_rows(
    zip_path: Path,
    year: int,
    qa_stage: str = "blind_qa_1",
    synthetic_only: bool = True,
    allowed_root: Path | None = None,
) -> tuple[list[dict], dict]:
    """Load regular-season plays and gameinfo with strict member allowlist and QA-1 column projection."""
    if year not in {2022, 2023, 2024, 2025}:
        raise ContractStop("UNAPPROVED_YEAR_PARTITION")

    raw_bytes = _open_verified_regular_file(zip_path, allowed_root=allowed_root)

    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
            plays_name = f"{year}plays.csv"
            games_name = f"{year}gameinfo.csv"
            allowed_members = {plays_name, games_name}
            total_uncompressed = 0
            seen_names: set[str] = set()
            for info in zf.infolist():
                if ".." in Path(info.filename).parts or info.filename.startswith("/"):
                    raise ContractStop("ARCHIVE_TRAVERSAL_DENIED")
                if (info.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ContractStop("ARCHIVE_SYMLINK_DENIED")
                if info.filename in seen_names:
                    raise ContractStop("SCHEMA_DENIED")
                # II11: Reject any unregistered archive member
                if info.filename not in allowed_members:
                    raise ContractStop("UNREGISTERED_ARCHIVE_MEMBER")
                seen_names.add(info.filename)
                total_uncompressed += info.file_size
                if total_uncompressed > _MAX_UNCOMPRESSED_BYTES:
                    raise ContractStop("ARCHIVE_SIZE_EXCEEDED")

            if plays_name not in seen_names:
                raise ContractStop("SCHEMA_DENIED")

            with zf.open(plays_name) as pf:
                reader = csv.DictReader(io.TextIOWrapper(pf, encoding="utf-8"))
                if not reader.fieldnames:
                    raise ContractStop("SCHEMA_DENIED")
                reject_velocity_columns(reader.fieldnames)
                if qa_stage == "blind_qa_2":
                    required_p = {"p_pre", "pa_start_date", "p_available_date"}
                    if not required_p <= set(reader.fieldnames):
                        raise ContractStop("MISSING_AUTHENTICATED_P_PRE")
                    plays = [row for row in reader if row.get("gametype") == "regular"]
                else:
                    # II02: QA-1 never retains p_pre / U / p-date columns in parsed records
                    keep_cols = [c for c in reader.fieldnames if c in QA1_ALLOWED_PLAY_COLUMNS]
                    plays = [
                        {c: row[c] for c in keep_cols}
                        for row in reader
                        if row.get("gametype") == "regular"
                    ]

            game_meta: dict[str, dict] = {}
            if games_name in seen_names:
                with zf.open(games_name) as gf:
                    g_reader = csv.DictReader(io.TextIOWrapper(gf, encoding="utf-8"))
                    for grow in g_reader:
                        game_meta[str(grow.get("gid", ""))] = grow
    except ContractStop:
        raise
    except (zipfile.BadZipFile, UnicodeError, csv.Error, KeyError, ValueError, TypeError, OSError):
        raise ContractStop("READ_DENIED") from None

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


def _commit_report_and_audit(
    out_file: Path,
    report_payload: str,
    audit_file: Path,
    audit_payload: str,
) -> None:
    """II08/R23: Stage report privately so `out_file` is never visible before `audit_file` succeeds."""
    out_file.parent.mkdir(parents=True, exist_ok=True)
    audit_file.parent.mkdir(parents=True, exist_ok=True)
    if out_file.exists() or audit_file.exists():
        raise OSError("Target already exists")
    with TemporaryDirectory(dir=out_file.parent) as held:
        staged_report = Path(held) / "staged_report.json"
        _write_atomic_exclusive(staged_report, report_payload)
        _write_atomic_exclusive(audit_file, audit_payload)
        try:
            os.link(staged_report, out_file)
        except OSError:
            try:
                audit_file.unlink(missing_ok=True)
            except OSError:
                pass
            raise


def _check_and_reserve_one_time_release(
    ledger_path: Path,
    release_key: str,
) -> None:
    """II05: Persistent flock-protected one-time disclosure check across output destinations."""
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            fh.seek(0)
            existing = {line.strip() for line in fh if line.strip()}
            if release_key in existing:
                raise ContractStop("DUPLICATE_RELEASE_DENIED")
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def _record_one_time_release(ledger_path: Path, release_key: str) -> None:
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            fh.seek(0)
            existing = {line.strip() for line in fh if line.strip()}
            if release_key in existing:
                raise ContractStop("DUPLICATE_RELEASE_DENIED")
            fh.write(release_key + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def run_blind_qa_cli(
    zip_path: Path,
    year: int,
    output_dir: Path,
    mode: str = "synthetic",
    qa_stage: str = "blind_qa_1",
    contract_path: Path = _DEFAULT_CONTRACT,
    expected_contract_sha256: str | None = None,
    allowed_root: Path | None = None,
    release_ledger_path: Path | None = None,
) -> dict:
    """Execute blinded QA summary with strict QA-1/QA-2 separation and one-time release enforcement."""
    contract, contract_sha = _load_and_verify_contract(contract_path, expected_sha256=expected_contract_sha256)
    if mode == "production":
        approval = contract.get("approval", {})
        if not (approval.get("live_qa", False) and approval.get("vm_built", False)):
            raise ContractStop("PRODUCTION_MODE_UNAPPROVED")
        if qa_stage == "blind_qa_2" and not (
            approval.get("reference_model_frozen", False) and approval.get("qa2_acl_verified", False)
        ):
            raise ContractStop("PRODUCTION_MODE_UNAPPROVED")
        if contract.get("vm_isolation_policy", {}).get("network_during_qa") != "disabled":
            raise ContractStop("NETWORK_DENIED")
        if expected_contract_sha256 is None:
            raise ContractStop("CONTRACT_HASH_REQUIRED")
    elif mode != "synthetic":
        raise ContractStop("MODE_DENIED")

    if qa_stage not in {"blind_qa_1", "blind_qa_2"}:
        raise ContractStop("MODE_DENIED")

    plays, game_meta = load_retrosheet_zip_rows(
        zip_path, year=year, qa_stage=qa_stage, synthetic_only=(mode == "synthetic"), allowed_root=allowed_root
    )

    input_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    ledger_file = release_ledger_path or (
        (allowed_root.resolve() / ".blind_qa_release_ledger.txt")
        if allowed_root is not None
        else (output_dir.resolve().parent / ".blind_qa_release_ledger.txt")
    )
    release_key = f"{year}:{qa_stage}:{mode}:{input_sha}"
    _check_and_reserve_one_time_release(ledger_file, release_key)

    by_game: dict[str, list[dict]] = {}
    for row in plays:
        by_game.setdefault(str(row["gid"]), []).append(row)

    min_games = int(contract.get("release", {}).get("minimum_underlying_games", 20))
    min_cell = int(contract.get("release", {}).get("minimum_cell", 20))

    if qa_stage == "blind_qa_1":
        total_games = 0
        total_halves = 0
        total_valid = 0
        all_meas = []
        try:
            for gid, rows in by_game.items():
                s_sum, meas = build_qa1_structure_and_measurement(rows, season=year, game_meta=game_meta.get(gid))
                total_games += s_sum.canonical_games
                total_halves += s_sum.origin_halves
                total_valid += s_sum.state_valid_halves
                all_meas.extend(meas)
        except ContractStop:
            raise
        except (KeyError, ValueError, TypeError):
            raise ContractStop("READ_DENIED") from None
        meas_sum = summarize_measurement_blinded(all_meas)
        eligible_games = total_games >= min_games
        payload = {
            "season": year,
            "qa_mode": "blind_qa_1",
            "annual_games": band_count(total_games, minimum_cell=min_cell),
            "observed_opportunities": band_count(total_halves, minimum_cell=min_cell) if eligible_games else None,
            "state_match": band_count(total_valid, minimum_cell=min_cell) if eligible_games else None,
            "first_pitch_recovery": band_rate(int(meas_sum["recovered"] or 0), int(meas_sum["total"] or 0), minimum_cell=min_cell) if eligible_games else None,
        }
    else:
        all_sup = []
        all_meas = []
        for gid, rows in by_game.items():
            sup, meas = build_ic02a_opportunities(rows, season=year, game_meta=game_meta.get(gid))
            all_sup.extend(sup)
            all_meas.extend(meas)
        # II03: Reject QA-2 if zero valid authenticated p_pre / U records exist
        if not any(r.u_exposure is not None for r in all_sup):
            raise ContractStop("MISSING_AUTHENTICATED_P_PRE")
        sup_sum = summarize_support_blinded(all_sup, season=year, min_cell=min_cell)
        meas_sum = summarize_measurement_blinded(all_meas)
        eligible_games = sup_sum.canonical_games >= min_games
        payload = {
            "season": year,
            "qa_mode": "blind_qa_2",
            "annual_games": band_count(sup_sum.canonical_games, minimum_cell=min_cell),
            "observed_opportunities": band_count(sup_sum.origin_halves, minimum_cell=min_cell) if eligible_games else None,
            "state_match": band_count(sup_sum.state_valid_halves, minimum_cell=min_cell) if eligible_games else None,
            "history_five": band_count(sup_sum.history_5pa_valid, minimum_cell=min_cell) if eligible_games else None,
            "first_pitch_recovery": band_rate(int(meas_sum["recovered"] or 0), int(meas_sum["total"] or 0), minimum_cell=min_cell) if eligible_games else None,
            "support_yield": band_rate(sup_sum.supported_opportunities, sup_sum.origin_halves, minimum_cell=min_cell) if eligible_games else None,
            "effective_n": {
                "kish_ess": band_count(int(sup_sum.kish_ess), minimum_cell=min_cell) if (eligible_games and sup_sum.kish_ess is not None) else None,
                "exposure_info_ess": band_count(int(sup_sum.exposure_info_ess), minimum_cell=min_cell) if (eligible_games and sup_sum.exposure_info_ess is not None) else None,
            },
        }

    validate_whitelisted_output(payload)

    out_file = output_dir / f"blind_qa_summary_{year}_{qa_stage}_{mode}.json"
    audit_file = output_dir / f"audit_{year}_{qa_stage}_{mode}.jsonl"
    audit_entry = {
        "mode": mode,
        "qa_stage": qa_stage,
        "season": year,
        "contract_sha256": contract_sha,
        "decision": "allow",
    }
    _commit_report_and_audit(
        out_file, json.dumps(payload, ensure_ascii=True, indent=2),
        audit_file, json.dumps(audit_entry, ensure_ascii=True) + "\n",
    )
    _record_one_time_release(ledger_file, release_key)
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Blind-QA Retrosheet ZIP CLI (synthetic/production separated)")
    parser.add_argument("--zip", required=True, type=Path, help="Path to {year}csvs.zip")
    parser.add_argument("--year", required=True, type=int, help="Season year (2022-2025)")
    parser.add_argument("--output-dir", required=True, type=Path, help="Approved output directory")
    parser.add_argument("--mode", default="synthetic", choices=["synthetic", "production"])
    parser.add_argument("--qa-stage", default="blind_qa_1", choices=["blind_qa_1", "blind_qa_2"])
    parser.add_argument("--contract", default=_DEFAULT_CONTRACT, type=Path)
    parser.add_argument("--expected-contract-sha256", default=None)
    parser.add_argument("--allowed-root", default=None, type=Path)
    args = parser.parse_args(argv)
    try:
        result = run_blind_qa_cli(
            args.zip, args.year, args.output_dir,
            mode=args.mode, qa_stage=args.qa_stage,
            contract_path=args.contract,
            expected_contract_sha256=args.expected_contract_sha256,
            allowed_root=args.allowed_root,
        )
    except ContractStop as exc:
        # II09: Sanitized structured reason on stderr with zero traceback
        print(json.dumps({"status": "DENIED", "reason": str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 1
    except OSError:
        print(json.dumps({"status": "DENIED", "reason": "WRITE_DENIED"}, ensure_ascii=True), file=sys.stderr)
        return 1

    if args.mode == "synthetic":
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(json.dumps({"status": "BLIND_QA_WRITTEN", "qa_stage": args.qa_stage}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
