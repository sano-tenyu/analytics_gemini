# K-N5-Blind-QA-Setup チェックリスト

**作成日**: 2026-12-31  
**対象ブランチ**: `development_gemini_11`

## Setup完了確認項目

- [x] **Setup-1**: Codex `K-N5-Blind-QA-Pre`（12ゲート・15許可集計・24契約テスト・`IC02a`仕様）を読み取り専用で確認・継承
- [x] **Setup-1**: `IC02a` と `G-H06` / `G-H08` の非同一性を明記、142項目 vs 116行台帳差を保全
- [x] **Setup-2**: 案A（2022参照→2023–2025確認）vs 案B（2025参照→2022–2024確認）の10観点比較を完了し、案Aを第一推奨として提示
- [x] **Setup-3**: ホストMac環境（Apple M5 / 16GB RAM / 216 GiB空き / 仮想化ソフト未導入）を確認し、UTMベースVM設計を策定
- [x] **Setup-4**: VM内8論理領域・10隔離要件・管理者閲覧限界を設計
- [x] **Setup-5**: 安全なコード・契約テストのみ移管（`src/g_blind_qa/fixture_session.py`, `tests/test_g_blind_qa_setup.py`）し、26件すべて合格
- [x] **Setup-6**: ホスト側26件の合成拒否試験合格を確認、VM実環境拒否試験（`VM01`–`VM04`）は `NOT_RUN_VM_UNBUILT` として正直に記録
- [x] **Setup-7**: 12品質ゲート（復元率95%・Swing98%・公式照合200件/98%/Wilson95%）および検出力候補値（1pt/2pt, MID 2pt, ±1pt, 感度0.5/3/5pt）を維持
- [x] **Setup-8**: 許可出力15種・禁止出力11種・役割分離・少数セル抑止・突合リスク防止を設計
- [x] **Setup-9**: 研究者承認票（13項目）と手順・時間・費用・ロールバック方法を整理
- [x] **Setup-Production-1〜4**: 実Retrosheet対応の初物理球・状態連鎖・`IC02a`・分母/支持/ESS本番モジュール（`src/g_blind_qa/`）を実装
- [x] **Setup-Production-5**: 異常系を含む合成データ9テスト（`tests/test_g_blind_qa_production.py`）を作成し全合格（全56テスト合格）
- [x] **公式照合調査**: `G_K_N5_Blind_QA_Setup_Official_Source_Plan_v1.md` を作成（MLB公式PBP/Stats API/Savant比較、現状 `UNMEASURED`）
- [x] **VM支援スクリプト**: `vm_host_prepare_and_verify.zsh`（GPG/`codesign`/`spctl`検証追加）および `vm_guest_rejection_tests.sh`（7項目検証）を更新
- [x] **研究者VM構築完了**: `Baseball-Blind-QA`（Ubuntu 24.04.3 LTS ARM64, Python 3.12.16, `uv 0.14.0`）構築・基本依存導入完了
- [x] **Setup-Transfer-1〜5準備**: 依存互換確認、Retrosheet CLI（合成ロック）実装・5テスト合格、限定搬入パッケージ（16ファイル）＋読み取り専用ISO（`blind_qa_transfer_pkg.iso`）作成完了
- [ ] **研究者側未実施**: UTMでのネットワーク遮断・バックアップ作成・`blind_qa_transfer_pkg.iso` 接続、VM内での `vm_guest_rejection_tests.sh` 実行（実VM拒否試験 `NOT_RUN`）
- [ ] **承認待ち**: 実VM拒否試験合格後の、公式照合資料方針確定、過年度データ限定搬入、Blind-QA実行承認
