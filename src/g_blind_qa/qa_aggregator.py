"""Setup-Production-4 (Remediation-II): Blinded QA funnel, common support, Kish/exposure ESS, and closed output schema."""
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
    return count if count >= minimum_cell else "<SUPPRESSED>"


def band_count(count: int, width: int = 10, minimum_cell: int = 20) -> dict | None:
    if count < minimum_cell:
        return None
    lower = math.floor((count + 1e-12) / width) * width
    return {"lower": int(lower), "upper": int(lower + width)}


def band_rate(numerator: int, denominator: int, width: float = 0.05, minimum_cell: int = 20) -> dict | None:
    if denominator <= 0 or numerator < minimum_cell or (denominator - numerator) < minimum_cell:
        return None
    val = numerator / denominator
    lower = math.floor((val + 1e-12) / width) * width
    if lower >= 1.0:
        lower = 1.0 - width
    upper = min(1.0, lower + width)
    return {"lower": round(lower, 6), "upper": round(upper, 6)}


def _is_valid_interval(obj: object, allow_float: bool) -> bool:
    if obj is None:
        return True
    if not isinstance(obj, dict) or set(obj.keys()) != {"lower", "upper"}:
        return False
    lo, hi = obj["lower"], obj["upper"]
    allowed_t = (int, float) if allow_float else (int,)
    if type(lo) not in allowed_t or type(hi) not in allowed_t:
        return False
    if allow_float:
        return math.isfinite(lo) and math.isfinite(hi) and 0.0 <= lo <= hi <= 1.0
    return 0 <= lo <= hi


def validate_whitelisted_output(payload: dict) -> None:
    """R20/II06/II07: Closed stage-specific schema validation with [0,1] rate bounds."""
    def _scan_forbidden(obj: object) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                low = str(k).lower()
                if low in FORBIDDEN_REPORT_KEYS or "swing_rate" in low or "p_val" in low or "q_val" in low:
                    raise ContractStop("FORBIDDEN_DISCLOSURE")
                _scan_forbidden(v)
        elif isinstance(obj, list):
            for item in obj:
                _scan_forbidden(item)

    _scan_forbidden(payload)

    count_keys = {"annual_games", "observed_opportunities", "state_match", "history_five"}
    rate_keys = {"first_pitch_recovery", "support_yield"}
    meta_keys = {"season", "qa_mode"}

    qa_mode = payload.get("qa_mode")
    if qa_mode == "blind_qa_1":
        stage_allowed = {"season", "qa_mode", "annual_games", "observed_opportunities", "state_match", "first_pitch_recovery"}
    else:
        stage_allowed = ALLOWED_WHITELIST_METRICS | meta_keys

    for key, val in payload.items():
        if key not in stage_allowed:
            raise ContractStop("OUTPUT_NOT_WHITELISTED")
        if key == "season":
            if type(val) is not int or val not in {2022, 2023, 2024, 2025}:
                raise ContractStop("OUTPUT_SCHEMA_DENIED")
        elif key == "qa_mode":
            if val not in {"blind_qa_1", "blind_qa_2"}:
                raise ContractStop("OUTPUT_SCHEMA_DENIED")
        elif key in count_keys:
            if not _is_valid_interval(val, allow_float=False):
                raise ContractStop("OUTPUT_SCHEMA_DENIED")
        elif key in rate_keys:
            if not _is_valid_interval(val, allow_float=True):
                raise ContractStop("OUTPUT_SCHEMA_DENIED")
        elif key == "effective_n":
            if not isinstance(val, dict) or set(val.keys()) != {"kish_ess", "exposure_info_ess"}:
                raise ContractStop("OUTPUT_SCHEMA_DENIED")
            if not _is_valid_interval(val["kish_ess"], allow_float=False) or not _is_valid_interval(val["exposure_info_ess"], allow_float=False):
                raise ContractStop("OUTPUT_SCHEMA_DENIED")
        else:
            raise ContractStop("OUTPUT_SCHEMA_DENIED")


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
    n = len(u_values)
    if n == 0 or len(strata_keys) != n:
        return None
    w = weights if weights is not None else [1.0] * n

    w_u_sums: dict[tuple, float] = {}
    w_sums: dict[tuple, float] = {}
    for u, k, wi in zip(u_values, strata_keys, w):
        w_u_sums[k] = w_u_sums.get(k, 0.0) + wi * u
        w_sums[k] = w_sums.get(k, 0.0) + wi

    u_res = [
        u - (w_u_sums[k] / w_sums[k]) if w_sums[k] > 0 else 0.0
        for u, k in zip(u_values, strata_keys)
    ]
    info = [wi * (ur * ur) for wi, ur in zip(w, u_res)]
    total_info = sum(info)
    if total_info <= 0:
        return None
    a_sq = sum((x / total_info) ** 2 for x in info)
    return (1.0 / a_sq) if a_sq > 0 else None


def _median(sorted_vals: list[float]) -> float:
    n = len(sorted_vals)
    mid = n // 2
    if n % 2 == 1:
        return sorted_vals[mid]
    return 0.5 * (sorted_vals[mid - 1] + sorted_vals[mid])


def summarize_support_blinded(
    support_records: list[SupportLaneRecord],
    season: int,
    min_cell: int = 20,
) -> BlindQASummary:
    """R12: Uses true median for even-sized cells and float tolerance for P90 - P10 >= 0.10."""
    games = {r.support_game_token for r in support_records}
    state_valid = [r for r in support_records if r.in_state_valid_half]
    hist_ok = [r for r in state_valid if r.history_complete and r.u_exposure is not None]
    next_ok = [r for r in hist_ok if r.has_next_offense and r.has_leadoff_pa]
    classifiable = [r for r in next_ok if r.is_classifiable]

    excl: dict[str, int] = {}
    for r in support_records:
        if r.exclusion_reason is not None:
            excl[r.exclusion_reason] = excl.get(r.exclusion_reason, 0) + 1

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
        med = _median(u_vals)
        n_low = sum(1 for u in u_vals if u <= med - 0.05 + 1e-12)
        n_high = sum(1 for u in u_vals if u >= med + 0.05 - 1e-12)
        if (p90 - p10) >= (0.10 - 1e-12) and n_low >= 5 and n_high >= 5:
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
    total = len(measurement_records)
    if total == 0:
        return {"total": 0, "recovered": 0, "classifiable": 0, "recovery_rate": None, "classifiable_rate": None}
    recovered = sum(1 for r in measurement_records if r.first_physical_code is not None)
    classifiable = sum(
        1 for r in measurement_records
        if r.recovery_status == "ok" and r.swing_class in {"swing", "take"}
    )
    return {
        "total": total,
        "recovered": recovered,
        "classifiable": classifiable,
        "recovery_rate": recovered / total,
        "classifiable_rate": classifiable / total,
    }
