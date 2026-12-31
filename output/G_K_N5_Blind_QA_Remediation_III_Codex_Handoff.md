# K-N5-Blind-QA-Remediation-III：Codex独立再監査引継ぎ書

**作成日**: 2026-12-31  
**対象ブランチ**: `development_gemini_20`（`9a89083b...`）

1. **今回の主な改修点**:
   - `src/g_blind_qa/retrosheet_cli.py`: `QA1_ALLOWED_PLAY_COLUMNS` 射影（`II02`）、未登録ZIPメンバー拒否（`II11`）、`QA-2` 全行 `p` 欠損拒否（`II03`）、`flock` 一回公開台帳（`II05`）、同時原子公開（`II08`）、`main()` 構造化 `stderr`・traceback抑止（`II09`）、`QA-2` 本番ロック強化。
   - `src/g_blind_qa/ic02a_builder.py`: `pa != 1` の `Z=None` 固定（`II10`）。
   - `src/g_blind_qa/qa_aggregator.py`: `QA-1` 専用出力キー制限（`II06`）、確率区間 `[0,1]` 値域検査（`II07`）。
2. **独立回帰テスト実測値（すべて完全合成データ）**:
   - Codex第2次追加11件（`II01`–`II11`）: **11/11 PASS**
   - Codex凍結29件: **28/29 PASS**（`M11` は `M24` 起因の旧 `opportunity_id` 参照 `AttributeError`）
   - Codex M11代替3件: **3/3 PASS**
   - Codex前回追加R 23件: **21/23 PASS**（`R22`: `main()` が `II09` 対応で非ゼロ終了コード1を返す仕様変更、`R23`: `II05` 一回公開ロックにより同一ZIP再実行が拒否されたためで、`II08` はPASS）
   - Geminiホスト全テスト: **66/66 PASS**
3. **v5候補ISO**:
   - `blind_qa_transfer_pkg_v5.iso`（SHA-256: `71dc4c4cd494aa2dc6f2d02096ac71baa5cca3e7ac3d6b7da98ad3922280c787`）、v1–v4 ISOはすべて原SHA-256のまま保全済み。
