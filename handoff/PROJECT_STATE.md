# PROJECT STATE: 研究の現在状態

- **最終更新日**: `2026-12-30`
- **現在ブランチ**: `development_gemini_01`（`main` 保全、`analytics_test2` 未変更）
- **現在工程**: `G-Integration / G-Design-Revision / G-DL-Design / G-Vector-Design / G-Feasibility-Plan / G-Research-Management` 完了（設計・照合フェーズ終了、実データ未使用）

---

## 1. 完了した工程
1. **G-Review / G-Design (v1)**（`output/G_*_20261230_v1.md` 5ファイル、保全済）
2. **G-Integration**（`research_shared/stage2` の A〜K-N0、旧73/新39仮説との照合完了）
3. **G-Design-Revision**（手法10種の理論評価、9交絡源と限界明記、仮説・設計 v2化）
4. **G-DL / Vector / Feasibility Design**（DL設計、モデル比較計画 `M00〜M07`、潜在空間・可視化設計、環境確認、データ要求書、13シナリオ合成計画）
5. **G-Research-Management**（`handoff/` 恒久資料 6点整備）

## 2. 未着手の工程
- **G-Simulation**: 合成データ13シナリオの実装・検証（次工程）
- **G-Data-Audit**: K-N1データ受領後の監査・球速除外・年度差確認
- **G-Statistical-Analysis**: `G-H01`〜`G-H12` の実証
- **G-DL-Analysis / Vector-Analysis / Visualization**: DL学習・潜在空間定量評価・V01〜V12可視化
- **G-Validation / Integration-Final**: 未使用年度での独立再現・Codex統合

## 3. 主要仮説・検討中の仮説
- **最優先（High）**: `G-H01`（過剰持続性）、`G-H02`（予想外度 $Z-p$）、`G-H05`（投手交代波及）、`G-H06`（攻守交代波及）、`G-H08`（行動・結果分離）、`G-H09`（過剰反応 vs 合理的適応）、`G-H12`（結果ラベル vs 物理的質）、`G-H13`（DL潜在空間の同状態異履歴分離）
- **中・低優先**: `G-H03`, `G-H04`, `G-H07`, `G-H10`, `G-H11`, `G-H14`

## 4. 使用可能なデータと未解決事項
- **現在使用可能**: 仕様資料、ダミーCSV契約（`tests/test_input_contract.py`）、`research_shared/stage2` 集計・報告。
- **承認待ち・未解決**:
  1. `analytics_gemini/.venv` への PyTorch (MPS) 等パッケージ導入承認
  2. `train_1705`（K-N1列限定版）の実データ利用承認
  3. 2022–2025年未使用年度の独立確認用データとしての互換性・利用承認
  4. `exit_velocity` / `launch_angle`（打球質）および `umpire_id` のK-N1提供可否

## 5. 次工程への着手条件
- 合成データ検証（G-Simulation）自体は実データ不要。ただし PyTorch を用いた DL パイプラインの合成テストまで行う場合は、研究者の `.venv` パッケージ導入承認が必要（NumPy/scikit-learn のみの統計・線形テストは現環境でも実行可能）。

## 6. 重要成果物パス
- 初期設計（保全）: `output/G_*_20261230_v1.md`
- 統合・改訂・DL・実行計画: `output/G_Initial_Integration_Report_v1.md`（全18ファイル索引あり）
- 引継ぎ資料: `handoff/RESEARCH_CHARTER.md`, `PROJECT_STATE.md`, `RESEARCH_WORKFLOW.md`, `DECISION_LOG.md`, `DATA_ACCESS_AND_SPLIT.md`, `NEXT_TASK_PROMPT.md`
