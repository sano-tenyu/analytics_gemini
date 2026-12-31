# K-N5-Blind-QA-Setup-Remediation-III 最終報告書

**作成日**: 2026-12-31  
**対象ブランチ**: `development_gemini_20`（`HEAD = main = 9a89083bd16c5c525e4bf2de5395ddcdeffffad3`、プロンプト記載の `development_gemini_19` 後継として研究者が作成済み）  
**Codex第2次再監査判定**: **C（受理）** → **第3次修正結果**: **Codex第2次追加11件 `II01`–`II11` すべて 11/11 PASS、Gemini合成テスト 66/66 PASS、`v5` 候補ISO生成完了（v1–v4 ISO完全保全）**

---

## 1. 第3次修正の焦点（Gate B 阻害要因の優先解消）
Codex第2次独立再監査で指摘された `II02`, `II03`, `II05`–`II11` の9件すべてを解消した：
1. **QA-1 入力スキーマ分離（`II02`, `II11`）**: `QA1_ALLOWED_PLAY_COLUMNS` による列射影により、`QA-1` は `p_pre`, `U`, `p_available_date`, `pa_start_date` を解析レコードに一切保持しない。またZIP内メンバーを `{year}plays.csv`, `{year}gameinfo.csv` のみに限定し、未登録文書（`fixture_notes.txt` 等）を `UNREGISTERED_ARCHIVE_MEMBER` で拒否する。
2. **QA-2 確実なロック（`II03`, `II10`）**: 全行で `p_pre`/日付が欠損している入力を `MISSING_AUTHENTICATED_P_PRE` で停止し、非完了PA（`pa != 1`）は安打フラグがあっても `Z=None` を返す。本番 `QA-2` は `reference_model_frozen` と `qa2_acl_verified` も必須とし完全ロックを維持。
3. **固定一回の公開制御と原子的公開（`II05`–`II09`）**: `flock` 排他制御付き `.blind_qa_release_ledger.txt` による再公開拒否（`DUPLICATE_RELEASE_DENIED`）、段階別閉じたスキーマ（`QA-1` で `history_five` 等を拒否、確率区間 `[0,1]` 範囲検査）、ステージング領域経由の同時公開（監査ログ成功前に集計ファイルを見せない）、`main()` での `ContractStop` 構造化 `stderr` 出力（traceback なし、終了値 `1`）を実装した。

## 2. 限界の明記（コードのみで解決できない運用・制度課題）
- 単一研究者がホストMac・VM双方の管理者（`sudo`）権限を持つ限界（`M03`）はコードだけでは解消できない。
- 独立管理された読取専用承認ファイル・物理区画固定・OS別アカウント分離（`C01`, `C02`）および公開履歴台帳の管理者削除防止は、VM運用規律と独立管理者/外部台帳による補完が不可欠である。
