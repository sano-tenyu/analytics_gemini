# Blind-QA-1 入力スキーマ仕様（p_pre完全非保持）

**作成日**: 2026-12-31

1. **ZIPアーカイブメンバー制限（`II11`）**:
   - 許可メンバーは `{year}plays.csv`（必須）および `{year}gameinfo.csv`（任意）のみ。
   - 未登録ファイル（`.txt`, README, 別年度CSV等）、パス逸脱、シンボリックリンク、重複メンバー、展開後512MB超過は即座に `ContractStop` で拒否。
2. **QA-1 許可列（`QA1_ALLOWED_PLAY_COLUMNS`）**:
   - `gid, pn, inning, top_bot, vis_home, batteam, pitteam, score_v, score_h, batter, pitcher, pitches, nump, pa, single, double, triple, hr, walk, iw, hbp, k, sh, sf, fc, roe, xi, othout, noout, gdp, othdp, tp, outs_pre, outs_post, br1_pre, br2_pre, br3_pre, br1_post, br2_post, br3_post, runs, gametype, pbp`
   - 球速関連列（`release_speed` 等）は `reject_velocity_columns` で即拒否（`FORBIDDEN_COLUMN`）。
   - `p_pre`, `pa_start_date`, `p_available_date`, `u_exposure` 等の `p`/`U` 列は解析レコードに一切保持しない（`II02` PASS）。
3. **QA-2 との分離**:
   - `QA-2`（`--qa-stage blind_qa_2`）では `p_pre`, `pa_start_date`, `p_available_date` が必須であり、1件でも有効 `u_exposure` がなければ `MISSING_AUTHENTICATED_P_PRE` で停止（`II03` PASS）。
