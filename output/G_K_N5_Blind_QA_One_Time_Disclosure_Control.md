# 固定一回の公開制御仕様（One-Time Disclosure Control）

**作成日**: 2026-12-31

1. **実装した機構（`II05`–`II09`）**:
   - **一回限りの公開台帳**: `fcntl.flock(..., LOCK_EX)` で排他制御された `.blind_qa_release_ledger.txt` に `{year}:{qa_stage}:{mode}:{input_sha256}` を永続記録し、別ディレクトリへの再実行・並列実行による二重公開を `DUPLICATE_RELEASE_DENIED` で拒否（`II05` PASS）。
   - **同時原子公開**: `_commit_report_and_audit` が集計JSONを一時ディレクトリへ作成した後に監査ログを書き込み、成功後にのみ `os.link` で集計JSONを公開するため、監査ログ保存失敗時に集計ファイルだけが見える瞬間が存在しない（`II08` PASS）。
   - **段階別閉じたスキーマと値域**: `QA-1` 出力に `history_five`, `support_yield`, `effective_n` を含めると `OUTPUT_NOT_WHITELISTED` で拒否（`II06` PASS）、率区間が `[0, 1]` を逸脱すると `OUTPUT_SCHEMA_DENIED` で拒否（`II07` PASS）。
   - **構造化停止**: `main()` が `ContractStop` を捕捉し、`stderr` に `{"status": "DENIED", "reason": "..."}` のみ出力して終了値 `1` を返す（`II09` PASS）。
2. **管理者権限上の限界**:
   - VMの `sudo` 権限者が `.blind_qa_release_ledger.txt` を削除・初期化すれば再実行が可能となるため、本番移行時は公開台帳を独立管理者または追記専用ストレージ側で保全する必要がある。
