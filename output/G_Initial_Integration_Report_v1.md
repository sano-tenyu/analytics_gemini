# G-Initial Integration Report: 初期統合・設計改訂・DL展開 総合記録

- **文書ID**: `G-IIR-20261230-v1`
- **作成日時**: `2026-12-30T10:45:00+09:00`
- **版**: `v1.0`

---

## 1. 実施内容の総括
本工程では、初回独自設計（v1、保全済）を基盤としつつ、`research_shared/stage2` の既存研究（A〜K-N0、旧73仮説・新39仮説）との厳格な照合（G-Integration）、手法・識別の再検討（G-Design-Revision）、Deep Learning表現学習・潜在ベクトル空間・可視化設計（G-DL / G-Vector-Design）、実施可能性・計算環境・合成検証計画（G-Feasibility-Plan）、および恒久的引継ぎ体制（G-Research-Management）を完成させた。

## 2. 全成果物一覧と所在

### 保全された初期設計（`output/`・変更なし）
- `output/G_Review_20261230_v1.md`
- `output/G_Hypothesis_Ledger_20261230_v1.md`
- `output/G_Analysis_Design_20261230_v1.md`
- `output/G_Roadmap_20261230_v1.md`
- `output/G_Checklist_20261230_v1.md`

### 今回新規作成した研究資料（`output/`）
1. [G_Integration_Report_v1.md](G_Integration_Report_v1.md) — A〜K-N0照合結果
2. [G_Hypothesis_Mapping_v1.csv](G_Hypothesis_Mapping_v1.csv) — G-H01〜14と旧73/新39仮説の対応表
3. [G_Method_Comparison_v1.md](G_Method_Comparison_v1.md) — 10手法の理論・仮定・限界
4. [G_Identification_Review_v1.md](G_Identification_Review_v1.md) — 9交絡源と独自4領域の発展
5. [G_Hypothesis_Ledger_v2.md](G_Hypothesis_Ledger_v2.md) — 改訂仮説台帳（G-H01〜14）
6. [G_Analysis_Design_v2.md](G_Analysis_Design_v2.md) — 改訂分析設計書
7. [G_Deep_Learning_Design_v1.md](G_Deep_Learning_Design_v1.md) — DL表現学習設計
8. [G_Model_Comparison_Plan_v1.md](G_Model_Comparison_Plan_v1.md) — G-DL-M00〜M07公平比較計画
9. [G_Vector_Space_Design_v1.md](G_Vector_Space_Design_v1.md) — 潜在ベクトル空間・軌跡・8項目適合性設計
10. [G_Visualization_Design_v1.md](G_Visualization_Design_v1.md) — 12種可視化仕様
11. [G_Data_Requirements_v1.csv](G_Data_Requirements_v1.csv) — 必要データ・来歴・球速除外列仕様
12. [G_Data_Request_for_Codex_v1.md](G_Data_Request_for_Codex_v1.md) — Codex（K-N1）へのデータ要求仕様
13. [G_Sample_Size_Plan_v1.md](G_Sample_Size_Plan_v1.md) — 分割再評価・学習曲線・検出力計画
14. [G_Computing_Environment_v1.md](G_Computing_Environment_v1.md) — 実機（Apple M5 / 16GB）確認と環境案
15. [G_Simulation_Plan_v1.md](G_Simulation_Plan_v1.md) — 13シナリオ合成データ検証計画
16. [G_Roadmap_v2.md](G_Roadmap_v2.md) — 改訂ロードマップ
17. [G_Checklist_v2.md](G_Checklist_v2.md) — 改訂チェックリスト
18. `output/G_Initial_Integration_Report_v1.md` — 本報告

### 今回新規作成した恒久引継ぎ資料（`handoff/`）
- `handoff/RESEARCH_CHARTER.md`
- `handoff/PROJECT_STATE.md`
- `handoff/RESEARCH_WORKFLOW.md`
- `handoff/DECISION_LOG.md`
- `handoff/DATA_ACCESS_AND_SPLIT.md`
- `handoff/NEXT_TASK_PROMPT.md`

## 3. 未確認・次工程への引継ぎ事項
- 2022–2025年の未使用年度データの互換性・許諾・利用履歴（K-N1監査待ち）
- `exit_velocity` / `launch_angle`（打球側計測値）および `umpire_id` のK-N1提供可否
- `analytics_gemini/.venv` への PyTorch (MPS) 等のインストール承認
- 合成データ13シナリオ（G-Simulation）によるDL/因果パイプラインの事前検証
