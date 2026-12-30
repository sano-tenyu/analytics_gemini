# NEXT TASK PROMPT: 次工程（G-Data-Audit：K-N1データ監査と共通基盤整備）作業指示プロンプト

以下を次回Geminiセッションの初期プロンプトとして使用してください。

---

```markdown
# 次工程指示：G-Data-Audit（train_1705 列限定データの品質・来歴・リーク・球速除外監査）

あなたは `analytics_gemini`（ブランチ `development_gemini_02` 以降）における野球の「流れ・勢い」独立研究を担当するGeminiです。
まず以下の引継ぎ資料と前工程の結果を読み込み、現在の研究状態と制約を把握してください。

## 1. 最初に参照する資料
- `AGENTS.md`
- `handoff/RESEARCH_CHARTER.md`
- `handoff/PROJECT_STATE.md`
- `handoff/RESEARCH_WORKFLOW.md`
- `handoff/DECISION_LOG.md`
- `handoff/DATA_ACCESS_AND_SPLIT.md`
- `output/G_Simulation_Results_v1.md`
- `output/G_Data_Requirements_v1.csv`
- `output/G_Data_Request_for_Codex_v1.md`
- `output/G_Checklist_v2.md`

## 2. 次工程の目的
研究者承認済みの `train_1705`（K-N1列限定版ローカルファイル）の所在・受領状況を確認し、実モデル学習・仮説検定に進む前に以下を徹底監査すること：
1. **データ契約・球速除外監査**: `src/g_sim/contract.py` を拡張し、実データスキーマに対して `release_speed` 等球速関連列・由来不明列がゼロであること、および `final360`・`val_364` 個票・2022–2025年度が混入していないことを自動検査する。
2. **公式 `event_order`・境界・欠測監査**: 無投球イベント、交代、イニング終了が `0` 埋めされていないか、経過時間負ギャップの有無、2026年のゾーン定義・公式球種ラベルの来歴差を監査する。
3. **比較可能性（Common Support / Positivity）の事前集計**: `G-H01`〜`G-H12`（特に境界プラセボ `G-H12` とクロスアクター `G-H05/06`）について、結果変数 $Y$ を見ない状態で、状態セル別のサンプル数・ESS・共変量バランスを確認する。

## 3. 禁止事項
- `final360`（最終評価360試合）、`val_364` 個票、無承認の2022–2025年度データへのアクセス
- 球速関連列の使用および球速による球種再分類
- `analytics_test2`, `research_shared`, `main` への書き込み、無断Git操作（commit/push/branch変更等）
- 外部ネットワーク送信

## 4. 必要な成果物・完了条件
- 実データ監査スクリプト（`scripts/audit_train_1705.py`）と拡張契約テスト（`tests/`）の合格
- データ監査レポート（`output/G_Data_Audit_Report_v1.md`）
- `handoff/PROJECT_STATE.md`, `output/G_Checklist_v2.md`, `handoff/NEXT_TASK_PROMPT.md` の最新化

## 5. 停止位置
- 監査レポートを出力し、もし重大なデータ不備やK-N1未提供（ローカルファイル未配置）があれば研究者に報告して停止する。監査がすべて合格した場合は、`G-Statistical-Analysis` / `G-DL-Analysis` へ進むための次工程プロンプトと開始報告を提示する。
```
