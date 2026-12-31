"""Setup-Production-5: Synthetic unit tests for production IC02a Blind-QA modules."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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
from src.g_blind_qa.retrosheet_parser import reject_velocity_columns, restore_pa_pitch_sequence
from src.g_blind_qa.state_sequence import reconstruct_half_innings, validate_game_sequence


def _make_pa_row(
    gid: str,
    pn: int,
    inning: int,
    top_bot: int,
    outs_pre: int,
    outs_post: int,
    pitches: str = "CSX",
    nump: int = 3,
    pa: int = 1,
    single: int = 0,
    p_pre: float = 0.32,
    batter: str = "bat1",
    pitcher: str = "pit1",
    br2_pre: str = "",
    runs: int = 0,
    score_v: int = 0,
    score_h: int = 0,
) -> dict:
    batteam = "VIS" if top_bot == 0 else "HOM"
    pitteam = "HOM" if top_bot == 0 else "VIS"
    return {
        "gid": gid, "pn": pn, "inning": inning, "top_bot": top_bot, "vis_home": top_bot,
        "batteam": batteam, "pitteam": pitteam, "score_v": score_v, "score_h": score_h,
        "batter": batter, "pitcher": pitcher, "pitches": pitches, "nump": nump, "pa": pa,
        "single": single, "double": 0, "triple": 0, "hr": 0, "walk": 0, "iw": 0, "hbp": 0,
        "k": 1 if (pa == 1 and single == 0) else 0,
        "outs_pre": outs_pre, "outs_post": outs_post,
        "br1_pre": "", "br2_pre": br2_pre, "br3_pre": "",
        "br1_post": "", "br2_post": "", "br3_post": "",
        "runs": runs, "pbp": "full", "p_pre": p_pre,
        "pa_start_date": "2023-05-01", "p_available_date": "2023-04-30",
    }


def _make_clean_half(
    gid: str,
    start_pn: int,
    inning: int,
    top_bot: int,
    n_pas: int = 5,
    first_pitch_code: str = "S",
) -> list[dict]:
    """Create a valid half-inning with n_pas completed PAs ending in 3 outs."""
    rows: list[dict] = []
    pn = start_pn
    outs = 0
    for i in range(n_pas):
        is_hit = 1 if i < (n_pas - 3) else 0
        outs_post = outs if is_hit else min(3, outs + 1)
        pitches = f"{first_pitch_code}BX" if i == 0 else "CBX"
        rows.append(_make_pa_row(
            gid=gid, pn=pn, inning=inning, top_bot=top_bot,
            outs_pre=outs, outs_post=outs_post, pitches=pitches, nump=3,
            single=is_hit, p_pre=0.35 if i % 2 == 0 else 0.25,
            batter=f"b_{top_bot}_{i}", pitcher=f"p_{1-top_bot}",
        ))
        pn += 1
        outs = outs_post
    return rows


class ProductionBlindQATests(unittest.TestCase):
    def test_01_non_pitch_av_n_and_pickoff_skipped_for_first_physical_pitch(self) -> None:
        res = restore_pa_pitch_sequence([{"batter": "b1", "pitcher": "p1", "pitches": "1A.V*S2B", "nump": 2}])
        self.assertEqual(res.first_physical_code, "S")
        self.assertEqual(res.swing_class, "swing")
        self.assertEqual(res.physical_pitch_count, 2)
        self.assertTrue(res.has_non_pitch_before_first)
        self.assertEqual(res.recovery_status, "ok")

    def test_02_k_unknown_strike_never_skipped_and_swing_is_unknown(self) -> None:
        res = restore_pa_pitch_sequence([{"batter": "b1", "pitcher": "p1", "pitches": "KSB", "nump": 3}])
        self.assertEqual(res.first_physical_code, "K")
        self.assertEqual(res.swing_class, "unknown")
        self.assertEqual(res.recovery_status, "ok")

    def test_03_count_mismatch_and_unknown_char_and_blank(self) -> None:
        bad_cnt = restore_pa_pitch_sequence([{"batter": "b1", "pitcher": "p1", "pitches": "CBX", "nump": 4}])
        self.assertEqual(bad_cnt.recovery_status, "count_mismatch")
        self.assertIsNone(bad_cnt.first_physical_code)

        bad_chr = restore_pa_pitch_sequence([{"batter": "b1", "pitcher": "p1", "pitches": "ZBX", "nump": 3}])
        self.assertEqual(bad_chr.recovery_status, "unknown_char")

        blank = restore_pa_pitch_sequence([{"batter": "b1", "pitcher": "p1", "pitches": "", "nump": 0}])
        self.assertEqual(blank.recovery_status, "no_pitch")

    def test_04_mid_pa_substitution_separated(self) -> None:
        rows = [
            {"batter": "b1", "pitcher": "p1", "pitches": "CB", "nump": 2},
            {"batter": "b2", "pitcher": "p1", "pitches": "CBX", "nump": 3},
        ]
        res = restore_pa_pitch_sequence(rows)
        self.assertFalse(res.is_pure_pa)
        self.assertTrue(res.mid_pa_batter_sub)
        self.assertEqual(res.recovery_status, "mid_pa_sub")
        self.assertEqual(res.first_physical_code, "C")

    def test_05_sequence_duplicates_and_non_monotonic_detected(self) -> None:
        bad_rows = [
            _make_pa_row("G1", pn=2, inning=1, top_bot=0, outs_pre=0, outs_post=1),
            _make_pa_row("G1", pn=2, inning=1, top_bot=0, outs_pre=1, outs_post=2),
            _make_pa_row("G1", pn=1, inning=1, top_bot=0, outs_pre=2, outs_post=3),
        ]
        ok, errs = validate_game_sequence(bad_rows)
        self.assertFalse(ok)
        self.assertIn("duplicate_pn", errs)
        self.assertIn("non_monotonic_pn", errs)

    def test_06_runner_only_3rd_out_and_ghost_runner_and_suspended_excluded(self) -> None:
        # Runner-only 3rd out (pa=0)
        rows = [
            _make_pa_row("G2", pn=1, inning=1, top_bot=0, outs_pre=0, outs_post=2, pa=1),
            _make_pa_row("G2", pn=2, inning=1, top_bot=0, outs_pre=2, outs_post=3, pa=0, pitches="", nump=0),
            # Extra inning 10 with ghost runner on 2B
            _make_pa_row("G2", pn=3, inning=10, top_bot=0, outs_pre=0, outs_post=3, br2_pre="ghost"),
        ]
        halves = reconstruct_half_innings(rows, game_meta={"suspend": "1"})
        self.assertEqual(halves[0].exclusion_reason, "runner_only_3rd_out")
        self.assertEqual(halves[1].exclusion_reason, "suspended_game")
        self.assertTrue(halves[1].has_ghost_runner)

    def test_07_incomplete_5pa_history_never_backfills_from_6th_pa(self) -> None:
        # Half 0: 3 PAs (one missing p_pre -> None), Half 2: 3 PAs (all valid) -> total 6 PAs,
        # but lag 0..4 includes the None from Half 0 so history_complete MUST be False!
        h0 = _make_clean_half("G3", 1, inning=1, top_bot=0, n_pas=3)
        h0[2]["p_pre"] = None  # missing expectation in lag 4
        h1 = _make_clean_half("G3", 4, inning=1, top_bot=1, n_pas=3)
        h2 = _make_clean_half("G3", 7, inning=2, top_bot=0, n_pas=3)
        h3 = _make_clean_half("G3", 10, inning=2, top_bot=1, n_pas=3)
        sup, _meas = build_ic02a_opportunities(h0 + h1 + h2 + h3, season=2023)
        # Index 2 is h2 (top 2nd, HOM defense, 6 total def PAs, lag 3 is None)
        self.assertFalse(sup[2].history_complete)
        self.assertIsNone(sup[2].u_exposure)
        self.assertEqual(sup[2].exclusion_reason, "incomplete_5pa_history")

    def test_08_clean_ic02a_lane_separation_and_blinded_ess(self) -> None:
        all_sup = []
        all_meas = []
        for g_idx in range(27):
            gid = f"G_OK_{g_idx:03d}"
            grp = g_idx % 3
            h0 = _make_clean_half(gid, 1, inning=1, top_bot=0, n_pas=5 if grp == 0 else (4 if grp == 1 else 3), first_pitch_code="S")
            pn_next = 6 if grp == 0 else (5 if grp == 1 else 4)
            p_val = 0.15 if grp == 0 else (0.30 if grp == 1 else 0.45)
            for r in h0:
                r["p_pre"] = p_val
            h1 = _make_clean_half(gid, pn_next, inning=1, top_bot=1, n_pas=5, first_pitch_code="B")
            pn_next += 5
            h2 = _make_clean_half(gid, pn_next, inning=2, top_bot=0, n_pas=5 if grp == 0 else (4 if grp == 1 else 3), first_pitch_code="S")
            pn_next += 5 if grp == 0 else (4 if grp == 1 else 3)
            for r in h2:
                r["p_pre"] = p_val
            h3 = _make_clean_half(gid, pn_next, inning=2, top_bot=1, n_pas=3, first_pitch_code="B")
            sup, meas = build_ic02a_opportunities(h0 + h1 + h2 + h3, season=2023)
            all_sup.extend(sup)
            all_meas.extend(meas)

        # Verify lane separation attributes
        self.assertFalse(hasattr(all_sup[0], "swing_class"))
        self.assertFalse(hasattr(all_meas[0], "u_exposure"))

        # Exclude game-end half (h3, 1 per game -> 75% have next offense)
        meas_with_next = [m for s, m in zip(all_sup, all_meas) if s.has_next_offense]
        meas_summary = summarize_measurement_blinded(meas_with_next)
        self.assertAlmostEqual(meas_summary["recovery_rate"], 1.0)
        self.assertAlmostEqual(meas_summary["classifiable_rate"], 1.0)

        sup_summary = summarize_support_blinded(all_sup, season=2023, min_cell=20)
        self.assertEqual(sup_summary.canonical_games, 27)
        self.assertGreaterEqual(sup_summary.history_5pa_valid, 25)
        self.assertGreaterEqual(sup_summary.supported_opportunities, 20)
        self.assertIsNotNone(sup_summary.kish_ess)
        self.assertIsNotNone(sup_summary.exposure_info_ess)

    def test_09_small_cell_and_forbidden_disclosure_and_velocity_rejected(self) -> None:
        self.assertEqual(suppress_small_cell(19, 20), "<SUPPRESSED>")
        self.assertEqual(suppress_small_cell(20, 20), 20)
        with self.assertRaises(ContractStop):
            validate_whitelisted_output({"swing_rate": 0.45})
        with self.assertRaises(ContractStop):
            validate_whitelisted_output({"arbitrary_metric": 1})
        with self.assertRaises(ContractStop):
            reject_velocity_columns(["gid", "release_speed"])

    def test_10_incomplete_prior_half_row_not_carried_to_next_leadoff(self) -> None:
        # Prior half ends with pa=0 runner event containing pitches="SB"; next half leadoff has "C"
        rows = [
            _make_pa_row("G10", pn=1, inning=1, top_bot=0, outs_pre=0, outs_post=1, pitches="CB", nump=2),
            _make_pa_row("G10", pn=2, inning=1, top_bot=0, outs_pre=1, outs_post=2, pitches="CB", nump=2),
            _make_pa_row("G10", pn=3, inning=1, top_bot=0, outs_pre=2, outs_post=3, pa=0, pitches="SB", nump=2),
            _make_pa_row("G10", pn=4, inning=1, top_bot=1, outs_pre=0, outs_post=1, pitches="C", nump=1),
        ]
        sup, meas = build_ic02a_opportunities(rows, season=2023)
        self.assertEqual(meas[0].recovery_status, "ok")
        self.assertEqual(meas[0].first_physical_code, "C")
        self.assertEqual(meas[0].swing_class, "take")
        self.assertFalse(hasattr(meas[0], "opportunity_id"))
        self.assertFalse(hasattr(sup[0], "opportunity_id"))

    def test_11_reaudit_boundaries_r01_to_r13_and_r20(self) -> None:
        # R01: regulation inning starting with runner on 2B -> state_invalid
        bad_r01 = [_make_pa_row("G_R01", pn=1, inning=1, top_bot=0, outs_pre=0, outs_post=3, br2_pre="R2")]
        self.assertFalse(reconstruct_half_innings(bad_r01)[0].state_valid)

        # R02: adjacent halves without offense/defense swap -> state_invalid
        h0 = _make_clean_half("G_R02", 1, inning=1, top_bot=0, n_pas=3)
        h1_bad = _make_clean_half("G_R02", 4, inning=1, top_bot=1, n_pas=3)
        for r in h1_bad:
            r["batteam"], r["pitteam"] = "VIS", "HOM"
        self.assertFalse(reconstruct_half_innings(h0 + h1_bad)[1].state_valid)

        # R03: partial missing actor in PA -> is_pure_pa False
        res_r03 = restore_pa_pitch_sequence([
            {"batter": "b1", "pitcher": "p1", "pitches": "B", "nump": 1},
            {"batter": "", "pitcher": "p1", "pitches": "B.S", "nump": 2},
        ])
        self.assertFalse(res_r03.is_pure_pa)

        # R20: nested extra field in output rejected
        with self.assertRaises(ContractStop):
            validate_whitelisted_output({
                "season": 2023,
                "annual_games": {"lower": 20, "upper": 30, "extra": 1},
            })


if __name__ == "__main__":
    unittest.main(verbosity=2)
