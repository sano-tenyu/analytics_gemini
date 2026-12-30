"""Data contract, velocity exclusion, event ordering, and leak prevention checks."""
from __future__ import annotations

import re
from typing import Iterable, Sequence

import numpy as np
import pandas as pd

# Forbidden pitch-speed patterns (must never appear in features, targets, lags, or weights)
FORBIDDEN_VELOCITY_PATTERNS = (
    re.compile(r"release_speed", re.IGNORECASE),
    re.compile(r"effective_speed", re.IGNORECASE),
    re.compile(r"(^|_)velo(city)?($|_)", re.IGNORECASE),
    re.compile(r"(^|_)mph($|_)", re.IGNORECASE),
    re.compile(r"pitch_speed", re.IGNORECASE),
)

REQUIRED_CORE_COLUMNS = (
    "game_pk",
    "event_order",
    "inning",
    "inning_topbot",
    "half_inning_id",
    "pitcher_id",
    "batter_id",
    "outs_pre",
    "runner_bitmask_pre",
    "score_diff_pre",
    "li_pre",
    "prior_batter_skill",
    "prior_pitcher_skill",
    "pitch_count_in_app",
    "tto",
    "censoring_reason",
    "is_pitcher_change",
    "is_inning_end",
    "y_outcome",
    "y_re24_resid",
    "a_first_pitch_swing",
)

VALID_CENSORING_REASONS = frozenset(
    {"none", "inning_end", "pitcher_change", "game_end", "non_pitch_event"}
)


class ContractViolationError(ValueError):
    """Raised when a dataset or feature list violates Gemini research constraints."""


def assert_no_velocity_columns(columns: Iterable[str]) -> None:
    """Reject any column matching forbidden pitch-speed patterns."""
    bad = []
    for col in columns:
        if any(pat.search(col) for pat in FORBIDDEN_VELOCITY_PATTERNS):
            bad.append(col)
    if bad:
        raise ContractViolationError(f"Forbidden pitch-speed columns detected: {bad}")


def assert_valid_event_ordering(df: pd.DataFrame) -> None:
    """Ensure event_order is strictly increasing within each game_pk."""
    if df.empty:
        return
    diffs = df.groupby("game_pk", sort=False)["event_order"].diff().dropna()
    if (diffs <= 0).any():
        raise ContractViolationError("event_order is not strictly increasing within game_pk")


def assert_no_zero_imputed_censoring(df: pd.DataFrame) -> None:
    """Ensure censoring_reason is explicit and censored rows do not use 0 as observed outcome."""
    invalid = set(df["censoring_reason"].unique()) - VALID_CENSORING_REASONS
    if invalid:
        raise ContractViolationError(f"Invalid censoring_reason values: {invalid}")
    # Non-pitch events must have NaN for pitch-level action and PA outcome
    non_pitch = df["censoring_reason"] == "non_pitch_event"
    if non_pitch.any() and df.loc[non_pitch, "y_outcome"].notna().any():
        raise ContractViolationError("non_pitch_event must have NaN y_outcome, not 0-imputed")


def assert_state_boundary_no_leak(df: pd.DataFrame) -> None:
    """Verify S_pre does not leak current event outcome (e.g. outs_pre in {0,1,2})."""
    if not df["outs_pre"].isin([0, 1, 2]).all():
        raise ContractViolationError("outs_pre must be in {0, 1, 2} (post-event 3-out leaked)")
    if (df["pitch_count_in_app"] < 0).any():
        raise ContractViolationError("pitch_count_in_app must be non-negative")


def validate_dataframe_contract(df: pd.DataFrame, feature_cols: Sequence[str] = ()) -> None:
    """Run all contract checks on a synthetic or audited dataframe."""
    assert_no_velocity_columns(df.columns)
    assert_no_velocity_columns(feature_cols)
    missing = [c for c in REQUIRED_CORE_COLUMNS if c not in df.columns]
    if missing:
        raise ContractViolationError(f"Missing required columns: {missing}")
    assert_valid_event_ordering(df)
    assert_no_zero_imputed_censoring(df)
    assert_state_boundary_no_leak(df)
