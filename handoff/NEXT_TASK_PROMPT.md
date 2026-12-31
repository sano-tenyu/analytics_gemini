# NEXT TASK PROMPT

次の工程へ進む前に、**研究者によるUTM導入・Ubuntu 24.04 ARM64 VM構築・実環境拒否試験**が必要です。
詳細は [G_K_N5_Blind_QA_Setup_VM_Build_Addendum_v1.md](../output/G_K_N5_Blind_QA_Setup_VM_Build_Addendum_v1.md) を参照してください。

**次工程への着手前ゲート**:
1. 研究者がホスト側で `scripts/vm_host_prepare_and_verify.zsh` を実行し、UTM導入および Ubuntu 24.04 ARM64 VM（4コア / 6GB / 40GB / Python 3.12 venv）を構築すること。
2. VMのネットワーク・クリップボード・D&Dを無効化し、VM内で `scripts/vm_guest_rejection_tests.sh`（`VM01`–`VM04` + 26契約テスト + ダミーQA）を合格させること。
3. 本番用QA処理（`Pre-3`〜`Pre-6`：合成Retrosheetデータでの単体テストまで）の実装承認、および `G05`–`G07`（独立公式照合資料整備 vs `UNMEASURED` 進行）の方針決定を行うこと。

上記と研究者の限定搬入・Blind-QA実行承認が完了するまで、2022–2025年実データの搬入・閲覧・学習・検定は禁止です。
