# K-N5-Blind-QA-Setup：専用VM構築・実環境拒否試験 実施状況追補（v1）

**作成日**: 2026-12-31  
**対象ブランチ**: `development_gemini_11`（`HEAD = main = 79046436b1fc2ba8f48f07142b2b99d94e6f09e8`）  
**重要ステータス**: **ホスト側スクリプト・ダミーQA・不足監査は完了。UTMおよびUbuntu VMの実構築は、管理者権限・GUI操作が必要なため研究者操作待ちで停止。**

---

## 1. UTMとUbuntu VMの構築状況
- **現状**: ホストMacに Homebrew（`brew`）および `UTM.app` が存在しない（`/Applications` に未導入）。
- **停止理由（指示準拠）**: `UTM.dmg` の `/Applications` への配置、UTM GUI上での Ubuntu Server 24.04 LTS ARM64 インストーラ対話操作、および共有・ネットワーク設定は、**管理者権限およびGUI操作を伴うため、研究者の実施待ちで停止**した。
- **用意した公式取得・検証スクリプト**: [vm_host_prepare_and_verify.zsh](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/scripts/vm_host_prepare_and_verify.zsh)（公式 `https://github.com/utmapp/UTM/releases/latest/download/UTM.dmg` と `https://cdimage.ubuntu.com/releases/24.04/release/` の ISO + `SHA256SUMS` 検証用）。

## 2. 設計・承認済みのVM構成（研究者構築対象）
- 仮想化ソフト: **UTM（無料版 / Apache 2.0）**
- ゲストOS: **Ubuntu Server 24.04 LTS ARM64**
- リソース: **4 vCPU / 6 GB RAM / 40 GB QCOW2**
- Python環境: **Python 3.12（`venv`: `/opt/blind_qa/venv`）**
- 年度分割（案A承認済み）: **2022年（参照・較正候補 2,430試合）／ 2023–2025年（独立確認候補 7,289試合）**（※案Bは歴史的・遡及的比較候補として保全、過年度データ開封は未承認）。

## 3. 導入済みソフトウェア・スクリプト（ホスト側）
- ホスト側 `.venv`: Python 3.9.6（既存47テスト稼働）
- 新規追加スクリプト（非保護ダミー・準備用のみ）:
  - [run_blind_qa_dummy_check.py](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/scripts/run_blind_qa_dummy_check.py)
  - [vm_host_prepare_and_verify.zsh](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/scripts/vm_host_prepare_and_verify.zsh)
  - [vm_guest_rejection_tests.sh](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/scripts/vm_guest_rejection_tests.sh)

## 4. ホスト・VM間のアクセス制限（設計確定・VM構築後に検証）
- VirtioFS共有は限定ディレクトリのみとし、ホスト研究ディレクトリ全体は非共有。
- 入力領域（`ro_ref`, `ro_confirm`）は `read_only` マウント、クリップボード共有・ドラッグ＆ドロップはUTM設定で無効化。

## 5. 外部通信遮断の確認状況
- **契約レベル**: `BlindQAFixtureSession` にて `network_during_qa != "disabled"` を `NETWORK_DENIED` で拒否（`test_26` 合格）。
- **OS実環境レベル（`VM03`）**: VM未構築のため **`NOT_RUN_VM_UNBUILT`**（設定確認と実通信遮断試験を明確に区別）。

## 6. 拒否試験の全結果（合成26件 vs VM実環境）
- **ホスト側合成契約テスト（`T01`–`T26`）**: **26件すべて合格**（全スイート47件も `1.368s` で合格）。
- **VM実環境拒否試験（`VM01`–`VM04` および9項目チェック）**: VM未構築のため **`NOT_RUN_VM_UNBUILT`**。ゲスト側自動検証スクリプト [vm_guest_rejection_tests.sh](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/scripts/vm_guest_rejection_tests.sh) を準備済み。

## 7. ダミーQA処理の実行結果
- `scripts/run_blind_qa_dummy_check.py` を実行し、`DUMMY_QA_PASS` を確認：
  - `support_rows`: 25、`measurement_rows`: 25、`report_rows`: 3
  - `released_metrics`: `["observed_opportunities"]`
  - `withheld_metrics`: `["swing_measurement_agreement", "support_yield"]`（少数セル・補集合抑止が正常動作）
  - `audit_log_entries`: 5（個票・効果量・p値・q値出力なし）

## 8. 本番用QA処理の準備状況
- 詳細は [G_K_N5_Blind_QA_Setup_Production_Gap_Spec_v1.md](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/output/G_K_N5_Blind_QA_Setup_Production_Gap_Spec_v1.md) 参照。
- **結論**: 実Retrosheetデータに対する `Pre-3`（初物理球・Swing分類）、`Pre-4`（状態・半回境界）、`Pre-5`（守備5PA・`T08`）、`Pre-6`（9段階分母・層別支持・ESS）の本番用処理は**未実装**。

## 9. 独立公式照合資料の所在・不足状況
- 詳細は [G_K_N5_Blind_QA_Setup_Official_Source_Audit_v1.md](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/output/G_K_N5_Blind_QA_Setup_Official_Source_Audit_v1.md) 参照。
- **結論**: 2022–2025年は Retrosheet 8 ZIP のみ取得済みで、MLB Stats API / Statcast / 公式PBPの許諾済みローカル資料は**未整備**。現状のままでは `G05`–`G07` は `UNMEASURED` となる。

## 10. 残存する隔離上の限界
- 研究者がホストおよびVMの管理者権限を保持しているため、技術的閲覧可能性を完全には排除できない（VM分離は独立した人間データ管理者による盲検化と同一ではない）。

## 11. 過年度データの限定搬入計画（承認後のみ）
- 案Aに基づき、`ro_ref`（2022年のみ）、`ro_confirm`（2023–2025年のみ）へ `final_360` および混在ファイルを除外して `ro` マウントする。

## 12. Blind-QA実行のために必要な残りの作業
1. 研究者によるUTM導入・Ubuntu 24.04 ARM64 VM構築・`vm_guest_rejection_tests.sh` 実行（`VM01`–`VM04` 合格確認）
2. 本番用QA処理（`Pre-3`〜`Pre-6`）の実装および合成Retrosheetイベント列での単体テスト合格
3. 独立公式照合資料を整備するか、`UNMEASURED` 前提で進めるかの最終確定

## 13. 研究者の次回承認事項
1. 上記手順による **UTM導入・VM構築・実環境拒否試験の完了確認**
2. **本番用QA処理（`Pre-3`〜`Pre-6`）の実装承認**（ダミーデータのみ使用）
3. （上記完了後）**過年度データの限定搬入および `K-N5-Blind-QA` 本番実行の承認**

## 14. 主要新規成果物ハッシュ（SHA-256）
- `output/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json`: `0afdeb7fd70deb4ddfa41797ff554d5f0c6a26ad1d3e24b9fc13f07796357649`
- `src/g_blind_qa/fixture_session.py`: `4039ee3d278546a6534323b88ee14c4d1e690ed54337594d5a9ed086182902aa`

## 15. Git状態と保護データ非接触の確認
- ブランチ: `development_gemini_11`（`main` 未変更・コミット/プッシュ未実行）
- 2022–2025年個票・`final_360`・球速列・`analytics_test2` 書き込み：すべて未接触。
