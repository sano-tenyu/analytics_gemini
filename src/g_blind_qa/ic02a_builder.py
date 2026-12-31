"""Setup-Production-3 (Remediation-II): Separated QA-1 structure/measurement & QA-2 IC02a builders."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import hashlib
import math

from src.g_blind_qa.retrosheet_parser import reject_velocity_columns, restore_pa_pitch_sequence
from src.g_blind_qa.state_sequence import HalfInningSummary, reconstruct_half_innings


@dataclass(frozen=True)
class SupportLaneRecord:
    """Exposure & support record (NO Y_swing and NO shared measurement join key)."""
    support_token: str
    support_game_token: str
    season: int
    half_index: int
    team: str
    u_exposure: float | None
    history_complete: bool
    has_next_offense: bool
    has_leadoff_pa: bool
    is_classifiable: bool
    in_state_valid_half: bool
    exclusion_reason: str | None
    inning: int
    top_bot: int
    score_diff_def: int
    outs_origin: int
    base_state: int


@dataclass(frozen=True)
class MeasurementLaneRecord:
    """Pitch measurement record (NO exposure U and NO shared support join key)."""
    measurement_token: str
    measurement_game_token: str
    season: int
    swing_class: str  # "swing", "take", "unknown"
    first_physical_code: str | None
    recovery_status: str
    official_verified: bool | None


@dataclass(frozen=True)
class QA1StructureSummary:
    """p_pre-independent structural summary for Blind-QA-1."""
    canonical_games: int
    origin_halves: int
    state_valid_halves: int


def _opaque_token(prefix: str, raw: str) -> str:
    return f"{prefix}_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"


def compute_pa_on_base_z(pa_row: dict) -> float | None:
    """Compute Z=1 for hit / unintentional walk / HBP, 0 for explicit known non-on-base outcome.

    R04: Never infer Z=0 solely from `outs_post > outs_pre` without an explicit event flag.
    R06: Contradictory on-base and out flags within the same PA return None.
    """
    is_hit = any(int(pa_row.get(k, 0) or 0) == 1 for k in ("single", "double", "triple", "hr"))
    is_unintentional_bb = int(pa_row.get("walk", 0) or 0) == 1 and int(pa_row.get("iw", 0) or 0) == 0
    is_hbp = int(pa_row.get("hbp", 0) or 0) == 1
    on_base = is_hit or is_unintentional_bb or is_hbp

    known_non_ob_flags = ("k", "sh", "sf", "fc", "roe", "xi", "othout", "noout", "gdp", "othdp", "tp", "iw")
    has_explicit_out_flag = any(int(pa_row.get(k, 0) or 0) == 1 for k in known_non_ob_flags)

    # R06: contradictory flags (e.g. single=1 and k=1) must be withheld
    if on_base and has_explicit_out_flag:
        return None
    if on_base:
        return 1.0
    if int(pa_row.get("pa", 0) or 0) != 1:
        return None
    if has_explicit_out_flag:
        return 0.0
    return None


def _validate_p_pre(term: dict) -> float | None:
    """Validate finite 0<=p<=1 AND mandatory presence of both dates (`p_available_date < pa_start_date`)."""
    raw_p = term.get("p_pre")
    if raw_p is None:
        return None
    try:
        p_val = float(raw_p)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(p_val) or not (0.0 <= p_val <= 1.0):
        return None

    # R07/R08: Both pa_start_date and p_available_date are mandatory
    pa_date_s = str(term.get("pa_start_date") or "").strip()
    p_avail_s = str(term.get("p_available_date") or "").strip()
    if not pa_date_s or not p_avail_s:
        return None
    try:
        if date.fromisoformat(p_avail_s) >= date.fromisoformat(pa_date_s):
            return None
    except ValueError:
        return None
    return p_val


def _group_pas_by_half(game_rows: list[dict]) -> dict[int, list[list[dict]]]:
    pas_by_h: dict[int, list[list[dict]]] = {}
    cur_h: int | None = None
    cur_rows: list[dict] = []
    for r in game_rows:
        h_idx = (int(r["inning"]) - 1) * 2 + int(r["top_bot"])
        if cur_h is not None and h_idx != cur_h:
            cur_rows = []
        cur_h = h_idx
        cur_rows.append(r)
        if int(r.get("pa", 0) or 0) == 1:
            pas_by_h.setdefault(h_idx, []).append(cur_rows)
            cur_rows = []
    return pas_by_h


def build_qa1_structure_and_measurement(
    game_rows: list[dict],
    season: int,
    game_meta: dict | None = None,
) -> tuple[QA1StructureSummary, list[MeasurementLaneRecord]]:
    """R13: Strictly p_pre-independent QA-1 builder (NEVER reads p_pre, NEVER computes U or support)."""
    if not game_rows:
        return QA1StructureSummary(0, 0, 0), []
    reject_velocity_columns(game_rows[0].keys())

    half_summaries = reconstruct_half_innings(game_rows, game_meta=game_meta)
    summary_by_h = {h.half_index: h for h in half_summaries}
    pas_by_h = _group_pas_by_half(game_rows)

    measurement_records: list[MeasurementLaneRecord] = []
    state_valid_count = 0
    ordered_h = sorted(summary_by_h.keys())

    for h_idx in ordered_h:
        h_sum = summary_by_h[h_idx]
        if h_sum.state_valid and h_sum.exclusion_reason is None:
            state_valid_count += 1
        next_h = summary_by_h.get(h_idx + 1)
        has_next_offense = (
            next_h is not None
            and next_h.offense_team == h_sum.defense_team
            and next_h.state_valid
            and not next_h.has_ghost_runner
        )
        next_pas = pas_by_h.get(h_idx + 1, []) if has_next_offense else []
        if next_pas:
            fp = restore_pa_pitch_sequence(next_pas[0])
            swing_class = fp.swing_class
            fp_code = fp.first_physical_code
            rec_status = fp.recovery_status
        else:
            swing_class = "unknown"
            fp_code = None
            rec_status = "no_leadoff"

        raw_opp_id = f"{h_sum.gid}:h{h_idx}:{h_sum.defense_team}"
        measurement_records.append(MeasurementLaneRecord(
            measurement_token=_opaque_token("MEAS", raw_opp_id),
            measurement_game_token=_opaque_token("MG", h_sum.gid),
            season=season,
            swing_class=swing_class,
            first_physical_code=fp_code,
            recovery_status=rec_status,
            official_verified=None,
        ))

    return QA1StructureSummary(
        canonical_games=1 if half_summaries else 0,
        origin_halves=len(half_summaries),
        state_valid_halves=state_valid_count,
    ), measurement_records


def build_ic02a_opportunities(
    game_rows: list[dict],
    season: int,
    game_meta: dict | None = None,
) -> tuple[list[SupportLaneRecord], list[MeasurementLaneRecord]]:
    """Build IC02a opportunities for QA-2 (requires validated p_pre and dates)."""
    if not game_rows:
        return [], []
    reject_velocity_columns(game_rows[0].keys())

    half_summaries = reconstruct_half_innings(game_rows, game_meta=game_meta)
    summary_by_h: dict[int, HalfInningSummary] = {h.half_index: h for h in half_summaries}
    pas_by_h = _group_pas_by_half(game_rows)

    def_history: dict[str, list[float | None]] = {}
    support_records: list[SupportLaneRecord] = []
    measurement_records: list[MeasurementLaneRecord] = []

    ordered_h = sorted(summary_by_h.keys())
    for h_idx in ordered_h:
        h_sum = summary_by_h[h_idx]
        for pa_rows in pas_by_h.get(h_idx, []):
            term = pa_rows[-1]
            p_exp = _validate_p_pre(term)
            z_val = compute_pa_on_base_z(term)
            if p_exp is not None and z_val is not None and h_sum.state_valid:
                u_val: float | None = p_exp - z_val
            else:
                u_val = None
            def_history.setdefault(h_sum.defense_team, []).append(u_val)

        team_hist = def_history.get(h_sum.defense_team, [])
        has_5 = len(team_hist) >= 5
        last_5 = team_hist[-5:] if has_5 else []
        history_complete = has_5 and all(v is not None for v in last_5)
        u_exposure = (sum(v for v in last_5 if v is not None) / 5.0) if history_complete else None

        next_h = summary_by_h.get(h_idx + 1)
        has_next_offense = (
            next_h is not None
            and next_h.offense_team == h_sum.defense_team
            and next_h.state_valid
            and not next_h.has_ghost_runner
        )
        next_pas = pas_by_h.get(h_idx + 1, []) if has_next_offense else []
        has_leadoff = len(next_pas) > 0

        if has_leadoff:
            fp = restore_pa_pitch_sequence(next_pas[0])
            swing_class = fp.swing_class
            fp_code = fp.first_physical_code
            rec_status = fp.recovery_status
            is_classifiable = fp.is_pure_pa and (fp.recovery_status == "ok") and (swing_class in {"swing", "take"})
        else:
            swing_class = "unknown"
            fp_code = None
            rec_status = "no_leadoff"
            is_classifiable = False

        raw_opp_id = f"{h_sum.gid}:h{h_idx}:{h_sum.defense_team}"
        last_row = game_rows[-1]
        for r in reversed(game_rows):
            if ((int(r["inning"]) - 1) * 2 + int(r["top_bot"])) == h_idx:
                last_row = r
                break

        sv_end = int(last_row["score_v"]) + (int(last_row.get("runs", 0) or 0) if int(last_row.get("vis_home", h_sum.top_bot)) == 0 else 0)
        sh_end = int(last_row["score_h"]) + (int(last_row.get("runs", 0) or 0) if int(last_row.get("vis_home", h_sum.top_bot)) == 1 else 0)
        score_diff_def = (sh_end - sv_end) if h_sum.top_bot == 0 else (sv_end - sh_end)

        excl = h_sum.exclusion_reason
        if excl is None and not has_5:
            excl = "fewer_than_5_def_pas"
        elif excl is None and not history_complete:
            excl = "incomplete_5pa_history"
        elif excl is None and not has_next_offense:
            excl = "no_next_offense"
        elif excl is None and not has_leadoff:
            excl = "no_leadoff_pa"
        elif excl is None and not is_classifiable:
            excl = f"unclassifiable_{rec_status}"

        support_records.append(SupportLaneRecord(
            support_token=_opaque_token("SUP", raw_opp_id),
            support_game_token=_opaque_token("SG", h_sum.gid),
            season=season,
            half_index=h_idx,
            team=h_sum.defense_team,
            u_exposure=u_exposure,
            history_complete=history_complete,
            has_next_offense=has_next_offense,
            has_leadoff_pa=has_leadoff,
            is_classifiable=is_classifiable,
            in_state_valid_half=h_sum.state_valid and (h_sum.exclusion_reason is None),
            exclusion_reason=excl,
            inning=h_sum.inning,
            top_bot=h_sum.top_bot,
            score_diff_def=score_diff_def,
            outs_origin=3 if h_sum.ended_by_three_outs else 0,
            base_state=0,
        ))
        measurement_records.append(MeasurementLaneRecord(
            measurement_token=_opaque_token("MEAS", raw_opp_id),
            measurement_game_token=_opaque_token("MG", h_sum.gid),
            season=season,
            swing_class=swing_class,
            first_physical_code=fp_code,
            recovery_status=rec_status,
            official_verified=None,
        ))

    return support_records, measurement_records
