"""Setup-Transfer-3 / Remediation-2,5,6: Unit tests for Retrosheet ZIP CLI adapter."""
from __future__ import annotations

import csv
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.g_blind_qa.fixture_session import ContractStop
from src.g_blind_qa.retrosheet_cli import run_blind_qa_cli


def _write_synthetic_retrosheet_zip(zip_path: Path, year: int = 2023, n_games: int = 22, real_gid: bool = False, include_speed: bool = False) -> None:
    fields = [
        "gid", "pn", "inning", "top_bot", "vis_home", "batteam", "pitteam",
        "score_v", "score_h", "batter", "pitcher", "pitches", "nump", "pa",
        "single", "double", "triple", "hr", "walk", "iw", "hbp",
        "outs_pre", "outs_post", "br1_pre", "br2_pre", "br3_pre",
        "br1_post", "br2_post", "br3_post", "runs", "gametype", "pbp", "p_pre",
    ]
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
                        "outs_pre": outs, "outs_post": outs_post,
                        "br1_pre": "", "br2_pre": "", "br3_pre": "",
                        "br1_post": "", "br2_post": "", "br3_post": "",
                        "runs": 0, "gametype": "regular", "pbp": "full",
                        "p_pre": 0.15 if g % 2 == 0 else 0.45,
                    }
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
            res = run_blind_qa_cli(zpath, year=2023, output_dir=out_dir, mode="synthetic", allowed_root=tmp_p)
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
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=2, real_gid=True)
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

    def test_06_blind_qa_1_mode_omits_support_and_u(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            zpath = tmp_p / "2023csvs.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=22)
            res = run_blind_qa_cli(zpath, year=2023, output_dir=tmp_p / "out", mode="synthetic", qa_stage="blind_qa_1")
            self.assertEqual(res["qa_mode"], "blind_qa_1")
            self.assertNotIn("support_yield", res)
            self.assertNotIn("effective_n", res)

    def test_07_pre_open_outside_allowed_root_and_traversal_denied(self) -> None:
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            zpath = Path(tmp1) / "2023csvs.zip"
            _write_synthetic_retrosheet_zip(zpath, year=2023, n_games=2)
            with self.assertRaises(ContractStop) as ctx:
                run_blind_qa_cli(zpath, year=2023, output_dir=Path(tmp2) / "out", mode="synthetic", allowed_root=Path(tmp2))
            self.assertEqual(str(ctx.exception), "INPUT_OUTSIDE_ALLOWED_ROOT")


if __name__ == "__main__":
    unittest.main(verbosity=2)
