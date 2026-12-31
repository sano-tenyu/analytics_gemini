# K-N5-Blind-QA-Setup-Remediation-II 最終報告書

**作成日**: 2026-12-31  
**対象ブランチ**: `development_gemini_18`（`HEAD = main = 7e983e27cdd8a027189ea9bd869b15eb6115f0aa`）  
**Codex再監査判定**: **C（受理）** → **第2次修正実施結果**: **ホスト合成検証完了（Gemini 66/66 PASS、Codex凍結28/29 PASS、Codex追加26/26 PASS）、`blind_qa_transfer_pkg_v4.iso` 候補生成完了（Codex再監査・実VM再検証待ち、実データ搬入・本番実行保留）**

---

## 1. 第2次修正の概要と判定
Codex独立再監査（`development_39`, 判定C）で特定された残存14件の部分解消・1件の未解消および13件の境界テスト不一致（`R01`–`R04`, `R06`–`R08`, `R12`–`R14`, `R20`, `R22`, `R23`）を受け、以下を改修した：
1. **QA-1 / QA-2 の完全分離（`R13`, `R14`）**: `blind_qa_1` は `build_qa1_structure_and_measurement` を用い、`p_pre` 読み込み・`_validate_p_pre`・`U`・`summarize_support_blinded` を一切実行しない。`blind_qa_2` は `p_pre`, `pa_start_date`, `p_available_date` の3列がなければ入口で `MISSING_AUTHENTICATED_P_PRE` として即停止し、かつ `p_available_date < pa_start_date` 必須化（`R07`/`R08` 解消）。
2. **入力・アーカイブ・TOCTOU制御（`C01`, `H07`）**: `_open_verified_regular_file`（`O_RDONLY | O_NOFOLLOW` 単一オープン）、ZIP展開総量上限（512MB）・重複メンバー禁止を追加。
3. **閉じた出力スキーマと原子的ペア保存（`C03`, `H11`, `R20`, `R22`, `R23`）**: `validate_whitelisted_output` に全指標の型・キー厳格スキーマを導入し、JSON＋監査ログの原子的ペアコミット（失敗時ロールバック）と構造化 `READ_DENIED` 停止を実装。
4. **状態・境界・支持（`R01`–`R06`, `R12`）**: 規定回空塁開始、隣接半回攻守反転、PA内部分actor欠測、アウト増のみ `Z=0` 禁止、相反フラグ保留、偶数セル中央値・浮動小数境界を修正。

## 2. 段階別準備状況（QA-1 / Reference-Model / QA-2）
- **Blind-QA-1**: 合成テスト・CLI保護・閉じたスキーマを完了。`v4` 候補ISOに収録（Codex再監査待ち、VM実機 `NOT_RUN`）。
- **Reference-Model（2022年）**: 設計仕様保全・未実装・未学習（今回禁止）。
- **Blind-QA-2**: 入口ロック（`MISSING_AUTHENTICATED_P_PRE` + `PRODUCTION_MODE_UNAPPROVED`）実装済み。2022年凍結 `p_pre` 未生成およびOS別アカウントACL未構築のため**実行不可・ロック維持**。

## 3. 研究設計の保全
主要仮説 `IC02a`、2022年参照（2,430試合）／2023–2025年確認（7,289試合）、独立性 A 48 / B 24 / C 0 / U 4、球速除外、`G05`–`G07` `UNMEASURED`、試合CR2候補、MID 2pt候補、等価幅 ±1pt候補を一切変更せず保全した。
