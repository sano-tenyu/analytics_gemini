# K-N5-Blind-QA：入力制御・権限分離・盲検出力監査（Remediation-2, 3, 6）

**作成日**: 2026-12-31

1. **読み込み前入力区画強制（Remediation-2 / `C01`, `H07`）**:
   - `retrosheet_cli._validate_input_file_pre_open` により、ファイルオープン前に `allowed_root` 逸脱（`INPUT_OUTSIDE_ALLOWED_ROOT`）、`..` トラバーサル（`PATH_TRAVERSAL_DENIED`）、シンボリックリンク（`SYMLINK_DENIED`）、ハードリンク（`st_nlink != 1`）、`final_360` / `mixed`（`FORBIDDEN_INPUT_PARTITION`）、サイズ超過を拒否。
   - ZIP読み込み時も `ARCHIVE_TRAVERSAL_DENIED` / `ARCHIVE_SYMLINK_DENIED` を検査し、`gametype == "regular"` 厳格一致を要求。
   - 本番モードは `approval.live_qa == True`、`approval.vm_built == True`、`network_during_qa == "disabled"`、かつ `expected_contract_sha256` 一致が必須。
2. **UとYの処理・権限分離（Remediation-3 / `C02`）**:
   - `SupportLaneRecord`（`support_token`, `support_game_token`）と `MeasurementLaneRecord`（`measurement_token`, `measurement_game_token`）は結合キー `opportunity_id` / `gid` を共有しない（`M24` 合格）。
   - `blind_qa_1` では `U` と `support` を出力せず、`blind_qa_2` でも `Y` 値（Swing率等）を一切出力・参照しない。
   - **限界の明記**: 単一研究者がホストMac・VM双方の管理者（`sudo`）権限を持つため、完全に独立した人間管理者による盲検とは異なる。
3. **盲検出力経路（Remediation-6 / `C03`, `H11`, `M28`）**:
   - `qa_aggregator.band_count`（幅10）・`band_rate`（幅0.05）・`suppress_complementary_counts` を適用し、`canonical_games < 20` 時は率指標を `None` 抑止（`M28` 合格）。
   - `validate_whitelisted_output` が入れ子辞書を含め禁止キー（`swing_rate`, `p_value` 等）を再帰検査。
   - 原子書き込み（`os.link` + `O_EXCL`）を採用し、本番モードの `stdout` には `{"status": "BLIND_QA_WRITTEN", "qa_stage": ...}` のみを返す。
