# K-N5-Blind-QA-Setup：本番用QA処理実装・合成検証報告書（v1）

**作成日**: 2026-12-31  
**対象ブランチ**: `development_gemini_12`  
**総合判定**: **本番用QAコア処理の実装および合成検証（9件）完了。UTM・Ubuntu VM実構築および実環境拒否試験は研究者GUI/管理者操作待ちのため未実施。過年度実データ搬入・Blind-QA本番実行は未承認。**

---

## 1. 本番用QA実装モジュール一覧（`src/g_blind_qa/`）

| モジュール | 対応工程 | 主な実装内容 |
|---|---|---|
| [retrosheet_parser.py](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/src/g_blind_qa/retrosheet_parser.py) | `Setup-Production-1` | 累積投球文字列の復元、`SWING` (`SFTLMOXYQR`) / `TAKE` (`BCHIP`) / `UNKNOWN` (`KU`) / `NON_PITCH` (`AVN`) / 牽制・走者記号の厳格分離、`nump` 整合検証、打席内交代（`mid_pa_sub`）分離、球速列強制拒否 |
| [state_sequence.py](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/src/g_blind_qa/state_sequence.py) | `Setup-Production-2` | `pn` 単調増加・重複検証、アウト数（0–2 / 3）・得点連鎖・走者スロット連鎖、走塁のみ3アウト終端・延長タイブレーク走者・中断/サヨナラ試合の明示除外フラグ化 |
| [ic02a_builder.py](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/src/g_blind_qa/ic02a_builder.py) | `Setup-Production-3` | 守備側 `U = p - Z` 算出、`T04`（同一試合×守備チーム直前5完了PA平均、欠測時に6件目へ遡らない）と `T08`（直後半回 `h+1` 先頭PA初物理球）の接続、`SupportLaneRecord`（`Y` なし）と `MeasurementLaneRecord`（`U` なし）の厳格分離 |
| [qa_aggregator.py](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/src/g_blind_qa/qa_aggregator.py) | `Setup-Production-4` | 9段階漏斗集計、除外理由台帳、事前状態層別共通支持（セル>=20, IQR>=0.10, ±0.05各>=5）、Kish ESS・曝露情報等価件数 `1/Σa_i^2`（`Y` 非使用）、少数セル `<20` 抑止、許可外/禁止出力拒否 |

---

## 2. 合成テスト条件と結果（`Setup-Production-5` vs ダミー契約テスト）

| テスト種別 | 対象ファイル | 検証条件 | 結果 | 位置づけ |
|---|---|---|---|---|
| **ダミー契約・拒否テスト** | [test_g_blind_qa_setup.py](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/tests/test_g_blind_qa_setup.py) | 許可外パス、`final_360`、混在ファイル、球速列、ハッシュ改ざん、通信有効、出力抑止等 | **26/26 合格** | 契約・安全停止の検証 |
| **ダミーQA実行確認** | [run_blind_qa_dummy_check.py](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/scripts/run_blind_qa_dummy_check.py) | `BlindQAFixtureSession` 上でのダミー分割・集計・監査ログ出力 | **`DUMMY_QA_PASS`** | セッション通電確認 |
| **本番用QA合成テスト** | [test_g_blind_qa_production.py](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/tests/test_g_blind_qa_production.py) | `A/V/N`非投球、`K`不明ストライク、`nump`不一致、打席内交代、`pn`逆転/重複、走塁3アウト/延長走者/中断試合、5PA途中欠測の遡及禁止、レーン分離・支持・ESS、少数セル・禁止開示・球速拒否 | **9/9 合格** | 本番ロジックの合成検証 |
| **VM実環境拒否試験** | [vm_guest_rejection_tests.sh](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/scripts/vm_guest_rejection_tests.sh) | UTM + Ubuntu 24.04 ARM64 VM での `VM01`–`VM04`・通信遮断・RO強制 | **`NOT_RUN_VM_UNBUILT`** | 研究者VM構築待ち |

*(注: 既存5スイートを含む全テスト `unittest discover` は **56件すべて合格（1.44s前後）**。ただし、ダミー契約テストの成功と本番ロジックの合成検証、および未実施のVM実環境試験は厳密に区別する。)*

---

## 3. 品質ゲート12件（`G01`–`G12`）への本番コード対応表

| ゲートID | ゲート名 | 本番コードでの対応箇所 | 現時点の状態 |
|---|---|---|---|
| `G01` | 年間通常季試合数 | `qa_aggregator.summarize_support_blinded` (`canonical_games`) | 実装済み（合成確認済） |
| `G02` | 完了PA数・状態妥当性 | `state_sequence.reconstruct_half_innings` | 実装済み（合成確認済） |
| `G03` | 初物理球復元率（>=95%） | `retrosheet_parser.restore_pa_pitch_sequence` + `summarize_measurement_blinded` | 実装済み（合成確認済） |
| `G04` | Swing分類可能率（>=98%） | `retrosheet_parser` (`SWING`/`TAKE` vs `K`/`U`) + `summarize_measurement_blinded` | 実装済み（合成確認済） |
| `G05`–`G07` | 独立公式照合（>=200件, >=98%, Wilson>=95%） | `MeasurementLaneRecord.official_verified` 枠組みあり | **資料未整備（現状 `UNMEASURED`）** |
| `G08` | 状態一致・非合法境界除外 | `state_sequence.reconstruct_half_innings` | 実装済み（合成確認済） |
| `G09` | 半回終端・次攻撃接続 | `ic02a_builder.build_ic02a_opportunities` | 実装済み（合成確認済） |
| `G10` | 直前5PA守備履歴完全性 | `ic02a_builder`（欠測時6件目遡及禁止） | 実装済み（合成確認済） |
| `G11` | 共通支持・ESS確認 | `qa_aggregator.summarize_support_blinded` | 実装済み（合成確認済） |
| `G12` | 出力安全性・禁止開示遮断 | `qa_aggregator.validate_whitelisted_output` + `suppress_small_cell` | 実装済み（合成確認済） |
