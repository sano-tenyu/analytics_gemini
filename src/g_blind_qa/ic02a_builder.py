"""Setup-Production-3: IC02a opportunity builder with strict lane separation."""
from __future__ import annotations

from dataclasses import dataclass

from src.g_blind_qa.retrosheet_parser import reject_velocity_columns, restore_pa_pitch_sequence
from src.g_blind_qa.state_sequence import HalfInningSummary, reconstruct_half_innings


@dataclass(frozen=True)
class SupportLaneRecord:
    """Exposure & support record (NO future Y_swing outcome)."""
    opportunity_id: str
    gid: str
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
    """Pitch measurement record (NO exposure U or arm)."""
    opportunity_id: str
    gid: str
    season: int
    swing_class: str  # "swing", "take", "unknown"
    first_physical_code: str | None
    recovery_status: str
    official_verified: bool | None


def compute_pa_on_base_z(pa_row: dict) -> float | None:
    """Compute Z=1 for hit / unintentional walk / HBP, 0 for known non-on-base out/other."""
    is_hit = any(int(pa_row.get(k, 0) or 0) == 1 for k in ("single", "double", "triple", "hr"))
    is_unintentional_bb = int(pa_row.get("walk", 0) or 0) == 1 and int(pa_row.get("iw", 0) or 0) == 0
    is_hbp = int(pa_row.get("hbp", 0) or 0) == 1
    if is_hit or is_unintentional_bb or is_hbp:
        return 1.0
    if int(pa_row.get("pa", 0) or 0) == 1:
        return 0.0
    return None


def build_ic02a_opportunities(
    game_rows: list[dict],
    season: int,
    game_meta: dict | None = None,
) -> tuple[list[SupportLaneRecord], list[MeasurementLaneRecord]]:
    """Build IC02a opportunities (T04 last-5 defense PA U -> T08 h+1 leadoff first pitch).

    Returns two strictly separated lists:
      - support_lane: contains U and `is_classifiable`, NEVER Y_swing.
      - measurement_lane: contains Y_swing and first pitch recovery, NEVER U.
    """
    if not game_rows:
        return [], []
    reject_velocity_columns(game_rows[0].keys())

    half_summaries = reconstruct_half_innings(game_rows, game_meta=game_meta)
    summary_by_h: dict[int, HalfInningSummary] = {h.half_index: h for h in half_summaries}

    # Group rows into PAs ordered chronologically
    pa_groups: list[tuple[int, int, list[dict]]] = []
    cur_key: tuple[int, int] | None = None
    cur_rows: list[dict] = []
    pa_counter = 0

    for r in game_rows:
        h_idx = (int(r["inning"]) - 1) * 2 + int(r["top_bot"])
        key = (h_idx, int(r.get("pa", 0) or 0))
        cur_rows.append(r)
        if int(r.get("pa", 0) or 0) == 1:
            pa_counter += 1
            pa_groups.append((h_idx, pa_counter, cur_rows))
            cur_rows = []
        elif cur_key is not None and cur_key[0] != h_idx:
            cur_rows = [r]
        cur_key = key

    # Track completed defense PAs per (gid, defense_team)
    def_history: dict[str, list[float | None]] = {}
    pas_by_h: dict[int, list[list[dict]]] = {}
    for h_idx, _pid, rows in pa_groups:
        pas_by_h.setdefault(h_idx, []).append(rows)

    support_records: list[SupportLaneRecord] = []
    measurement_records: list[MeasurementLaneRecord] = []

    ordered_h = sorted(summary_by_h.keys())
    for h_idx in ordered_h:
        h_sum = summary_by_h[h_idx]
        # Append terminal completed defense PAs from this half-inning
        for pa_rows in pas_by_h.get(h_idx, []):
            term = pa_rows[-1]
            p_exp = term.get("p_pre")
            z_val = compute_pa_on_base_z(term)
            if p_exp is not None and z_val is not None and h_sum.state_valid:
                u_val: float | None = float(p_exp) - z_val
            else:
                u_val = None
            def_history.setdefault(h_sum.defense_team, []).append(u_val)

        # Evaluate T04 -> T08 origin at the end of this defensive half-inning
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
        )
        next_pas = pas_by_h.get(h_idx + 1, []) if has_next_offense else []
        has_leadoff = len(next_pas) > 0

        if has_leadoff:
            fp = restore_pa_pitch_sequence(next_pas[0])
            swing_class = fp.swing_class
            fp_code = fp.first_physical_code
            rec_status = fp.recovery_status
            is_classifiable = fp.is_pure_pa and swing_class in {"swing", "take"}
        else:
            swing_class = "unknown"
            fp_code = None
            rec_status = "no_leadoff"
            is_classifiable = False

        opp_id = f"{h_sum.gid}:h{h_idx}:{h_sum.defense_team}"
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
            opportunity_id=opp_id,
            gid=h_sum.gid,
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
            opportunity_id=opp_id,
            gid=h_sum.gid,
            season=season,
            swing_class=swing_class,
            first_physical_code=fp_code,
            recovery_status=rec_status,
            official_verified=None,
        ))

    return support_records, measurement_records
