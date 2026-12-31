"""Setup-Transfer-3 / Remediation-II: Unit tests for Retrosheet ZIP CLI & OS role isolation."""
from __future__ import annotations

import csv
import io
import os
import stat
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.g_blind_qa.fixture_session import ContractStop
from src.g_blind_qa.retrosheet_cli import _commit_report_and_audit, _reserve_release_key, run_blind_qa_cli


def _write_synthetic_retrosheet_zip(
    zip_path: Path,
    year: int = 2023,
    n_games: int = 22,
    real_gid: bool = False,
    include_speed: bool = False,
    include_p_pre: bool = True,
) -> None:
    fields = [
        "gid", "pn", "inning", "top_bot", "vis_home", "batteam", "pitteam",
        "score_v", "score_h", "batter", "pitcher", "pitches", "nump", "pa",
        "single", "double", "triple", "hr", "walk", "iw", "hbp", "k",
        "outs_pre", "outs_post", "br1_pre", "br2_pre", "br3_pre",
        "br1_post", "br2_post", "br3_post", "runs", "gametype", "pbp",
    ]
    if include_p_pre:
        fields.extend(["p_pre", "pa_start_date", "p_available_date"])
    if include_speed:
        fields.append("release_speed")

    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields)
    w.writeheader()
    for g in range(n_games):
        gid = f"NYA{year}0501{g}" if real_gid else f"TEST-G{g:04d}"
        pn = 1
        for inning in (1, 2):
            for top_bot in (0, 1):
                outs = 0
                for p in range(5):
                    is_hit = 1 if p < 2 else 0
                    outs_post = outs if is_hit else min(3, outs + 1)
                    row = {
                        "gid": gid, "pn": pn, "inning": inning, "top_bot": top_bot, "vis_home": top_bot,
                        "batteam": "VIS" if top_bot == 0 else "HOM",
                        "pitteam": "HOM" if top_bot == 0 else "VIS",
                        "score_v": 0, "score_h": 0, "batter": f"b{p}", "pitcher": f"p{1-top_bot}",
                        "pitches": "SBX", "nump": 3, "pa": 1,
                        "single": is_hit, "double": 0, "triple": 0, "hr": 0, "walk": 0, "iw": 0, "hbp": 0,
                        "k": 1 if is_hit == 0 else 0,
                        "outs_pre": outs, "outs_post": outs_post,
                        "br1_pre": "", "br2_pre": "", "br3_pre": "",
                        "br1_post": "", "br2_post": "", "br3_post": "",
                        "runs": 0, "gametype": "regular", "pbp": "full",
                    }
                    if include_p_pre:
                        row["p_pre"] = 0.15 if g % 2 == 0 else 0.45
                        row["pa_start_date"] = f"{year}-05-01"
                        row["p_available_date"] = f"{year}-04-30"
                    if include_speed:
                        row["release_speed"] = 95.0
                    w.writerow(row)
                    pn += 1
                    outs = outs_post

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{year}plays.csv", buf.getvalue())


