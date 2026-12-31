# K-N5-Blind-QA-Remediation-IV：QA-1専用入力スキーマ報告書

**作成日**: 2026-12-31

1. **行射影からヘッダー段階拒否への厳格化（`III03`, `III04`）**:
   - `plays.csv` ヘッダー読取直後（行データ処理前）に `QA1_FORBIDDEN_PLAY_COLUMNS`（`p_pre`, `p_available_date`, `pa_start_date`, `u_exposure`, `u_val`, `u`）および未登録列を `FORBIDDEN_QA1_COLUMN` / `UNKNOWN_QA1_COLUMN` で拒否し、必須14列（`QA1_REQUIRED_PLAY_COLUMNS`）不足時は `READ_DENIED` で停止する。
   - `gameinfo.csv` に対しても `QA1_ALLOWED_GAMEINFO_COLUMNS` と禁止列チェックを適用し、`p_pre` 等の混入を拒否する（`III04` PASS）。
2. **全行の型・有限性検証（`III05`）**:
   - `_validate_qa1_play_row` により、先頭打席に採用されない未使用行も含め全行で `pn`, `inning`, `top_bot`, `score_v`, `score_h`, `outs_pre`, `outs_post`, `pa`, `nump` の有限整数性を検証し、`nan` / `inf` / 欠損を `READ_DENIED` で拒否する。
3. **専用搬入区画での変換手順（設計のみ・実データ変換未実施）**:
   - 生Retrosheetに `p` や追加列が混在する場合は、QA-1実行環境外の独立取込段階（またはホスト前処理区画）で `QA1_ALLOWED_PLAY_COLUMNS` / `QA1_ALLOWED_GAMEINFO_COLUMNS` のみのQA-1専用ZIPを生成し、SHA-256と用途を承認マニフェストへ紐付けてからVMへ搬入する。
