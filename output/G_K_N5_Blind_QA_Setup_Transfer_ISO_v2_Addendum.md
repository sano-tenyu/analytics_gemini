# K-N5-Blind-QA-Setup：限定搬入ISO v2（UDF＋一括実行スクリプト）追補

**作成日**: 2026-12-31  
**対象ブランチ**: `development_gemini_15`

---

## 1. v1 ISOで発生した問題と原因
- **現象**: `hdiutil makehybrid -iso -joliet` で作成した v1 ISO（`blind_qa_transfer_pkg.iso`）を Ubuntu 上でマウントしたところ、長いファイル名2件（`G_K_N5_Blind_QA_Setup_Input_Output_Contract.json`, `G_K_N5_Blind_QA_Setup_Quality_Gates.csv`）が ISO9660 31文字制限により `g_k_n5_blind_qa_setup_inp.json` 等へ短縮・小文字化され、マニフェスト照合が 14/16 件となった（2件の内容SHA-256自体は完全一致）。
- **修正方針**:
  1. 監査証跡として v1 ISO（`blind_qa_transfer_pkg.iso`, SHA-256: `e05652efb1095fd427c2d73d0dec9ab67e86c2eee46fa154e83969947032416a`）をそのまま保全。
  2. 新たに **UDF 形式（`-udf`、255文字・大文字小文字保持）** で **v2 ISO**（`blind_qa_transfer_pkg_v2.iso`）を作成し、さらに確実なファイル名保持のため `pkg.tar.gz`（PAX形式）＋ `pkg.tar.gz.sha256` ＋ 一括検証スクリプト `run.sh` を同梱。

---

## 2. 新しい v2 ISO の仕様・Git除外確認
- **保存先**: `analytics_gemini/blind_qa_transfer_pkg_v2.iso`
- **SHA-256**: `f6099c2c4f333e6add648714902678895a2e730f0035977d230f2ec231a5a753`
- **収録数**: コア16ファイル（マニフェスト照合対象 16/16件）＋ `TRANSFER_MANIFEST.csv` / `.sha256` ＋ `pkg.tar.gz` / `.sha256` ＋ `run.sh`
- **Git除外確認**: `.gitignore` に `/blind_qa_transfer_pkg.iso` および `/blind_qa_transfer_pkg_v2.iso` を登録し、`git check-ignore -v` で除外を確認済み。

---

## 3. 研究者がUbuntu VMで手入力する最小コマンド
Mac側 UTM で `blind_qa_transfer_pkg_v2.iso` へ差し替えて起動後、Ubuntu VM 内で以下のみを実行する（マウント先 `/mnt/qa-iso`、`uv` 仮想環境 `/home/tenyu/blind-qa/.venv` 使用、ネットワーク無効状態、エラー時は即停止）：

```bash
sudo umount /mnt/qa-iso 2>/dev/null || true
sudo mount -o ro /dev/sr0 /mnt/qa-iso
bash /mnt/qa-iso/run.sh
```

`run.sh` は (1) `/mnt/qa-iso` 上で `16/16` ファイル名＋SHA-256 照合、(2) `pkg.tar.gz` 検証・`/home/tenyu/blind-qa/pkg` へ展開・`chmod -R a-w`、(3) 展開後 `16/16` 再照合、(4) `vm_guest_rejection_tests.sh`（IPv4/IPv6/DNS遮断、RO書き込み拒否、共有非存在、40テスト、ダミーQA、本番モード拒否）を一括実行する。

*(注: Ubuntu実機での v2 ISO `16/16` 照合および `run.sh` 実行は研究者操作待ちのため **未実施（`NOT_RUN`）** である。)*
