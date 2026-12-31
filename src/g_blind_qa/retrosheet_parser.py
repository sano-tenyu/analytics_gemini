"""Setup-Production-1 (Remediation-II): Retrosheet first physical pitch restoration & Swing classification."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from src.g_blind_qa.fixture_session import ContractStop

SWING_CODES: frozenset[str] = frozenset("SFTLMOXYQR")
TAKE_CODES: frozenset[str] = frozenset("BCHIP")
UNKNOWN_PHYSICAL_CODES: frozenset[str] = frozenset("KU")
NON_PITCH_CODES: frozenset[str] = frozenset("AVN")
PICKOFF_RUNNER_MARKERS: frozenset[str] = frozenset("123+*>.")
PHYSICAL_PITCH_CODES: frozenset[str] = SWING_CODES | TAKE_CODES | UNKNOWN_PHYSICAL_CODES

FORBIDDEN_VELOCITY_COLS: frozenset[str] = frozenset({
    "release_speed", "effective_speed", "start_speed", "end_speed",
    "pitch_speed", "velo", "velocity", "mph",
})


@dataclass(frozen=True)
class FirstPitchResult:
    """Result of restoring the first physical pitch of a plate appearance."""
    first_physical_code: str | None
    swing_class: str  # "swing", "take", "unknown"
    physical_pitch_count: int
    has_non_pitch_before_first: bool
    is_pure_pa: bool
    mid_pa_batter_sub: bool
    mid_pa_pitcher_sub: bool
    recovery_status: str  # "ok", "no_pitch", "count_mismatch", "unknown_char", "mid_pa_sub", "missing_actor"


def reject_velocity_columns(columns: Iterable[str]) -> None:
    """Fail-closed guard against any velocity-derived column."""
    lowered = {str(c).strip().lower() for c in columns}
    if lowered & FORBIDDEN_VELOCITY_COLS or any("speed" in c or "velo" in c for c in lowered):
        raise ContractStop("FORBIDDEN_COLUMN")


def restore_pa_pitch_sequence(
    play_rows: list[dict],
) -> FirstPitchResult:
    """Restore the true physical pitch sequence across one PA's play rows.

    R03: Any row within the PA with missing/empty batter or pitcher invalidates `is_pure_pa`.
    Never skips an unknown code (`K`, `U`) to treat a later pitch as first pitch.
    """
    if not play_rows:
        return FirstPitchResult(None, "unknown", 0, False, False, False, False, "no_pitch")

    any_missing_actor = any(
        not str(r.get("batter", "") or "").strip() or not str(r.get("pitcher", "") or "").strip()
        for r in play_rows
    )
    batters = {str(r.get("batter", "") or "").strip() for r in play_rows if str(r.get("batter", "") or "").strip()}
    pitchers = {str(r.get("pitcher", "") or "").strip() for r in play_rows if str(r.get("pitcher", "") or "").strip()}
    mid_batter_sub = len(batters) > 1
    mid_pitcher_sub = len(pitchers) > 1
    is_pure = (not any_missing_actor) and (len(batters) == 1) and (len(pitchers) == 1)

    raw_segments: list[str] = []
    for r in play_rows:
        pstr = str(r.get("pitches", "") or "").strip()
        if pstr:
            raw_segments.append(pstr.replace(".", ""))

    if not raw_segments:
        return FirstPitchResult(
            None, "unknown", 0, False, is_pure, mid_batter_sub, mid_pitcher_sub, "no_pitch"
        )

    combined = raw_segments[0]
    for seg in raw_segments[1:]:
        if seg.startswith(combined):
            combined = seg
        else:
            combined += seg

    allowed = PHYSICAL_PITCH_CODES | NON_PITCH_CODES | PICKOFF_RUNNER_MARKERS
    if not set(combined) <= allowed:
        return FirstPitchResult(
            None, "unknown", 0, False, is_pure, mid_batter_sub, mid_pitcher_sub, "unknown_char"
        )

    physical_codes: list[str] = []
    has_non_pitch_before_first = False
    for ch in combined:
        if ch in PHYSICAL_PITCH_CODES:
            physical_codes.append(ch)
        elif ch in NON_PITCH_CODES and not physical_codes:
            has_non_pitch_before_first = True

    last_nump = play_rows[-1].get("nump")
    if last_nump is not None and str(last_nump).strip() != "":
        try:
            expected_nump = int(float(last_nump))
        except ValueError:
            expected_nump = -1
        if expected_nump != len(physical_codes):
            return FirstPitchResult(
                None, "unknown", len(physical_codes), has_non_pitch_before_first,
                is_pure, mid_batter_sub, mid_pitcher_sub, "count_mismatch"
            )

    if not physical_codes:
        return FirstPitchResult(
            None, "unknown", 0, has_non_pitch_before_first,
            is_pure, mid_batter_sub, mid_pitcher_sub, "no_pitch"
        )

    first = physical_codes[0]
    if first in SWING_CODES:
        swing_class = "swing"
    elif first in TAKE_CODES:
        swing_class = "take"
    else:
        swing_class = "unknown"

    if mid_batter_sub or mid_pitcher_sub:
        status = "mid_pa_sub"
    elif any_missing_actor:
        status = "missing_actor"
    else:
        status = "ok"

    return FirstPitchResult(
        first_physical_code=first,
        swing_class=swing_class,
        physical_pitch_count=len(physical_codes),
        has_non_pitch_before_first=has_non_pitch_before_first,
        is_pure_pa=is_pure,
        mid_pa_batter_sub=mid_batter_sub,
        mid_pa_pitcher_sub=mid_pitcher_sub,
        recovery_status=status,
    )
