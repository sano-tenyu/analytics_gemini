# 次工程指示案：Setup必須修正（v3 ISO）および実VM再証跡取得

**前提**: 本工程は `K-N5-Blind-QA` 本番実行**ではなく**、判定 **B** で特定された必須修正と追加証跡を完了して判定 **A** へ引き上げるための準備工程である。

1. **コード修正（ホスト側 `development_gemini_16` 以降）**:
   - `src/g_blind_qa/retrosheet_cli.py`: 本番出力の区間幅丸め（10 / 0.05）、`exclusion_counts` 補集合抑止、原子書き込み（`os.link`）、`stdout` 生集計出力停止、契約SHA-256照合強制を実装。
   - `scripts/vm_guest_rejection_tests.sh`: `command -v curl ping` の明示確認とログ出力保存を追加。
   - 先行QA（`p_pre` 非依存の幾何学・初球・状態・5PA完全性監査）モードを明確化。
2. **v3 ISO 作成・実VM証跡取得**:
   - v1・v2 ISOを保全した上で `blind_qa_transfer_pkg_v3.iso` を作成。
   - UTMのドラッグ＆ドロップ無効化を確認し、VM内で `bash /mnt/qa-iso/run.sh | tee /home/tenyu/blind-qa/vm_audit.log` を実行して `VM01`–`VM07` 個別ログを保全。
3. **過年度データ限定搬入・Blind-QA本番実行**:
   - 上記完了・判定A到達後、研究者の明示承認を得てから実施する。
