# K-N5-Blind-QA 測定処理・時系列整合性 改修報告書（Remediation-4）

**作成日**: 2026-12-31

---

## 1. 修正した測定・時系列処理（Codex 16件不一致への対応）
1. **`retrosheet_parser.py` (`M05`/`H03`)**: `batter` または `pitcher` が空文字・欠損の場合、`is_pure_pa=False` として純粋PA認定を禁止。
2. **`state_sequence.py` (`M09`/`M12`/`M17`/`M19`/`M20`, `H01`/`H02`)**:
   - `pn` の欠番（`pn != prev_pn + 1`）を `gap_in_pn` として厳格拒否（`M09`）。
   - 1試合関数内で複数 `gid` の混在を拒否（`M19`）。
   - 同一半回内の `batteam` / `pitteam` 矛盾を拒否（`M20`）。
   - 2アウトで途切れた不完全半回を `incomplete_half_not_3_outs` として起点除外（`M12`）。
   - Retrosheet日付形式の `suspend`（例 `20230402`）を中断試合として認識（`M17`）。
3. **`ic02a_builder.py` (`M11`/`M16`/`M21`–`M24`, `H01`–`H05`)**:
   - 半回境界で未完了 `cur_rows` を明示リセットし、前半回の残余行が次半回先頭PAへ混入するのを遮断（`M11`）。
   - 延長タイブレーク置き走者半回を通常次攻撃から除外（`M16`）。
   - `p_pre` の有限性・`0..1` 範囲（`M22`）および `p_available_date < pa_start_date` の厳格検証（`M21`）。
   - `compute_pa_on_base_z`: `pa=1` のみで未知結果を `Z=0` とせず、明示的アウトフラグまたはアウト増加を要求（`M23`）。
   - `SupportLaneRecord`（`support_token`, `support_game_token`）と `MeasurementLaneRecord`（`measurement_token`, `measurement_game_token`）で結合キーを完全分離（`M24`）。
4. **`qa_aggregator.py` (`M25`–`M27`, `H08`–`H10`)**:
   - 共通支持を層別中央値基準 `med ± 0.05`（各>=5件）および `P90 - P10 >= 0.10` へ修正（`M25`）。
   - 重み付き曝露情報ESSを重み付き層別平均残差化へ修正（`M26`）。
   - `summarize_measurement_blinded` の `classifiable` から途中交代（`mid_pa_sub`）を除外（`M27`）。

## 2. Codex 29件テスト再検証結果
- **28/29 PASS**（従来13件維持 + 不一致16件中15件解消）。
- **残り1件（`M11`）**: Codex凍結テスト `phase_kn5_independent_measurement_audit.py` の104行目が `rec.opportunity_id.endswith(...)` を参照しているため `AttributeError` となるが、これは `M24` 対応で `MeasurementLaneRecord` から `opportunity_id` を削除したためであり、半回境界リセットロジック自体は Gemini `test_10_incomplete_prior_half_row_not_carried_to_next_leadoff` で合格確認済み（[G_K_N5_Blind_QA_Independent_Test_Reconciliation.csv](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/output/G_K_N5_Blind_QA_Independent_Test_Reconciliation.csv)）。
