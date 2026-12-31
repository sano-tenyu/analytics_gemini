# K-N5-Blind-QA-Setup：限定搬入ISO v3 実行計画（Remediation-8, 10）

**作成日**: 2026-12-31  
**v3 候補ISO**: `analytics_gemini/blind_qa_transfer_pkg_v3.iso`（UDF形式、Git管理外）  
**SHA-256**: `5adeeab18b4d7cad3e4a3950b94b43dccde7b12d5f8108e2dc97a3a2d4b08b1d`  
**位置づけ**: Codex再監査完了前の**候補版（v1・v2 ISOは保全）**

---

## 1. v2 からの改善点
- 展開先を `/home/tenyu/blind-qa/pkg_v3` に分離し、既存 v2 展開先（`/home/tenyu/blind-qa/pkg`）を無断上書きしない。
- `vm_guest_rejection_tests.sh` に `command -v curl ping` の明示確認（コマンド不足と通信遮断の混同防止）および `VM01`–`VM07` 個別出力ログを追加。
- `run.sh` が `set -euo pipefail` 下で `2>&1 | tee /home/tenyu/blind-qa/vm_audit_v3.log` により個別ログを自動保全。

## 2. 研究者がUbuntu VMで実行する最小コマンド
UTMで `blind_qa_transfer_pkg_v3.iso` を読み取り専用ドライブとして接続し、ネットワーク・クリップボード・D&D無効を確認の上で実行：
```bash
sudo umount /mnt/qa-iso 2>/dev/null || true
sudo mount -o ro /dev/sr0 /mnt/qa-iso
bash /mnt/qa-iso/run.sh
```
*(UTMドラッグ＆ドロップ無効化はUTM設定画面のスクリーンショット等で別途確認すること。未確認の間は `UNCONFIRMED` を維持する。)*
