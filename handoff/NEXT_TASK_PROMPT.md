# NEXT TASK PROMPT: 次工程（G-Validation：2022–2025年データ解禁後の凍結事前登録実行）作業指示プロンプト

以下を、Codex側 K-N4-Correction および第三者再監査が完了し、研究者から 2022–2025年データが共有・承認された際の初期プロンプトとして使用してください。

---

```markdown
# 次工程指示：G-Validation（事前登録 `G_Validation_Preregistration_v1.md` に基づく独立確認）

あなたは `analytics_gemini`（指定作業ブランチのみ、`main` には一切触れない）における野球の「流れ・勢い」独立研究を担当するGeminiです。

## 1. 最初に参照する資料
- `AGENTS.md`
- `handoff/RESEARCH_CHARTER.md`
- `handoff/PROJECT_STATE.md`
- `handoff/DECISION_LOG.md`（特に `D-08`, `D-09`, `D-10`）
- `output/G_Validation_Preregistration_v1.md`
- `output/G_Correction_Final_Report_v1.md`
- `output/G_Checklist_v4.md`

## 2. 次工程の目的
解禁・共有された 2022–2025年独立確認データに対し、凍結された事前登録仕様（[G_Validation_Preregistration_v1.md](output/G_Validation_Preregistration_v1.md)）を**一切の仕様変更なし**で適用し、以下を検証する：
1. **品質・互換性監査**: 年度間ゾーン定義・公式球種ラベル・球速除外・`2026_train` との非重複を確認する。もし不備・検出力不足（`G-H06` で `2,135` 試合未満）があれば無理に確認へ進まず保留・停止する。
2. **主確認仮説族**: `G-H08_fwd_strict_fps`（前方拡大窓 DML＋試合Boot＋`q_bh`）および `G-H06_fwd_strict_fps`（最低 `2,135` 試合）。
3. **陰性確認族**: `G-H01` (`y_reach`, `y_re24`) が引き続き帰無であるかの確認。

## 3. 禁止事項
- `main` ブランチや指定外ブランチでの作業・無断Git操作
- `final360`（最終評価360試合）、無承認データへのアクセス
- 球速関連列の使用および球速による球種再分類
- `analytics_test2`, `research_shared` への無断書き込み、外部送信

## 4. 停止位置
- 独立確認結果を記録し、Codex 側との最終統合報告案を作成した時点で停止して研究者に報告すること。
```
