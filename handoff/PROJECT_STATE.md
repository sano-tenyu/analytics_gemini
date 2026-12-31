# PROJECT STATE: 研究の現在状態

- **最終更新日**: `2026-12-31`
- **現在ブランチ**: `development_gemini_20`（`main` 未変更、`analytics_test2` 未変更）
- **現在工程**: **`K-N5-Blind-QA-Setup-Remediation-III` 完了（Codex再監査＆研究者承認待ち）**（[G_K_N5_Blind_QA_Remediation_III_Final_Report.md](../output/G_K_N5_Blind_QA_Remediation_III_Final_Report.md)）。Codex第2次再監査（`development_40`, 判定C）を受け、Gate B阻害要因（`QA-1` `p_pre`列非保持 `II02`、未登録ZIPメンバー拒否 `II11`、`QA-2` 全行`p`欠損拒否 `II03`、`flock` 一回公開 `II05`、段階別スキーマ `II06`/`II07`、同時原子公開 `II08`、構造化 `stderr` `II09`、非完了PA `Z=None` `II10`）を改修し、Codex第2次追加11件 **11/11 PASS**・Gemini **66/66 PASS** を達成。v1–v4 ISOを保全した上で `blind_qa_transfer_pkg_v5.iso` 候補を作成。実VM・実データ搬入・本番実行は未承認。

---

## 1. 完了した工程
1. **G-Review / G-Design (v1)**（`output/G_*_20261230_v1.md` 5ファイル、保全済）
2. **G-Integration**（`research_shared/stage2` の A〜K-N0、旧73/新39仮説との照合完了）
3. **G-Design-Revision**（手法10種の理論評価、9交絡源と限界明記、仮説・設計 v2化）
4. **G-DL / Vector / Feasibility Design**（DL設計、モデル比較計画 `M00〜M07`、潜在空間・可視化設計、環境確認、データ要求書、13シナリオ合成計画）
5. **G-Research-Management**（`handoff/` 恒久資料 6点整備）
6. **G-Simulation**（`.venv` 構築、`src/g_sim/` 実装、ユニットテスト 10/10 合格、S01〜S13 検証完了 → `output/G_Simulation_Results_v1.md`）
7. **G-Data-Audit**（`2026_train` 4テーブル 502,345投球/129,211 PAのSHA-256・球速除外・欠測・境界40,817球監査完了 → `output/G_Data_Audit_Report_v1.md`）
8. **G-Statistical-Analysis & G-DL-Analysis (`2026_train`)**（参照328試合＋評価1,377試合・103,692 PAで `G-H01..H12` および5シード `M00/M02/M05/M06` + `D-07` 完了 → `output/G_Empirical_Results_2026train_v1.md`）
9. **Codex統合比較資料（`handoffs/gemini` 提出案 v1/v2）**（`output/G_Handoff_Submission_20261230_v1.md`, `v2.md`, `G_Codex_Comparison_Table_20261230_v1.csv`）
10. **G-H12 カウント完全層別精査**（`output/G_H12_CountMatched_Report_v1.md`）
11. **G-Correction**（前方拡大窓 DML、半イニング円環置換、非Pad限定 `M06`、BH-FDR、初球スイング品質監査、MC較正、5シードCKA、`G-H12` MDE訂正 → `output/G_Correction_Audit_Report_v1.md`, `output/G_Checklist_v3.md`）
12. **G-Correction-Final / G-Review-Integration / Q22〜Q26検算**（`CR1` 推論較正、動的BH-FDR、`G-Validation_Preregistration_v2.md`、`G_Handoff_Submission_20261231_v5.md`）
13. **K-N6-Pre-1〜7 ＆ G-Representation-Review-1〜7**（130仮説暫定統合・潜在表現監査 → `output/K_N6_Pre_Final_Report.md`, `output/G_Representation_Review_Report.md`）
14. **K-N5-Blind-QA-Setup**（Codex `K-N5-Blind-QA-Pre` の12ゲート・15許可集計・24契約テスト移管＋ハッシュ/通信遮断テスト26件全合格、参照年度比較・UTM VM設計・承認票整備 → `output/G_K_N5_Blind_QA_Setup_Final_Report.md`）

## 2. 未着手の工程
- **G-Validation（独立再現・次工程候補）**: 未使用年度（2022–2025年候補、K-N1整備・承認後）での初球スイング行動変化および打球境界実験の独立検証
- **G-Integration-Final**: Codex側（K-N0〜K-N8）との成果比較・相互監査・統合報告

## 3. 主要仮説・検討中の仮説
- **最優先（High）**: `G-H01`（過剰持続性）、`G-H02`（予想外度 $Z-p$）、`G-H05`（投手交代波及）、`G-H06`（攻守交代波及）、`G-H08`（行動・結果分離）、`G-H09`（過剰反応 vs 合理的適応）、`G-H12`（結果ラベル vs 物理的質）、`G-H13`（DL潜在空間の同状態異履歴分離）
- **中・低優先**: `G-H03`, `G-H04`, `G-H07`, `G-H10`, `G-H11`, `G-H14`

## 4. 使用可能なデータと未解決事項
- **現在使用可能**: 仕様資料、ダミーCSV契約（`tests/test_input_contract.py`）、`research_shared/stage2` 集計・報告。
- **研究者承認済み（2026-12-30）**:
  1. `analytics_gemini/.venv` への PyTorch (MPS) / LightGBM 等パッケージ導入（許可済・今後自律実行可）
  2. Codex（K-N1）へのデータ要求仕様（[G_Data_Request_for_Codex_v1.md](../output/G_Data_Request_for_Codex_v1.md)）の共有（許可済）
  3. G-Simulation 完了後の `train_1705`（K-N1列限定版）を用いたデータ監査・実証（許可済）
- **未解決・確認待ち**:
  1. 2022–2025年未使用年度の独立確認用データとしての互換性・利用履歴（K-N1監査待ち）
  2. `exit_velocity` / `launch_angle`（打球質）および `umpire_id` のK-N1提供可否
  3. Gitコミット／プッシュ等の操作（引き続き研究者判断）

## 5. 次工程への着手条件
- 合成データ検証（G-Simulation）は即時着手可能（PyTorch導入を含む `.venv` 構築も許可済み）。

## 6. 重要成果物パス
- 初期設計（保全）: `output/G_*_20261230_v1.md`
- 統合・改訂・DL・実行計画: `output/G_Initial_Integration_Report_v1.md`（全18ファイル索引あり）
- 引継ぎ資料: `handoff/RESEARCH_CHARTER.md`, `PROJECT_STATE.md`, `RESEARCH_WORKFLOW.md`, `DECISION_LOG.md`, `DATA_ACCESS_AND_SPLIT.md`, `NEXT_TASK_PROMPT.md`
