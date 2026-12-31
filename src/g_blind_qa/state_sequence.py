"""Setup-Production-2: Game state & event sequence reconstruction."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HalfInningSummary:
    """Validated state summary for a single half-inning."""
    gid: str
    half_index: int
    inning: int
    top_bot: int
    offense_team: str
    defense_team: str
    state_valid: bool
    ended_by_three_outs: bool
    runner_only_third_out: bool
    has_ghost_runner: bool
    is_game_end: bool
    is_suspended: bool
    exclusion_reason: str | None


def validate_game_sequence(rows: list[dict]) -> tuple[bool, list[str]]:
    """Verify strictly monotonic `pn` (official_event_order) without duplicates or rewinds."""
    errors: list[str] = []
    seen_pn: set[int] = set()
    prev_pn: int | None = None
    for row in rows:
        try:
            pn = int(row["pn"])
        except (KeyError, TypeError, ValueError):
            errors.append("invalid_pn")
            continue
        if pn in seen_pn:
            errors.append("duplicate_pn")
        if prev_pn is not None and pn <= prev_pn:
            errors.append("non_monotonic_pn")
        seen_pn.add(pn)
        prev_pn = pn
    return (len(errors) == 0), errors


def reconstruct_half_innings(game_rows: list[dict], game_meta: dict | None = None) -> list[HalfInningSummary]:
    """Reconstruct and validate half-inning state chains for one game.

    Checks outs (0-2 pre, 0-3 post, monotonic), score chaining, runner slot
    chaining, extra-inning ghost runners, runner-only 3rd-out endings, and
    suspended/game-end boundaries.
    """
    seq_ok, _ = validate_game_sequence(game_rows)
    if not game_rows:
        return []

    gid = str(game_rows[0]["gid"])
    is_suspended_game = bool(game_meta and str(game_meta.get("suspend", "")).strip().lower() in {"1", "true", "y", "yes"})

    # Group rows by half_index = (inning - 1) * 2 + top_bot
    halves: dict[int, list[dict]] = {}
    for r in game_rows:
        inning = int(r["inning"])
        top_bot = int(r["top_bot"])
        h_idx = (inning - 1) * 2 + top_bot
        halves.setdefault(h_idx, []).append(r)

    ordered_h = sorted(halves.keys())
    summaries: list[HalfInningSummary] = []

    prev_score_v: int | None = None
    prev_score_h: int | None = None

    for idx_pos, h_idx in enumerate(ordered_h):
        rows = halves[h_idx]
        first = rows[0]
        last = rows[-1]
        inning = int(first["inning"])
        top_bot = int(first["top_bot"])
        offense = str(first.get("batteam", ""))
        defense = str(first.get("pitteam", ""))

        state_valid = seq_ok
        has_ghost = False
        prev_outs_post: int | None = None
        prev_runners: tuple[str, str, str] | None = None

        for r_i, r in enumerate(rows):
            outs_pre = int(r["outs_pre"])
            outs_post = int(r["outs_post"])
            sv = int(r["score_v"])
            sh = int(r["score_h"])
            runs = int(r.get("runs", 0) or 0)
            vis_home = int(r.get("vis_home", top_bot))

            if not (0 <= outs_pre <= 2 and 0 <= outs_post <= 3 and outs_post >= outs_pre):
                state_valid = False
            if r_i == 0 and outs_pre != 0:
                state_valid = False
            if prev_outs_post is not None and outs_pre != prev_outs_post:
                state_valid = False

            if prev_score_v is not None and (sv != prev_score_v or sh != prev_score_h):
                state_valid = False

            runners_pre = (str(r.get("br1_pre") or ""), str(r.get("br2_pre") or ""), str(r.get("br3_pre") or ""))
            runners_post = (str(r.get("br1_post") or ""), str(r.get("br2_post") or ""), str(r.get("br3_post") or ""))
            if r_i == 0 and inning >= 10 and any(runners_pre):
                has_ghost = True
            elif prev_runners is not None and runners_pre != prev_runners:
                state_valid = False

            if str(r.get("pbp", "full")) != "full":
                state_valid = False

            prev_outs_post = outs_post
            prev_runners = runners_post
            prev_score_v = sv + (runs if vis_home == 0 else 0)
            prev_score_h = sh + (runs if vis_home == 1 else 0)

        ended_three_outs = int(last["outs_post"]) == 3
        runner_only_3rd = ended_three_outs and int(last.get("pa", 0) or 0) == 0
        is_last_half = idx_pos == len(ordered_h) - 1

        excl: str | None = None
        if not state_valid:
            excl = "state_invalid"
        elif is_last_half and is_suspended_game:
            excl = "suspended_game"
        elif is_last_half:
            excl = "game_end"
        elif runner_only_3rd:
            excl = "runner_only_3rd_out"
        elif has_ghost:
            excl = "ghost_runner"

        summaries.append(HalfInningSummary(
            gid=gid,
            half_index=h_idx,
            inning=inning,
            top_bot=top_bot,
            offense_team=offense,
            defense_team=defense,
            state_valid=state_valid,
            ended_by_three_outs=ended_three_outs,
            runner_only_third_out=runner_only_3rd,
            has_ghost_runner=has_ghost,
            is_game_end=is_last_half,
            is_suspended=is_last_half and is_suspended_game,
            exclusion_reason=excl,
        ))

    return summaries
