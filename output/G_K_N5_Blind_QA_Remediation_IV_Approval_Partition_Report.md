# K-N5-Blind-QA-Remediation-IV：承認済み母集団・入力区画固定報告

**作成日**: 2026-12-31

1. **単一FDによるハッシュ確定と承認マニフェスト照合**:
   - `_load_retrosheet_zip_rows_with_sha` が `_open_verified_regular_file`（`O_RDONLY | O_NOFOLLOW`）で読み込んだ単一バイト列から `input_sha` を直接算出し、再オープンによる差し替えを防止する。
   - `_verify_approval_binding` により、外部承認マニフェスト（`approval_manifest_path`, `expected_manifest_sha256`）に含まれる `qa_stage`, `season`, `input_sha256`, `contract_sha256`, `approval_id`, `output_spec_id` を照合し、1項目でも不一致なら `APPROVAL_BINDING_MISMATCH` で停止する。
   - 本番モードでは契約SHAと承認マニフェストの両方を必須とし、ユーザー指定の任意台帳パス上書きを `LEDGER_OVERRIDE_FORBIDDEN` で禁止する。
2. **独立管理（案A） vs 単一研究者限定運用（案B）**:
   - 技術的には契約・入力・承認マニフェストの照合まで実装可能だが、同一研究者が `sudo` 権限を持つ場合（案B）は第三者独立性の保証がない（`M03`）。案A/Bの採否は研究者判断待ちである。
