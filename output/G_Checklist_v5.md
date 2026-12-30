# G-Checklist v5: G-Review-Integration 完了版チェックリスト

- **文書ID**: `G-CHK-20261231-v5`
- **作成日時**: `2026-12-31T00:32:00+09:00`
- **版**: `v5.0`（`v1`〜`v4` は保全）

---

## 1. 絶対制約・ガバナンス
- [x] 球速（`release_speed` 等）の全面除外・球速再分類禁止
- [x] `final360`・`val_364` 個票・2022–2025未承認データへの非接触
- [x] 作業ブランチ（`development_gemini_08`）のみでの作業・`main` 保全・無断Git操作なし
- [x] 既存成果物（`v1`〜`v4`）の保全・2026年データでの追加有意差探索なし

## 2. G-Review-Integration (1〜7) 監査チェック
- [x] **Integration-1 (内部監査)**: `G-Correction-Final` の全JSON・スクリプト・分母整合を確認した。
- [x] **Integration-2 (Codex照合)**: `K-N4-Correction` との結果・行動変化の方向性を照合し、非独立性を明記した。
- [x] **Integration-3 (効果量単位統一)**: `G-H08` (`+0.0351`) を 1 SD (`+1.18 pp`)・IQR (`+1.88 pp`) へ換算した。
- [x] **Integration-4 (残課題・CR1較正)**: `CR1` $t_{G-1}$ で `S01` FPR `4.35%`（Wilson上限 `5.33% <= 7.0%`）を確認し、`S09` (A2) 限界・必要試合数の参考下限性を明記した。
- [x] **Integration-5 (DL探索的可視化)**: `fig1`〜`fig3` を生成し、探索的表現分析（流れ証明ではない）として明記した。
- [x] **Integration-6 (事前登録v2)**: [G_Validation_Preregistration_v2.md](G_Validation_Preregistration_v2.md) を策定した。
- [x] **Integration-7 (引継ぎ)**: [G_Handoff_Submission_20261231_v4.md](G_Handoff_Submission_20261231_v4.md) および `handoff/` を更新した。
