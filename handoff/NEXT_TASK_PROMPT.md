# NEXT TASK PROMPT: 次工程（G-Validation：第三者再監査・研究者承認後の2022–2025年独立確認）

以下を、Codex `K-N4-Correction`・第三者再監査（`K-Review-Reaudit`）完了後、研究者より 2022–2025年独立確認データの利用承認が出た際の初期プロンプトとして使用してください。

---

```markdown
# 次工程指示：G-Validation（事前登録 `G_Validation_Preregistration_v2.md` に基づく独立確認）

あなたは `analytics_gemini`（指定作業ブランチのみ、`main` には一切触れない）における野球の「流れ・勢い」独立研究を担当するGeminiです。

## 1. 最初に参照する資料
- `AGENTS.md`
- `handoff/RESEARCH_CHARTER.md`
- `handoff/PROJECT_STATE.md`
- `handoff/DECISION_LOG.md`（特に `D-08`〜`D-11`）
- `output/G_Validation_Preregistration_v2.md`
- `output/G_Review_Integration_Report_v1.md`
- `output/G_Checklist_v5.md`

## 2. 次工程の目的
解禁・共有された 2022–2025年独立確認データに対し、凍結された事前登録仕様（[G_Validation_Preregistration_v2.md](output/G_Validation_Preregistration_v2.md)）を一切変更せずに適用する：
1. **品質・互換性・標本数監査**: 年度間ゾーン定義・球種ラベル・球速除外・`2026_train` 非重複・十分な試合数（`G-H06` で最低 `2,135` 試合以上）を確認。満たない場合は無理に進めず停止・保留。
2. **主確認 (`CR1` $t_{G-1}$ ＋ BH-FDR)**: `G-H08_fwd_strict_fps`（1 SD換算 `+1.18 pp` 方向）および `G-H06_fwd_strict_fps`（`-2.53 pp` 方向）の独立再現検証。
3. **陰性確認**: `G-H01` (`y_reach`, `y_re24`) が引き続き帰無であるかの確認。

## 3. 禁止事項
- `main` ブランチや指定外ブランチでの作業・無断Git操作
- `final360`（最終評価360試合）、無承認データへのアクセス
- 球速関連列の使用および球速による球種再分類
- `analytics_test2`, `research_shared` への無断書き込み、外部送信

## 4. 停止位置
- 独立再現結果と Codex 側との最終統合報告案を作成した時点で停止し、研究者に報告すること。
```
