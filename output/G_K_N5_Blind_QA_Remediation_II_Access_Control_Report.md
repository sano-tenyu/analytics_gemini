# K-N5-Blind-QA-Setup-Remediation-II：承認・入力区画・権限分離監査報告

**作成日**: 2026-12-31

1. **承認・入力区画制御（`C01`, `H07`）**:
   - `_open_verified_regular_file` にて `O_RDONLY | O_NOFOLLOW` による単一オープンを実装し、検査後・オープン前の差し替え（TOCTOU）リスクを低減した。
   - `allowed_root` 逸脱・`..` トラバーサル・`st_nlink != 1`・`final_360` / `mixed`・ZIP内重複メンバー・展開後512MB超過を拒否。
   - **残存課題（部分解消）**: 契約JSONの `approval.live_qa`・`approval.vm_built` は引き続き `false`（未承認）で維持しているが、独立した第三者管理者が署名・保持する外部読取専用承認ファイルおよびOS別アカウントACLは実VM上では未構築である。
2. **UとSwingの権限分離（`C02`, `M03`）**:
   - `SupportLaneRecord` と `MeasurementLaneRecord` は共通結合キー（`opportunity_id`, `gid`）を持たず（`M24` PASS）、`Blind-QA-1` は `U` と `p_pre` に一切触れない（`R13` PASS）。
   - **残存する構造的限界**: `QA-2`（`build_ic02a_opportunities`）は依然として同一プロセス内で両レーンを生成しており、また単一研究者がホストMac・VM双方の管理者（`sudo`）権限を持つため、**完全に独立した人間データ管理者による第三者盲検ではない**。
