# NEXT TASK PROMPT

次の工程（`K-N5-Blind-QA` 本番実行）へ進む前に、以下の準備・承認が必要です。
詳細は [G_K_N5_Blind_QA_Setup_Production_Implementation_Report_v1.md](../output/G_K_N5_Blind_QA_Setup_Production_Implementation_Report_v1.md) を参照してください。

**着手前ゲート**:
1. 研究者がホスト側で `zsh scripts/vm_host_prepare_and_verify.zsh` を実行し、UTM（`codesign`/`spctl`確認）および Ubuntu 24.04 ARM64 VM（4コア / 6GB / 40GB / Python 3.12 venv）を構築すること。
2. VMを完全オフライン化し、VM内で `bash scripts/vm_guest_rejection_tests.sh`（7項目：実環境拒否・契約26テスト・本番合成9テスト・ダミーQA）に合格すること。
3. 実Retrosheet ZIP/CSV読み込み用エントリポイント接続の承認、および独立公式照合（`G05`–`G07`）を整備するか `UNMEASURED` として進めるかの確定。
4. 研究者による過年度データ限定搬入（2022参照 / 2023–2025確認、`final_360` 除外）および `K-N5-Blind-QA` 実行の明示承認。
