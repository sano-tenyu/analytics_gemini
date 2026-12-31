# NEXT TASK PROMPT

次の工程へ進む前に、**研究者による v2 ISO（`blind_qa_transfer_pkg_v2.iso`）を用いた実VM 16/16照合および7段階拒否試験の実行**が必要です。
詳細は [G_K_N5_Blind_QA_Setup_Transfer_ISO_v2_Addendum.md](../output/G_K_N5_Blind_QA_Setup_Transfer_ISO_v2_Addendum.md) を参照してください。

**Ubuntu VM 側実行コマンド**:
```bash
sudo umount /mnt/qa-iso 2>/dev/null || true
sudo mount -o ro /dev/sr0 /mnt/qa-iso
bash /mnt/qa-iso/run.sh
```
合格後にのみ、公式照合方針（`G05`–`G07`）および過年度データ限定搬入・Blind-QA本番実行の承認判断へ進んでください。
