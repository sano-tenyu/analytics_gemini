"""Synthetic baseball generator for the 13 G-Simulation scenarios (S01-S13)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import pandas as pd

SCENARIO_DESCRIPTIONS: Dict[str, str] = {
    "S01": "Pure Markov (no history effect)",
    "S02": "Short-term history (1-3 PA)",
    "S03": "Long-term history (half-inning / game-wide)",
    "S04": "Exponential decay (half-life tau=3 PA)",
    "S05": "Nonlinear amplification (streak acceleration)",
    "S06": "Critical reversal (opposite shock flips sign)",
    "S07": "Apparent history from player ability (A1)",
    "S08": "Apparent history from nonlinear state S_pre (A4)",
    "S09": "Unobserved day form U_day (A2)",
    "S10": "Fatigue (A3: pitch count / TTO)",
    "S11": "Endogenous pitcher removal / censoring (A7)",
    "S12": "Order-dependent sequence ([A,B] vs [B,A])",
    "S13": "Condition-dependent sign (high LI +, low LI -)",
}


def _sigmoid(x: np.ndarray | float) -> np.ndarray | float:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20.0, 20.0)))


@dataclass
class SimConfig:
    n_games: int = 240
    pas_per_game: int = 36
    seed: int = 42


def generate_scenario(scenario_id: str, config: SimConfig | None = None) -> pd.DataFrame:
    """Generate a synthetic event-ordered dataset for a given scenario S01-S13.

    All generated datasets strictly exclude pitch speed and enforce S_pre / S_post separation.
    """
    if scenario_id not in SCENARIO_DESCRIPTIONS:
        raise ValueError(f"Unknown scenario_id: {scenario_id}")
    cfg = config or SimConfig()
    rng = np.random.default_rng(cfg.seed + int(scenario_id[1:]) * 1009)

    n_batters = 250
    n_pitchers = 100
    batter_skills = rng.normal(0.0, 0.25 if scenario_id != "S07" else 0.75, size=n_batters)
    pitcher_skills = rng.normal(0.0, 0.25 if scenario_id != "S07" else 0.75, size=n_pitchers)

    rows: List[dict] = []
    for g in range(cfg.n_games):
        game_pk = 100000 + g
        # Unobserved day form (S09)
        day_form_team0 = rng.normal(0.0, 0.65) if scenario_id == "S09" else 0.0
        day_form_team1 = rng.normal(0.0, 0.65) if scenario_id == "S09" else 0.0

        # Assign starting pitchers & lineups
        sp = [int(rng.integers(0, n_pitchers)), int(rng.integers(0, n_pitchers))]
        rp = [int(rng.integers(0, n_pitchers)), int(rng.integers(0, n_pitchers))]
        current_pitcher = [sp[0], sp[1]]
        pitch_count = [0, 0]
        bf_count = [0, 0]

        score = [0, 0]
        inning = 1
        topbot = 0  # 0=Top (team 0 bats, team 1 pitches), 1=Bot
        outs = 0
        runners = 0
        half_inning_id = 0

        # History trackers per batting/pitching side
        last_shocks: List[List[float]] = [[], []]
        last_labels: List[List[int]] = [[], []]  # +1 success, -1 fail
        exp_state = [0.0, 0.0]
        streak = [0, 0]
        prev_pitcher_shock = [0.0, 0.0]  # for cross-actor S02-S06 / pitcher change

        event_order = 0
        for step in range(cfg.pas_per_game):
            bat_team = topbot
            pit_team = 1 - topbot
            event_order += 1

            # Check endogenous pitcher change (S11 or normal high pitch count)
            is_p_chg = 0
            if pitch_count[pit_team] >= 28 or (
                scenario_id == "S11" and len(last_shocks[bat_team]) >= 2 and sum(last_shocks[bat_team][-2:]) > 1.2
            ):
                if current_pitcher[pit_team] != rp[pit_team]:
                    is_p_chg = 1
                    prev_pitcher_shock[pit_team] = (
                        last_shocks[bat_team][-1] if last_shocks[bat_team] else 0.0
                    )
                    current_pitcher[pit_team] = rp[pit_team]
                    pitch_count[pit_team] = 0
                    bf_count[pit_team] = 0

            pitcher_id = current_pitcher[pit_team]
            batter_id = int((step + bat_team * 13 + g * 7) % n_batters)
            b_skill = batter_skills[batter_id]
            p_skill = pitcher_skills[pitcher_id]
            score_diff = score[bat_team] - score[pit_team]
            li_pre = float(np.clip(1.8 - 0.25 * abs(score_diff) + 0.25 * (runners > 0), 0.2, 2.5))
            tto = 1 + bf_count[pit_team] // 9
            p_cnt = pitch_count[pit_team]

            # True baseline logit
            base_logit = -0.75 + b_skill - p_skill

            # Scenario-specific true effect
            mom_effect = 0.0
            h_list = last_shocks[bat_team]
            lbl_list = last_labels[bat_team]

            if scenario_id == "S01":
                mom_effect = 0.0
            elif scenario_id == "S02":
                # Short-term 1-3 PA
                mom_effect = 0.45 * sum(h_list[-3:]) / max(1, min(3, len(h_list))) if h_list else 0.0
            elif scenario_id == "S03":
                # Long-term game-wide
                mom_effect = 0.50 * float(np.mean(h_list)) if h_list else 0.0
            elif scenario_id == "S04":
                # Exponential decay tau=3
                mom_effect = 0.55 * exp_state[bat_team]
            elif scenario_id == "S05":
                # Nonlinear amplification on streak >= 2
                s_val = streak[bat_team]
                mom_effect = 0.25 * s_val + (0.35 * (s_val ** 2) if s_val >= 2 else 0.0)
            elif scenario_id == "S06":
                # Critical reversal: opposite shock flips sign sharply
                mom_effect = 0.60 * exp_state[bat_team]
            elif scenario_id == "S07":
                # Purely skill heterogeneity (already in b_skill, p_skill), zero true momentum
                mom_effect = 0.0
            elif scenario_id == "S08":
                # Nonlinear state S_pre effect only, zero momentum
                mom_effect = 0.45 * np.tanh(score_diff / 2.0) * (1.0 if outs == 2 else -0.3)
            elif scenario_id == "S09":
                # Unobserved day form only
                mom_effect = day_form_team0 if bat_team == 0 else day_form_team1
            elif scenario_id == "S10":
                # Fatigue only (pitch count / TTO)
                mom_effect = 0.03 * p_cnt + 0.15 * (tto - 1)
            elif scenario_id == "S11":
                # Endogenous censoring only, zero true momentum
                mom_effect = 0.0
            elif scenario_id == "S12":
                # Order-dependent: [+1, -1] -> +0.65, [-1, +1] -> -0.65
                if len(lbl_list) >= 2:
                    pair = (lbl_list[-2], lbl_list[-1])
                    if pair == (1, -1):
                        mom_effect = 0.65
                    elif pair == (-1, 1):
                        mom_effect = -0.65
            elif scenario_id == "S13":
                # Condition-dependent sign: high LI positive, low LI negative
                recent = h_list[-1] if h_list else 0.0
                mom_effect = (0.70 if li_pre >= 1.2 else -0.70) * recent

            # Physical quality (for G-H12 boundary natural experiment)
            phys_quality = float(rng.normal(0.0, 1.0))
            prob_true = float(_sigmoid(base_logit + mom_effect + 0.45 * phys_quality))
            prob_expected = float(_sigmoid(base_logit))

            # Boundary zone: phys_quality near 0.0 produces ~50/50 outcome label
            y_outcome = int(rng.random() < prob_true)
            z_minus_p = float(y_outcome - prob_expected)
            y_re24_resid = float(z_minus_p * (0.45 + 0.1 * (runners > 0)) + rng.normal(0.0, 0.05))
            a_fps = int(rng.random() < float(_sigmoid(-0.8 + 0.55 * mom_effect)))

            # Censoring metadata (check if this PA ends the half-inning or game)
            new_outs = outs + (1 if y_outcome == 0 else 0)
            is_inning_end = 1 if new_outs >= 3 else 0
            censoring_reason = "inning_end" if is_inning_end else ("pitcher_change" if is_p_chg else "none")
            if step == cfg.pas_per_game - 1:
                censoring_reason = "game_end"

            rows.append(
                {
                    "game_pk": game_pk,
                    "event_order": event_order,
                    "inning": inning,
                    "inning_topbot": "Top" if topbot == 0 else "Bot",
                    "half_inning_id": half_inning_id,
                    "pitcher_id": pitcher_id,
                    "batter_id": batter_id,
                    "outs_pre": outs,
                    "runner_bitmask_pre": runners,
                    "score_diff_pre": score_diff,
                    "li_pre": li_pre,
                    "prior_batter_skill": float(b_skill) if scenario_id != "S07" else float(b_skill),
                    "prior_pitcher_skill": float(p_skill) if scenario_id != "S07" else float(p_skill),
                    "pitch_count_in_app": p_cnt,
                    "tto": tto,
                    "phys_quality": phys_quality,
                    "prob_expected": prob_expected,
                    "z_minus_p": z_minus_p,
                    "prev_pitcher_shock": prev_pitcher_shock[pit_team],
                    "censoring_reason": censoring_reason,
                    "is_pitcher_change": is_p_chg,
                    "is_inning_end": is_inning_end,
                    "a_first_pitch_swing": a_fps,
                    "y_outcome": float(y_outcome),
                    "y_re24_resid": y_re24_resid,
                    "true_mom_effect": float(mom_effect),
                }
            )

            # Update state S_post -> next S_pre
            pitch_count[pit_team] += int(rng.integers(3, 6))
            bf_count[pit_team] += 1
            if y_outcome == 1:
                runners = min(7, (runners << 1) | 1)
                if runners >= 4 and rng.random() < 0.45:
                    score[bat_team] += 1
                    runners &= 3
                streak[bat_team] = max(1, streak[bat_team] + 1)
            else:
                streak[bat_team] = min(-1, streak[bat_team] - 1)
                outs = new_outs

            # Update history trackers
            shock = 1.0 if y_outcome == 1 else -0.5
            last_shocks[bat_team].append(shock)
            last_labels[bat_team].append(1 if y_outcome == 1 else -1)
            if scenario_id == "S06" and len(last_labels[bat_team]) >= 2 and last_labels[bat_team][-1] != last_labels[bat_team][-2]:
                # Critical reversal on opposite shock
                exp_state[bat_team] = -0.8 * exp_state[bat_team] + 0.6 * shock
            else:
                decay = 0.5 ** (1.0 / 3.0)  # tau = 3 PA
                exp_state[bat_team] = decay * exp_state[bat_team] + 0.35 * shock

            if is_inning_end:
                outs = 0
                runners = 0
                topbot = 1 - topbot
                half_inning_id += 1
                if topbot == 0:
                    inning += 1

    return pd.DataFrame(rows)
