"""Setup-Production-4: Blinded QA funnel, common support, Kish ESS, and exposure ESS."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable

from src.g_blind_qa.fixture_session import ContractStop
from src.g_blind_qa.ic02a_builder import MeasurementLaneRecord, SupportLaneRecord

ALLOWED_WHITELIST_METRICS: frozenset[str] = frozenset({
    "annual_games",
    "completed_pa",
    "first_pitch_recovery",
    "swing_measurement_agreement",
    "missingness",
    "state_match",
    "half_endpoint",
    "history_five",
    "observed_opportunities",
    "exposure_distribution",
    "support_yield",
    "effective_n",
    "time_opportunity",
    "cluster_information",
    "sample_feasibility",
})

FORBIDDEN_REPORT_KEYS: frozenset[str] = frozenset({
    "swing_rate", "y_rate", "effect_size", "beta", "coef", "p_value", "q_value",
    "t_stat", "z_stat", "auc", "logloss", "rows",
})


@dataclass(frozen=True)
class BlindQASummary:
    """Whitelisted blinded QA diagnostics for one season (no Y outcomes)."""
    season: int
    canonical_games: int
    origin_halves: int
    state_valid_halves: int
    history_5pa_valid: int
    next_offense_present: int
    first_pitch_classifiable: int
    supported_opportunities: int
    supported_cells: int
    kish_ess: float | None
    exposure_info_ess: float | None
    u_iqr_10_90: float | None
    exclusion_counts: dict[str, int]


def suppress_small_cell(count: int, minimum_cell: int = 20) -> int | str:
    """Suppress counts below minimum_cell to prevent disclosure."""
    return count if count >= minimum_cell else "<SUPPRESSED>"


def validate_whitelisted_output(payload: dict) -> None:
    """Fail-closed check that output keys belong strictly to allowed metrics."""
    for key in payload:
        low = str(key).lower()
        if low in FORBIDDEN_REPORT_KEYS or "swing_rate" in low or "p_val" in low or "q_val" in low:
            raise ContractStop("FORBIDDEN_DISCLOSURE")
        if key not in ALLOWED_WHITELIST_METRICS and key not in {"season", "exclusion_counts"}:
            raise ContractStop("OUTPUT_NOT_WHITELISTED")


def compute_kish_ess(weights: Iterable[float]) -> float | None:
    w = [float(x) for x in weights if x > 0]
    if not w:
        return None
    s1 = sum(w)
    s2 = sum(x * x for x in w)
    return (s1 * s1) / s2 if s2 > 0 else None


def compute_exposure_info_ess(
    u_values: list[float],
    strata_keys: list[tuple],
    weights: list[float] | None = None,
) -> float | None:
    """Compute exposure-information equivalent sample size 1 / sum(a_i^2) without Y.

    Residualizes U within pre-origin strata (without touching Y).
    """
    n = len(u_values)
    if n == 0 or len(strata_keys) != n:
        return None
    w = weights if weights is not None else [1.0] * n

    # Stratum mean residualization of U (no Y used)
    sums: dict[tuple, float] = {}
    cnts: dict[tuple, int] = {}
    for u, k in zip(u_values, strata_keys):
        sums[k] = sums.get(k, 0.0) + u
        cnts[k] = cnts.get(k, 0) + 1

    u_res = [u - (sums[k] / cnts[k]) for u, k in zip(u_values, strata_keys)]
    info = [wi * (ur * ur) for wi, ur in zip(w, u_res)]
    total_info = sum(info)
    if total_info <= 0:
        return None
    a_sq = sum((x / total_info) ** 2 for x in info)
    return (1.0 / a_sq) if a_sq > 0 else None


def summarize_support_blinded(
    support_records: list[SupportLaneRecord],
    season: int,
    min_cell: int = 20,
) -> BlindQASummary:
    """Compute blinded 9-stage funnel, common support, Kish ESS, and exposure ESS.

    Never reads MeasurementLaneRecord Y outcomes.
    """
    games = {r.gid for r in support_records}
    state_valid = [r for r in support_records if r.in_state_valid_half]
    hist_ok = [r for r in state_valid if r.history_complete and r.u_exposure is not None]
    next_ok = [r for r in hist_ok if r.has_next_offense and r.has_leadoff_pa]
    classifiable = [r for r in next_ok if r.is_classifiable]

    excl: dict[str, int] = {}
    for r in support_records:
        if r.exclusion_reason is not None:
            excl[r.exclusion_reason] = excl.get(r.exclusion_reason, 0) + 1

    # Group by pre-origin stratum: (inning_bin, top_bot, score_diff_def_clipped)
    strata: dict[tuple, list[SupportLaneRecord]] = {}
    for r in classifiable:
        sd = max(-3, min(3, r.score_diff_def))
        key = (min(r.inning, 9), r.top_bot, sd)
        strata.setdefault(key, []).append(r)

    supported_recs: list[SupportLaneRecord] = []
    supported_strata_keys: list[tuple] = []
    supported_cells = 0

    for key, recs in strata.items():
        if len(recs) < min_cell:
            continue
        u_vals = sorted(r.u_exposure for r in recs if r.u_exposure is not None)
        if len(u_vals) < min_cell:
            continue
        p10 = u_vals[int(0.10 * (len(u_vals) - 1))]
        p90 = u_vals[int(0.90 * (len(u_vals) - 1))]
        n_neg = sum(1 for u in u_vals if u <= -0.05)
        n_pos = sum(1 for u in u_vals if u >= 0.05)
        if (p90 - p10) >= 0.10 and n_neg >= 5 and n_pos >= 5:
            supported_cells += 1
            for r in recs:
                supported_recs.append(r)
                supported_strata_keys.append(key)

    all_u = sorted(r.u_exposure for r in supported_recs if r.u_exposure is not None)
    iqr_10_90: float | None = None
    if len(all_u) >= 2:
        iqr_10_90 = all_u[int(0.90 * (len(all_u) - 1))] - all_u[int(0.10 * (len(all_u) - 1))]

    kish = compute_kish_ess([1.0] * len(supported_recs))
    exp_ess = compute_exposure_info_ess(
        [float(r.u_exposure) for r in supported_recs if r.u_exposure is not None],
        supported_strata_keys,
    )

    return BlindQASummary(
        season=season,
        canonical_games=len(games),
        origin_halves=len(support_records),
        state_valid_halves=len(state_valid),
        history_5pa_valid=len(hist_ok),
        next_offense_present=len(next_ok),
        first_pitch_classifiable=len(classifiable),
        supported_opportunities=len(supported_recs),
        supported_cells=supported_cells,
        kish_ess=kish,
        exposure_info_ess=exp_ess,
        u_iqr_10_90=iqr_10_90,
        exclusion_counts=excl,
    )


def summarize_measurement_blinded(
    measurement_records: list[MeasurementLaneRecord],
) -> dict[str, int | float | None]:
    """Compute first-pitch recovery & classifiability rates without exposure U."""
    total = len(measurement_records)
    if total == 0:
        return {"total": 0, "recovered": 0, "classifiable": 0, "recovery_rate": None, "classifiable_rate": None}
    recovered = sum(1 for r in measurement_records if r.first_physical_code is not None)
    classifiable = sum(1 for r in measurement_records if r.swing_class in {"swing", "take"})
    return {
        "total": total,
        "recovered": recovered,
        "classifiable": classifiable,
        "recovery_rate": recovered / total,
        "classifiable_rate": classifiable / total,
    }
