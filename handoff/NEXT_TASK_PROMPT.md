# NEXT TASK PROMPT: 次工程（G-Statistical-Analysis & G-DL-Analysis on `2026_train`）作業指示プロンプト

以下を次回Geminiセッションの初期プロンプトとして使用してください。

---

```markdown
# 次工程指示：G-Statistical-Analysis & G-DL-Analysis（`2026_train` での実証検証）

あなたは `analytics_gemini`（指定作業ブランチ `development_gemini_03` 以降、`main` には一切触れない）における野球の「流れ・勢い」独立研究を担当するGeminiです。

## 1. 最初に参照する資料
- `AGENTS.md`
- `handoff/RESEARCH_CHARTER.md`
- `handoff/PROJECT_STATE.md`
- `handoff/DECISION_LOG.md`（特に `D-02`, `D-03`, `D-06`, `D-07`）
- `output/G_Data_Audit_Report_v1.md`
- `output/G_Simulation_Results_v1.md`
- `output/G_Analysis_Design_v2.md`
- `output/G_Model_Comparison_Plan_v1.md`
- `output/G_Vector_Space_Design_v1.md`
- `output/G_Checklist_v2.md`

## 2. 次工程の目的
監査合格済みの `research_shared/data_local/2026_train/`（1,705試合・502,345投球）を用い、以下を実施すること：
1. **前方特徴量基盤の構築**: `2026_train` の序盤参照期間（例：最初の328試合）を固定参照として `RE_pre`・経験的 `LI_pre`・ローリング事前能力 $X_t$（試合日以前のみ）を構築し、以降の `1,377` 試合（または時系列分割）を解析対象とする（リーク完全遮断）。`pitcher_change_mid_pa`（35件）と座標欠測（1,891行）は0埋めせず明示除外する。
2. **統計・因果トラック（`G-H01, H02, H05, H06, H08, H09, H12`）の実証**:
   - **最優先**: `G-H12`（投球判定境界 40,817球における共変量バランス確認後の `ball` vs `called_strike` 後続行動・結果比較）、`G-H05`（`table_01` 投手交代境界波及）、`G-H06`（攻守交代を跨ぐ半回波及）。
   - `G-H01` / `G-H02` / `G-H08` / `G-H09`: DML + 試合内置換検定、行動 $A$（初球Swing・Zone率・球種選択）と結果 $Y$ の分離。
3. **DL・潜在ベクトルトラック（`G-DL-M00〜M06`, `G-H13`, `G-H14`）の実証**:
   - `M00` (HistGB), `M02` (収束させた S+X MLP), `M05` (GRU / Causal Transformer), `M06` (順序シャッフル対照) を同一 `game_pk` GroupKFold で比較（最低5シード）。
   - `D-07` ルールに従い、潜在ベクトルの Linear Probe ($S_t^-$ 除去) と、**`M06` 帰無群との $R$ 差分および未来残差への寄与**を検証する。

## 3. 禁止事項
- `main` ブランチや指定外の他ブランチでの作業・無断Git操作
- `final360`、`val_364` 個票、無承認の2022–2025年度へのアクセス
- 球速関連列の使用および球速による球種再分類
- `analytics_test2`, `research_shared` への書き込み、外部送信

## 4. 必要な成果物・完了条件
- 解析スクリプト（`src/`, `scripts/`）とリーク・契約テスト（`tests/`）の合格
- 統計・DL実証結果レポート（`output/G_Empirical_Results_2026train_v1.md`：正・負・微小差・判定不能を対称に記録）
- `handoff/PROJECT_STATE.md`, `handoff/DECISION_LOG.md`, `output/G_Checklist_v2.md`, `handoff/NEXT_TASK_PROMPT.md` の最新化

## 5. 停止位置
- `2026_train` での実証結果を報告し、独立確認（2022–2025年候補のK-N1整備・承認）または可視化（`G-Visualization`）へ進む判断を研究者に提示した時点で停止する。
```
