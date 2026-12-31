# K-N5-Blind-QA-Setup：本番用QA処理の準備状況と不足仕様（追補 v1）

**作成日**: 2026-12-31  
**調査対象**: `analytics_gemini/src/g_blind_qa/fixture_session.py`, `scripts/run_blind_qa_dummy_check.py`, `analytics_test2/scripts/phase_kn1_build.py`, `phase_kn5_blind_qa_fixture.py`  
**結論**: **合成契約テスト・ダミーQA処理は完了しているが、実Retrosheetデータに対する `K-N5-Blind-QA` 本番用処理は未実装である。**

---

## 1. 実装状況の対比

| 処理コンポーネント | 現在の状態 | 既存実装の所在・不足内容 |
|---|---|---|
| 合成データ契約・安全停止（`T01`–`T26`）・ダミーQA | **実装済み・合格** | `src/g_blind_qa/fixture_session.py`, `scripts/run_blind_qa_dummy_check.py` |
| 年間試合数・完了PA・支持枠組み（旧 `K-N1` 基盤） | **Codex側に参考実装あり（要厳格化）** | `analytics_test2/scripts/phase_kn1_build.py`（`pitch_tokens`, `support_table`, `ess` を含むが、旧 `pitch_tokens` は末尾球数照合用であり初物理球順の完全保証ではないと仕様書で明記） |
| **初物理球復元・Swing分類（`Pre-3`）** | **未実装** | Retrosheet原イベントの累積投球列を一度だけ復元し、`S/F/T/L/M/O/X/Y/Q/R`（Swing）、`B/C/H/I/P`（Take）、`A/V/N`（非投球）、`K/U`（不明）を分離する本番パーサが未作成。 |
| **完了PA・前後状態・半回境界連鎖（`Pre-4`）** | **未実装** | 代打・代走・交代・走塁死・3アウト非投球終端・延長特別走者を分離しつつ、攻撃/守備チーム反転を検証する本番状態チェッカーが未作成。 |
| **`IC02a` 守備履歴5PA（`T04`）・次攻撃先頭PA（`T08`）構築（`Pre-5`）** | **未実装** | 同一試合×守備チームの終端完了PAラグ0〜4（欠測時は6件目へ遡らない）と、直後半回 `h+1` の先頭PA接続の本番処理が未作成。 |
| **盲検分母・層別支持・Kish ESS / 曝露情報等価件数（`Pre-6`）** | **未実装** | Y非参照での9段階漏斗集計、開発外側5%境界による層別支持（セル>=20、IQR>=0.10等）、Kish ESS・曝露情報等価件数 `1/Σa_i^2` 算出の本番集計器が未作成。 |

---

## 2. 本番用QA処理実装に向けた入力契約とテスト仕様

- **入力レーン分離（`G_K_N5_Blind_QA_Setup_Input_Output_Contract.json` `proposed_live_lanes` 準拠）**:
  1. `inventory` レーン（許可試合キー・日付・用途管理）
  2. `state_and_sequence` レーン（状態・境界・交代・`event_order`、未来Yなし）
  3. `pitch_measurement` レーン（初物理球・Swing判定・公式照合フラグのみ、曝露Uなし）
  4. `support_and_ess` レーン（分類可能フラグ `is_classifiable` のみ、未来Yなし）
- **追加すべき本番前ユニットテスト（合成Retrosheetイベント列を使用）**:
  1. `A/V/N`（自動ストライク/ボール/無投球）をスキップし真の初物理球を特定するテスト
  2. `K`（種類不明ストライク）を物理順確定・Swing不明として分離するテスト
  3. 守備5PAの途中に欠測がある場合に6件目へ遡らず無効化するテスト
  4. 3アウトが走塁事象のみで終了した半回を主仕様から除外するテスト
  5. 役割レーン間（`pitch_measurement` × `support_and_ess`）でUとYが絶対に結合されない契約テスト
