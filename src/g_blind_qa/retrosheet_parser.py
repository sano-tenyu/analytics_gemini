"""Setup-Production-1: Retrosheet first physical pitch restoration & Swing classification."""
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
    recovery_status: str  # "ok", "no_pitch", "count_mismatch", "unknown_char", "mid_pa_sub"


def reject_velocity_columns(columns: Iterable[str]) -> None:
    """Fail-closed guard against any velocity-derived column."""
    lowered = {str(c).strip().lower() for c in columns}
    if lowered & FORBIDDEN_VELOCITY_COLS or any("speed" in c or "velo" in c for c in lowered):
        raise ContractStop("FORBIDDEN_COLUMN")


def restore_pa_pitch_sequence(
    play_rows: list[dict],
) -> FirstPitchResult:
    """Restore the true physical pitch sequence across one PA's play rows.

    Retrosheet cumulative pitch strings may span multiple play rows (e.g., runner
    events or substitutions mid-PA). We take the non-empty pitch segments in
    chronological `pn` order, deduplicate cumulative prefixes when a later row
    repeats the earlier prefix, strip non-pitch markers (`A`, `V`, `N`, `123+*>`)
    without advancing physical pitch count, and verify against `nump`.
    Never skips an unknown code (`K`, `U`) to treat a later pitch as first pitch.
    """
    if not play_rows:
        return FirstPitchResult(None, "unknown", 0, False, False, False, False, "no_pitch")

    batters = {str(r.get("batter", "")).strip() for r in play_rows if str(r.get("batter", "")).strip()}
    pitchers = {str(r.get("pitcher", "")).strip() for r in play_rows if str(r.get("pitcher", "")).strip()}
    mid_batter_sub = len(batters) > 1
    mid_pitcher_sub = len(pitchers) > 1
    is_pure = not (mid_batter_sub or mid_pitcher_sub)

    # Extract cumulative or incremental pitch string from the terminal/non-empty rows
    raw_segments: list[str] = []
    for r in play_rows:
        pstr = str(r.get("pitches", "") or "").strip()
        if pstr:
            # Retrosheet '.' separates prior-segment pitches from current segment if present
            raw_segments.append(pstr.replace(".", ""))

    if not raw_segments:
        return FirstPitchResult(
            None, "unknown", 0, False, is_pure, mid_batter_sub, mid_pitcher_sub, "no_pitch"
        )

    # Reconstruct full PA pitch string: if each subsequent segment starts with the previous,
    # it is cumulative; otherwise concatenate incremental segments.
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

    # Verify against reported nump on the terminal PA row if provided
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
        # K (unknown strike) or U (unknown/missing pitch) -> Swing is unknown
        swing_class = "unknown"

    status = "ok" if is_pure else "mid_pa_sub"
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
