# K-N5-Blind-QA-Setup：実VM構築・実行証跡記録（VM Execution Evidence）

**作成日**: 2026-12-31  
**記録方針**: 研究者提示の操作結果・スクリーンショットで確認できた事実と、未視認・未確認の項目を明確に分離して記録する。

---

## 1. ホスト・VM・Python環境の実測記録
- **ホスト**: Apple M5 / RAM 16GB / UTM導入・署名・公証確認済み / ISO・DMGはGit管理外 / `main` と `origin/main` 同期済み。
- **専用VM**: `Baseball-Blind-QA`（バックアップVM `Baseball-Blind-QA-clean-deps`、データ搬入先として使用しない）/ ホスト名 `baseball-qa` / QEMU ARM64 / Ubuntu Server 24.04.3 LTS / 4コア / 6GB RAM / 40GB。
- **Python環境**: `uv 0.14.0` / Python 3.12.16（`/home/tenyu/blind-qa/.venv/`）/ NumPy 2.6.0 / pandas 3.1.2 / SciPy 1.18.1 / pytest 9.2.0 / 計10件、`uv pip check` 成功、`requirements-qa-installed.txt`・`requirements-qa-lock.txt` 保存済み（ハッシュ付きロックファイルとは区別）。

---

## 2. 隔離設定・ネットワーク実測
- **仮想ネットワークカード**: 削除済み。
- **`ip -br addr`**: `lo` のみ（IPv4 `127.0.0.1/8`、IPv6 `::1/128` のみ）。
- **`ip -4 route` / `ip -6 route`**: 出力なし。
- **クリップボード共有**: 無効。
- **ディレクトリ共有モード**: なし。
- **ドラッグ＆ドロップ**: 独立した設定・試験の証跡未確認（**`UNCONFIRMED`**）。

---

## 3. ISO v1 / v2 および `run.sh` 実行結果（2026-12-31 17:12頃）
- **v1 ISO**: `blind_qa_transfer_pkg.iso`（SHA-256: `e05652efb1095fd427c2d73d0dec9ab67e86c2eee46fa154e83969947032416a`）は ISO9660 長いファイル名短縮により 14/16 一致（残り2件は個別SHA-256で内容一致を確認）。監査証跡として保全済み。
- **v2 ISO**: `blind_qa_transfer_pkg_v2.iso`（約1.2MB、UDF、SHA-256: `f6099c2c4f333e6add648714902678895a2e730f0035977d230f2ec231a5a753`）を `/mnt/qa-iso` へ `RO=1` マウント。Mac側SHA-256とGit除外は確認済み。
- **VM内スクリーンショットで確認された出力**:
  - `PASS_VM06: All 40 Blind-QA tests passed`（契約26 + 本番合成9 + CLI 5）
  - ダミーQA: `DUMMY_QA_PASS`（`support_rows: 25`, `measurement_rows: 25`, `report_rows: 3`, `audit_log_entries: 5`, `released: observed_opportunities`, `withheld: swing_measurement_agreement, support_yield`）
  - 合成ZIP CLI: `season: 2023`, `annual_games: 22`, `observed_opportunities: 88`, `state_match: 66`, `history_five: 66`, `first_pitch_recovery: 0.75`, `support_yield: 0.0`, `kish_ess: null`, `exposure_info_ess: null`, `exclusion_counts.game_end: 22`（※完全な合成データ結果であり、実データ品質・合格を示すものではない）
  - `PASS_VM07: Production mode properly refused (PRODUCTION_MODE_UNAPPROVED)`
  - `ALL 7 VM ISOLATION, NETWORK, HASH, CONTRACT & SYNTHETIC QA CHECKS PASSED.`
- **証跡上の区別**: `VM01`–`VM05` は `set -euo pipefail` 下の総合成功メッセージにより通過が推認されるが、個別ステップ行自体はスクリーンショット上で未視認のため、次回 `tee` ログ保存による証跡取得を推奨する。
