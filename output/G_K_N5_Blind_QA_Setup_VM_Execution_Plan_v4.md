# K-N5-Blind-QA-Setup：限定搬入ISO v4 候補実行計画

**作成日**: 2026-12-31  
**v4 候補ISO**: `analytics_gemini/blind_qa_transfer_pkg_v4.iso`（UDF形式、Git管理外、v1/v2/v3 ISOは保全）  
**SHA-256**: `024fee5a10d8f260fcdb5731d4103d004364e70ae3bf575542b7bf7063efe21d`  
**位置づけ**: Codex独立再監査完了前の**候補版**（実VM操作は未実施・承認待ち）

---

## 1. v3 からの改善点
- 展開先を `/home/tenyu/blind-qa/pkg_v4` とし、既存展開先がある場合は安全停止（v2/v3を無断上書きしない）。
- ログを `vm_audit_v4_<UTC_TIMESTAMP>.log` として一意保存。
- `pkg.tar.gz` を `mtime=0`, `uid=0`, `gid=0` の決定論的PAX+gzip形式で生成。
- `vm_guest_rejection_tests.sh` にて `/mnt/qa-iso` 存在必須化、`QA-1` 成功＋`QA-2` 欠損`p_pre`拒否（`MISSING_AUTHENTICATED_P_PRE`）＋本番モード拒否（`PRODUCTION_MODE_UNAPPROVED`）を個別検証（45テスト）。

## 2. 研究者が（Codex再監査・承認後に）Ubuntu VMで実行する最小コマンド
```bash
sudo umount /mnt/qa-iso 2>/dev/null || true
sudo mount -o ro /dev/sr0 /mnt/qa-iso
bash /mnt/qa-iso/run.sh
```
*(現時点では実VM操作は未実施 `NOT_RUN`。)*
