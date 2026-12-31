# K-N5-Blind-QA-Setup：Codex研究仕様の引継ぎと移管監査（Setup-1 / Setup-5）

**作成日**: 2026-12-31  
**対象リポジトリ**: `analytics_gemini`（作業ブランチ: `development_gemini_11`）  
**目的**: Codexが構築した `K-N5-Blind-QA-Pre` の品質ゲート・許可集計・入出力契約・契約テストをGemini側へ安全に移管し、変更点と境界を明確化する。

---

## 1. 引継ぎ対象の概要と移管範囲

Codex側（`analytics_test2`）の以下の準備成果を読み取り専用で参照し、**安全なコード・固定設定・合成データ契約テストのみ**をGemini側へ移管した。実データ・個票・保護済み特徴量・目的変数は一切コピーしていない。

| 項目 | Codex原本（`K-N5-Blind-QA-Pre`） | Gemini移管結果（`K-N5-Blind-QA-Setup`） | 変更・拡張の有無 |
|---|---|---|---|
| 品質ゲート | `K_N5_Blind_QA_Pre_Quality_Gates.csv`（12件: `G01`–`G12`） | `output/G_K_N5_Blind_QA_Setup_Quality_Gates.csv` | 12件の定義・閾値を維持し `gemini_setup_status` 列を追加 |
| 許可集計 | `K_N5_Blind_QA_Pre_Aggregation_Whitelist.csv`（15種） | 契約JSON `allowed_metrics` として完全継承（15種） | 変更なし |
| 入出力契約 | `K_N5_Blind_QA_Pre_Input_Output_Contract.json` | `output/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json` | VM隔離方針（`vm_built: false`, `live_qa: false`）および `CODE_HASH_MISMATCH` / `NETWORK_DENIED` を追加 |
| 実行セッション・検証器 | `scripts/phase_kn5_blind_qa_fixture.py` | `src/g_blind_qa/fixture_session.py` | コード・設定ハッシュ検証およびネットワーク状態拒否を追加 |
| 契約テスト | `tests/test_phase_kn5_blind_qa_fixture.py`（24件） | `tests/test_g_blind_qa_setup.py`（26件） | 24件を完全継承し、コード改ざん検知（`test_25`）と通信有効拒否（`test_26`）を追加 |
| 年度×仮説独立性 | `76`組（`A: 48`, `B: 24`, `C: 0`, `U: 4`） | そのまま維持（`IC02a`は2022–2025全4年度で`A`） | 変更なし |

---

## 2. 品質ゲート12件・許可集計15種の継承

- **品質ゲート12件（`G01`–`G12`）**: 試合数・完了打席数・初物理球復元率（年度別95%以上）・Swing分類可能率（年度別98%以上）・独立公式照合（有効対応200件以上、一致率98%以上、Wilson下限95%以上）・状態一致・半回境界・直前5PA履歴・共通支持/ESS・出力安全性までを完全に維持した。
- **許可集計15種**: `annual_games`, `completed_pa`, `first_pitch_recovery`, `swing_measurement_agreement`, `missingness`, `state_match`, `half_endpoint`, `history_five`, `observed_opportunities`, `exposure_distribution`, `support_yield`, `effective_n`, `time_opportunity`, `cluster_information`, `sample_feasibility` のみを許可し、少数セル（20未満）は `<SUPPRESSED>` へ抑止する仕様を維持した。

---

## 3. 主要仮説と仮説台帳の境界（混同防止）

1. **主要仮説 `IC02a` の維持**:  
   `IC02a`（守備側の直前5完了打席 `T04` の `p - Z` 履歴 → 次の攻撃先頭打席 `T08` の初回投球Swing率、`Correction` 基準 `no_inherited_core_five-first_swing`: 2026開発データで 8,326 obs / 1,010 games / ESS 3,475）を独立確認の第一候補としてそのまま維持する。
2. **`G-H06` / `G-H08` との厳格な分離**:  
   Gemini独自の `G-H08`（同一攻撃半回の平均RE24）および `G-H06`（ピンチ脱出、比較群定義がCodexと異なる）を `IC02a` と同一視しない。今回のSetup移管によって `G-H06` / `G-H08` の独立確認実施許可が自動的に得られたとはみなさない。
3. **K-N6-Pre仮説台帳の未照合事項の保全**:  
   Codex側統合台帳142項目と、Geminiが `K-N6-Pre` で参照した116行の対応差は、別途台帳照合対象として保全し、今回のQA環境構築では新しい仮説台帳の再作成を行わない。

---

## 4. 変更差分と安全停止仕様

- **コード・設定の固定（Setup-5）**: `BlindQAFixtureSession` にコード・設定のSHA-256マニフェスト照合を組み込み、期待ハッシュと不一致の場合は `ContractStop("CODE_HASH_MISMATCH")` で停止する。
- **通信遮断の強制（Setup-4 / Setup-6）**: QA実行コンテキストでネットワーク有効フラグが渡された場合、`ContractStop("NETWORK_DENIED")` で即座に停止する。
- **未承認事項の明示**: 専用VMはホスト上に未構築（`vm_built: false`）であり、実データ搬入・Blind-QA実行・期待値モデル学習・`K-N5` / `G-Validation` はすべて未承認・未実施である。
