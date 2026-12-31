# NEXT TASK PROMPT

次の工程は **Setup必須修正（v3 ISO）および実VM再証跡取得（判定 B → A 移行）** です。
詳細は [G_K_N5_Blind_QA_Setup_Final_Next_Task.md](../output/G_K_N5_Blind_QA_Setup_Final_Next_Task.md) および [G_K_N5_Blind_QA_Setup_Final_Researcher_Approval_Form.md](../output/G_K_N5_Blind_QA_Setup_Final_Researcher_Approval_Form.md) を参照してください。

**研究者の承認後に実施する作業**:
1. `retrosheet_cli.py` の盲検強化（区間幅丸め 10 / 0.05、補集合抑止、原子書き込み、`stdout` 抑制、契約SHA-256照合）および `p_pre` 前後モード分離。
2. `vm_guest_rejection_tests.sh` への `command -v curl ping` 追加と `v3` ISO 作成。
3. UTM D&D 無効化確認および VM 内 `tee` ログ（`VM01`–`VM07`）保全。
4. 上記完了・判定 A 到達後、過年度データ限定搬入および `K-N5-Blind-QA` 本番実行の承認へ進む。
