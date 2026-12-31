# K-N5-Blind-QA：`p_pre` 導入前後のモード分離仕様（Remediation-5）

**作成日**: 2026-12-31

| 工程モード | `--qa-stage` | 必要入力 | 許可出力 | 停止・承認条件 |
|---|---|---|---|---|
| **Blind-QA-1**（`p_pre` 非依存・測定品質監査） | `blind_qa_1` | Retrosheet 年間ZIP（`plays`, `gameinfo`）、事前契約SHA-256 | `annual_games`, `observed_opportunities`, `state_match`, `first_pitch_recovery`（すべて区間幅10 / 0.05丸め、`<20` 抑止） | `U`, `support_yield`, `ESS`, `p_pre` を一切算出・出力しない。`G05`–`G07` は未整備時 `UNMEASURED`。 |
| **Reference-Model**（2022年参照モデル） | *(今回未実装・未学習)* | 2022年参照区画のみ（日付順70%学習 / 30%較正、利用可能日管理） | 凍結モデル成果物・較正記録のみ | 確認年度（2023–2025）との重複禁止。今回実学習は一切行わない。 |
| **Blind-QA-2**（`p_pre` 結合後情報量監査） | `blind_qa_2` | 有効 `p_pre`（`p_available_date < pa_start_date`, `0<=p<=1`）結合済み入力 | `Blind-QA-1` 項目 + `history_five`, `support_yield`, `effective_n`（Kish/曝露ESS、すべて区間丸め） | 未来 `p`・非有限 `p`・未知 `Z` は5PAから除外。実データ本番モードは `live_qa=true` かつ `vm_built=true` かつ契約SHA照合必須。 |
