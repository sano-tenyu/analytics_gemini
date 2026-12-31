# K-N5-Blind-QA-Setup 最終監査報告書（Final Audit Report）

**作成日**: 2026-12-31  
**対象ブランチ**: `development_gemini_16`（`HEAD = main = 54db615752dcd968e61ef8583bd51ab91a3921c8`）  
**総合判定**: **B（Setup条件付き完了：限定QAへの移行前に追加証跡・修正・承認が必要）**

---

## 1. 判定理由（A/B/C分類）
- **専用VM・隔離基盤・合成検証は到達**: 研究者による `Baseball-Blind-QA` VM（Ubuntu Server 24.04.3 LTS ARM64、Python 3.12.16 / `uv 0.14.0`）構築、仮想NIC削除（`lo` のみ、IPv4/IPv6経路なし）、UDF形式 v2 ISO搬入、`run.sh` による VM内40/40テスト・本番モード拒否（`PRODUCTION_MODE_UNAPPROVED`）およびホスト側61/61テスト合格を確認した。
- **B判定とする具体的根拠（移行前必須修正・未確認事項）**:
  1. **本番CLIの盲検出力仕様の厳格化が未完了（`Final-Audit-4`）**: [retrosheet_cli.py](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/src/g_blind_qa/retrosheet_cli.py) が、契約JSONの区間幅丸め（`count_interval_width: 10`, `unit_interval_width: 0.05`）ではなく実数・生件数を返し、`exclusion_counts` に補集合抑止が未適用で、`main()` が結果を標準出力へそのまま出力し、本番時の契約ハッシュ照合も未組み込みである。
  2. **2022年参照期待値（`p_pre`）との接続設計が未固定（`Final-Audit-5`）**: `ic02a_builder.py` は `p_pre` 列を前提とするが、Retrosheet原CSVに `p_pre` は存在しないため、先行QA（状態・初球・分母のみ）と `p_pre` 導入後QAの段階分離が未固定である。
  3. **証跡・運用上の未確認事項**: UTMのドラッグ＆ドロップ設定が未確認（`UNCONFIRMED`）、`VM01`–`VM05` の個別出力行はスクリーンショット未視認（総合成功メッセージのみ確認）、`G05`–`G07`（独立公式照合）は `UNMEASURED` である。

---

## 2. Final-Audit-1〜8 要約
1. **成果物・引継ぎ整合性（Audit-1）**: Codex 12ゲート・15許可集計・24契約テストを継承し、ホスト側61テスト（Setup契約26 + 本番合成9 + CLI 5 + 既存21）とVM側40テスト（26 + 9 + 5）の内訳・重複なしを確認。異なる環境の件数を合算して過大評価しない。
2. **実環境隔離（Audit-2）**: `ip -br addr`（`lo` のみ）、`ip -4/-6 route`（出力なし）によりNIC削除を確認。ただし `vm_guest_rejection_tests.sh` は `curl`/`ping` コマンド存在確認を明示していないため改善要。また、単一研究者がホスト・VM双方の管理者（`sudo`）であるため独立人間管理者による厳格盲検とは異なる。
3. **本番用QAコード妥当性（Audit-3）**: `retrosheet_parser.py`、`state_sequence.py`、`ic02a_builder.py`、`qa_aggregator.py` は合成データで `A/V/N`・`K/U`・`pn`逆転・走塁3アウト・5PA遡及禁止・`U/Y`分離・Kish/曝露ESSを検証済み。ただし合成テスト合格は実Retrosheet全形式への完全互換証明ではない。
4. **盲検出力・情報漏洩（Audit-4）**: `BlindQAFixtureSession` は区間丸め・原子書き込み・補集合抑止を持つが、`retrosheet_cli.py` の本番経路には未統合（修正必須）。
5. **期待値モデル・年度分割（Audit-5）**: 案A（2022参照 2,430試合 / 2023–2025確認 7,289試合）、`IC02a`（4年度すべて独立性 `A`）を維持。`K_N5_Blind_QA_Pre_Reference_Model_Plan.md` の70/30分割・最低標本数案は未承認候補として保持。
6. **独立公式照合（Audit-6）**: MLB Stats API / Savant / 公式PBPはいずれも個別許諾未確認のため `G05`–`G07` は **`UNMEASURED`**（`PASS` と同等に扱わず、基準緩和もしない）。
7. **統計・独立性・承認（Audit-7）**: 研究者申告に基づく独立性判定（A48/B24/C0/U4）、MID 2pt候補・等価幅 ±1pt候補・検出力1pt/2pt設計は未承認のまま保全。
8. **再現性・運用（Audit-8）**: `requirements-qa-lock.txt` は `freeze` 記録でありハッシュ付きロックとは区別。今後もオフライン＋ISO＋固定スクリプト運用を維持する。
