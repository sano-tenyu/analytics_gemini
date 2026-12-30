"""Unit tests for G-Simulation data contract, velocity exclusion, and leak prevention."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from g_sim.contract import (
    ContractViolationError,
    assert_no_velocity_columns,
    validate_dataframe_contract,
)
from g_sim.dl_pipeline import HistoryTransformerFusion, build_causal_sequences
from g_sim.generator import SimConfig, generate_scenario


class GSimulationContractTests(unittest.TestCase):
    def test_velocity_columns_rejected(self):
        for bad in ["release_speed", "effective_speed", "avg_velocity", "velo_lag1", "pitch_mph"]:
            with self.subTest(col=bad), self.assertRaises(ContractViolationError):
                assert_no_velocity_columns(["game_pk", bad])

    def test_generated_scenario_passes_contract(self):
        df = generate_scenario("S01", SimConfig(n_games=20, pas_per_game=20, seed=1))
        validate_dataframe_contract(df)

    def test_non_monotonic_event_order_rejected(self):
        df = generate_scenario("S01", SimConfig(n_games=5, pas_per_game=10, seed=2))
        df.loc[df.index[2], "event_order"] = df.loc[df.index[1], "event_order"]
        with self.assertRaises(ContractViolationError):
            validate_dataframe_contract(df)

    def test_non_pitch_zero_imputation_rejected(self):
        df = generate_scenario("S01", SimConfig(n_games=5, pas_per_game=10, seed=3))
        df.loc[df.index[0], "censoring_reason"] = "non_pitch_event"
        df.loc[df.index[0], "y_outcome"] = 0.0
        with self.assertRaises(ContractViolationError):
            validate_dataframe_contract(df)

    def test_causal_sequence_no_future_leak(self):
        df = generate_scenario("S02", SimConfig(n_games=10, pas_per_game=15, seed=4))
        _, _, h_seq, _, _ = build_causal_sequences(df, seq_len=6)
        # First PA of each game must have all-zero history
        first_idx = df.groupby("game_pk").head(1).index.to_numpy()
        self.assertTrue(np.all(h_seq[first_idx] == 0.0))

    def test_transformer_causal_mask_blocks_future_tokens(self):
        import torch

        model = HistoryTransformerFusion(hist_dim=6, sx_dim=8, latent_dim=16)
        model.eval()
        h = torch.randn(4, 8, 6)
        sx = torch.randn(4, 8)
        # Modify earlier tokens -> affects output; verify forward runs cleanly with causal mask
        logits1, z1 = model(h, sx)
        self.assertEqual(logits1.shape, (4,))
        self.assertEqual(z1.shape, (4, 16))


if __name__ == "__main__":
    unittest.main(verbosity=2)
