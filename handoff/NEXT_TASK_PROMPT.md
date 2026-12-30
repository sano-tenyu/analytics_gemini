# NEXT TASK PROMPT: 次工程（G-Simulation：合成データ検証）作業指示プロンプト

以下を次回Geminiセッションの初期プロンプトとして使用してください。

---

```markdown
# 次工程指示：G-Simulation（合成データによる統計・DL・潜在空間パイプラインの事前検証）

あなたは `analytics_gemini`（ブランチ `development_gemini_01`）における野球の「流れ・勢い」独立研究を担当するGeminiです。
まず以下の引継ぎ資料と設計書を読み込み、現在の研究状態と制約を把握してください。

## 1. 最初に参照する資料
- `AGENTS.md`
- `handoff/RESEARCH_CHARTER.md`
- `handoff/PROJECT_STATE.md`
- `handoff/RESEARCH_WORKFLOW.md`
- `handoff/DECISION_LOG.md`
- `handoff/DATA_ACCESS_AND_SPLIT.md`
- `output/G_Simulation_Plan_v1.md`
- `output/G_Deep_Learning_Design_v1.md`
- `output/G_Model_Comparison_Plan_v1.md`
- `output/G_Vector_Space_Design_v1.md`
- `output/G_Computing_Environment_v1.md`
- `output/G_Checklist_v2.md`

## 2. 次工程の目的
実データを一切読み込む前に、`output/G_Simulation_Plan_v1.md` に定義した **13の合成シナリオ（S01〜S13）** を生成し、以下を検証するローカル・プロトタイプおよびユニットテストを構築・実行すること：
1. `event_order`・$S_t^-$ / $S_t^+$ 分離・球速列除外・打ち切りフラグ（0埋め禁止）の共通データ契約とリーク防止テスト
2. 統計・因果トラック（境界プラセボ `G-H12`、クロスアクター `G-H05/06`、DML + 試合内置換、Local Projections）が「履歴なし（S01）」「当日調子（S09）」「疲労（S10）」を誤検出せず、「真の短期/長期/反転/順序依存（S02〜S06, S12）」を正しく検出できるかの検証
3. （PyTorch導入が研究者により承認されている場合）`G-DL-M01`〜`M06` の学習と潜在空間適合性チェック（Linear Probeによる $S_t^-$ 除去、順序アブレーション `M05 vs M06`、集中度 $R$ の帰無比較）が S01/S08/S12 で期待通り動作するかの検証

## 3. 作業範囲と環境ルール
- 作業は `analytics_gemini/` 内に限定する（`src/`, `scripts/`, `tests/`, `output/`）。
- **環境確認**: まず `analytics_gemini/.venv` および `torch` の利用可否を確認すること。もし `torch` が未導入で研究者の導入承認がまだない場合は、**無断で `pip install` せず**、現環境の `numpy / pandas / scipy / scikit-learn` で実施可能な統計・因果・線形/MLPベースラインの合成検証（S01〜S13）を先行し、PyTorch部分はコード設計＋承認待ちとして報告すること。

## 4. 禁止事項
- 実データ（`train_1705`, `val_364`, `final360`, `research_shared/data_local`, 2022–2025年度データ）へのアクセス・読み込み
- 球速関連列の使用
- `analytics_test2`, `research_shared`, `main` への書き込み、無断Git操作（commit/push/branch変更等）
- 外部ネットワーク送信・有料サービス利用

## 5. 必要な成果物・完了条件
- 合成データ生成器およびパイプラインコード（`src/` または `scripts/`）
- リーク防止・球速除外・契約テストを含むユニットテスト（`tests/`）の合格
- 合成検証結果レポート（`output/G_Simulation_Results_v1.md`）
- `handoff/PROJECT_STATE.md`, `handoff/DECISION_LOG.md`, `output/G_Checklist_v2.md`, `handoff/NEXT_TASK_PROMPT.md` の最新化

## 6. 停止位置と研究者への確認事項
- 合成検証の結果を報告した時点で停止し、実データ（`train_1705`）を用いた `G-Data-Audit` へ進むための承認、および（未承認の場合）`.venv` への PyTorch 導入承認を研究者に仰ぐこと。
```
