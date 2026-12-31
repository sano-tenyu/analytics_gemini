# NEXT TASK PROMPT

次の工程は **Codex再監査および研究者による v3 候補ISOの実VM再検証** です。
詳細は [G_K_N5_Blind_QA_Setup_VM_Execution_Plan_v3.md](../output/G_K_N5_Blind_QA_Setup_VM_Execution_Plan_v3.md) および [G_K_N5_Blind_QA_Setup_Remediation_Codex_Handoff.md](../output/G_K_N5_Blind_QA_Setup_Remediation_Codex_Handoff.md) を参照してください。

**Ubuntu VM 側実行コマンド（v3候補ISO接続後）**:
```bash
sudo umount /mnt/qa-iso 2>/dev/null || true
sudo mount -o ro /dev/sr0 /mnt/qa-iso
bash /mnt/qa-iso/run.sh
```
Codex再監査・`vm_audit_v3.log` 確認・UTM D&D確認が完了するまで、過年度実データの限定搬入および `K-N5-Blind-QA` 本番実行は開始しないでください。
