# 承認・入力区画の信頼起点仕様（Gate B 移行条件）

**作成日**: 2026-12-31

1. **コード上の強制事項**:
   - 本番モードは契約JSONの `approval.live_qa == true`、`approval.vm_built == true`、`vm_isolation_policy.network_during_qa == "disabled"`、かつ実行時 `--expected-contract-sha256` 一致が必須。
   - `O_RDONLY | O_NOFOLLOW` 単一オープンにより、検査後・読取前の差し替え（TOCTOU）およびシンボリックリンク・ハードリンク・`allowed_root` 逸脱を拒否。
   - `QA-2` 本番モードはさらに `approval.reference_model_frozen == true` かつ `approval.qa2_acl_verified == true` を必須とし、未整備のまま全面ロック。
2. **コードのみで解決できない限界（研究者・独立管理者要件）**:
   - 単一研究者がホストMacおよびVM双方の `sudo` 権限を持つため、契約JSON・公開台帳・承認SHAを実行者が書き換え得る構造的限界（`M03`）はコードだけでは防げない。
   - **必要な運用措置**: 承認済み契約JSONと `--expected-contract-sha256`、および実データ入力ディレクトリは、実行ユーザーとは別権限（またはホスト側の読取専用ISO/独立データ管理者）が管理し、QA実行アカウントに書込権限を与えないこと。
