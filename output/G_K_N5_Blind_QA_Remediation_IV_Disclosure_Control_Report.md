# K-N5-Blind-QA-Remediation-IV：一回限りの公開制御報告

**作成日**: 2026-12-31

1. **2相予約（`PENDING` / `COMMITTED`）と固定台帳**:
   - 本番モードの台帳保存先は `/var/lib/blind_qa/release_ledger.txt`（`_FIXED_PROD_LEDGER`）に固定し、任意パス指定を `LEDGER_OVERRIDE_FORBIDDEN` で拒否する。
   - `_reserve_release_key` が `fcntl.flock(LOCK_EX)` 下で `PENDING:{year}:{qa_stage}:{mode}:{input_sha}` を `fsync` 予約してから `_commit_report_and_audit` を実行し、成功後に `_finalize_release_key(..., committed=True)` で `COMMITTED:` へ確定、失敗時は `committed=False` でクリーンロールバックする。
   - これにより並列実行・クラッシュ中断・別出力先再実行による二重公開を防止する。
2. **構造的限界**:
   - VMの `sudo` 権限者による台帳ファイル自体の削除・改変はソフトウェアだけでは防げないため、外部保全・監査ログ確認で補完する。