class RetrosheetCLITests(unittest.TestCase):
    def test_01_synthetic_zip_cli_succeeds_with_banded_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            zpath = tmp_p / "2023csvs.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=22)
            out_dir = tmp_p / "out"
            res = run_blind_qa_cli(zpath, year=2023, output_dir=out_dir, mode="synthetic", qa_stage="blind_qa_2", allowed_root=tmp_p)
            self.assertEqual(res["annual_games"], {"lower": 20, "upper": 30})
            self.assertTrue((out_dir / "blind_qa_summary_2023_blind_qa_2_synthetic.json").exists())
            self.assertTrue((out_dir / "audit_2023_blind_qa_2_synthetic.jsonl").exists())

    def test_02_production_mode_refused_without_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            zpath = tmp_p / "2023csvs.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=5)
            with self.assertRaises(ContractStop) as ctx:
                run_blind_qa_cli(zpath, year=2023, output_dir=tmp_p / "out", mode="production")
            self.assertEqual(str(ctx.exception), "PRODUCTION_MODE_UNAPPROVED")

    def test_03_real_gid_rejected_in_synthetic_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            zpath = tmp_p / "2023csvs.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=2, real_gid=True, include_p_pre=False)
            with self.assertRaises(ContractStop) as ctx:
                run_blind_qa_cli(zpath, year=2023, output_dir=tmp_p / "out", mode="synthetic")
            self.assertEqual(str(ctx.exception), "REAL_DATA_DENIED_IN_SYNTHETIC_MODE")

    def test_04_velocity_column_in_zip_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            zpath = tmp_p / "2023csvs.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=2, include_speed=True)
            with self.assertRaises(ContractStop) as ctx:
                run_blind_qa_cli(zpath, year=2023, output_dir=tmp_p / "out", mode="synthetic")
            self.assertEqual(str(ctx.exception), "FORBIDDEN_COLUMN")

    def test_05_final360_path_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            zpath = tmp_p / "final_360_test.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=2)
            with self.assertRaises(ContractStop) as ctx:
                run_blind_qa_cli(zpath, year=2023, output_dir=tmp_p / "out", mode="synthetic")
            self.assertEqual(str(ctx.exception), "FORBIDDEN_INPUT_PARTITION")

    def test_06_blind_qa_1_succeeds_without_p_pre_and_qa2_rejects_missing_p_pre(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            zpath = tmp_p / "2023csvs.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=22, include_p_pre=False)
            res = run_blind_qa_cli(zpath, year=2023, output_dir=tmp_p / "out1", mode="synthetic", qa_stage="blind_qa_1")
            self.assertEqual(res["qa_mode"], "blind_qa_1")
            self.assertNotIn("support_yield", res)
            with self.assertRaises(ContractStop) as ctx:
                run_blind_qa_cli(zpath, year=2023, output_dir=tmp_p / "out2", mode="synthetic", qa_stage="blind_qa_2")
            self.assertEqual(str(ctx.exception), "MISSING_AUTHENTICATED_P_PRE")

    def test_07_pre_open_outside_allowed_root_and_corrupt_zip_sanitized(self) -> None:
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            zpath = Path(tmp1) / "2023csvs.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=2)
            with self.assertRaises(ContractStop) as ctx:
                run_blind_qa_cli(zpath, year=2023, output_dir=Path(tmp2) / "out", mode="synthetic", allowed_root=Path(tmp2))
            self.assertEqual(str(ctx.exception), "INPUT_OUTSIDE_ALLOWED_ROOT")

            corrupt = Path(tmp1) / "corrupt.zip"
            corrupt.write_bytes(b"not-a-zip")
            with self.assertRaises(ContractStop) as ctx2:
                run_blind_qa_cli(corrupt, year=2023, output_dir=Path(tmp1) / "out2", mode="synthetic")
            self.assertEqual(str(ctx2.exception), "READ_DENIED")

    def test_08_atomic_dual_commit_leaves_no_partial_report_on_audit_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            out_file = tmp_p / "report.json"
            audit_ro_dir = tmp_p / "ro_audit"
            audit_ro_dir.mkdir()
            os.chmod(audit_ro_dir, stat.S_IRUSR | stat.S_IXUSR)
            try:
                with self.assertRaises((ContractStop, OSError)):
                    _commit_report_and_audit(out_file, "{}", audit_ro_dir / "audit.jsonl", "{}\n")
                self.assertFalse(out_file.exists())
            finally:
                os.chmod(audit_ro_dir, stat.S_IRWXU)

    def test_09_qa1_header_rejects_p_pre_and_unknown_cols(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            zpath = tmp_p / "2023csvs.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=2, include_p_pre=True)
            with self.assertRaises(ContractStop) as ctx:
                run_blind_qa_cli(zpath, year=2023, output_dir=tmp_p / "out1", mode="synthetic", qa_stage="blind_qa_1")
            self.assertEqual(str(ctx.exception), "FORBIDDEN_QA1_COLUMN")

    def test_10_qa1_gameinfo_rejects_forbidden_col_and_non_finite_nump_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            zpath = tmp_p / "2023csvs.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=2, include_p_pre=False)
            # Inject gameinfo with p_pre
            with zipfile.ZipFile(zpath, "a") as zf:
                zf.writestr("2023gameinfo.csv", "gid,gametype,season,p_pre\nTEST-G0000,regular,2023,0.3\n")
            with self.assertRaises(ContractStop) as ctx:
                run_blind_qa_cli(zpath, year=2023, output_dir=tmp_p / "out1", mode="synthetic", qa_stage="blind_qa_1")
            self.assertEqual(str(ctx.exception), "FORBIDDEN_QA1_COLUMN")

            # Non-finite nump -> READ_DENIED
            zpath2 = tmp_p / "2023_nan.zip"
            with zipfile.ZipFile(zpath2, "w") as zf:
                zf.writestr(
                    "2023plays.csv",
                    "gid,pn,inning,top_bot,batteam,pitteam,score_v,score_h,outs_pre,outs_post,pitches,nump,pa,gametype\n"
                    "TEST-G0001,1,1,0,VIS,HOM,0,0,0,1,CX,nan,1,regular\n",
                )
            with self.assertRaises(ContractStop) as ctx2:
                run_blind_qa_cli(zpath2, year=2023, output_dir=tmp_p / "out2", mode="synthetic", qa_stage="blind_qa_1")
            self.assertEqual(str(ctx2.exception), "READ_DENIED")

    def test_11_pending_ledger_reservation_blocks_concurrent_release_and_approval_binding(self) -> None:
        import hashlib, json as _json
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            ledger = tmp_p / "ledger.txt"
            _reserve_release_key(ledger, "2023:blind_qa_1:synthetic:abc")
            with self.assertRaises(ContractStop) as ctx:
                _reserve_release_key(ledger, "2023:blind_qa_1:synthetic:abc")
            self.assertEqual(str(ctx.exception), "DUPLICATE_RELEASE_DENIED")

            # Approval manifest mismatch rejected
            zpath = tmp_p / "2023csvs.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=2, include_p_pre=False)
            manifest = tmp_p / "approval.json"
            manifest.write_text(_json.dumps({
                "qa_stage": "blind_qa_1", "season": 2024, "input_sha256": "wrong",
                "contract_sha256": "wrong", "approval_id": "A1", "output_spec_id": "S1",
            }), encoding="utf-8")
            m_sha = hashlib.sha256(manifest.read_bytes()).hexdigest()
            with self.assertRaises(ContractStop) as ctx2:
                run_blind_qa_cli(
                    zpath, year=2023, output_dir=tmp_p / "out", mode="synthetic", qa_stage="blind_qa_1",
                    approval_manifest_path=manifest, expected_manifest_sha256=m_sha,
                )
            self.assertEqual(str(ctx2.exception), "APPROVAL_BINDING_MISMATCH")


if __name__ == "__main__":
    unittest.main(verbosity=2)
