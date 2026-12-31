# K-N5-Blind-QA-Remediation-IV：Codex独立再監査引継ぎ書

**作成日**: 2026-12-31  
**対象ブランチ**: `development_gemini_21`（`46deb423...`）

1. **今回の改修内容**:
   - `src/g_blind_qa/retrosheet_cli.py`: `QA-1` ヘッダー段階での `p_pre`/`U`/未知列拒否（`III03`）、`gameinfo` 厳格ヘッダー検証（`III04`）、全行 `nump` 有限整数検証（`III05`）、単一 `O_NOFOLLOW` バイト由来 `input_sha`、`_verify_approval_binding`、`_FIXED_PROD_LEDGER` と `PENDING`/`COMMITTED` 2相予約。
2. **回帰・独立テスト結果（すべて合成データ）**:
   - Codex第3次追加11件（`III01`–`III11`）: **11/11 PASS**
   - Gemini Blind-QA合成48テスト: **48/48 PASS**
   - Codex凍結29件: **27/29 PASS**（`M11`: `M24` 旧キー参照、`M28`: `III03` ヘッダー段階 `p_pre` 拒否による仕様更新）
   - Codex前回追加R+M11 26件: **24/26 PASS**（`R22`/`R23` は `III01`/`III02` で代替PASS、旧結果21/23保持）
   - Codex第2次追加11件: **9/11 PASS**（`II01`/`II02` は `III03` ヘッダー段階 `p_pre` 拒否により意図的置換）
3. **v6候補ISO**:
   - `blind_qa_transfer_pkg_v6.iso`（SHA-256: `2db29249aa417bb9cc58e74ba2ee5b3a754518fe18292ae586ba0ab250afdf00`）、`v1`–`v5` ISO完全保全。
4. **研究者決定の反映（`D-24`）**:
   - **盲検管理方式 B案**（単一研究者限定盲検・上位権限限界の明記・安全対策/品質基準の緩和禁止）、**回復率評価方式 ③**（7段階定義＋従来全体回復収率併記・結果非依存適格性・復元/分類不能の分母保持・閾値自動転用禁止・`G05`–`G07` `UNMEASURED`維持）、および **v5合成実VM試験承認** を [G_K_N5_Blind_QA_Policy_Decision_and_Stage_Recovery_Spec_v1.md](./G_K_N5_Blind_QA_Policy_Decision_and_Stage_Recovery_Spec_v1.md)、契約JSON、品質ゲートCSVへ反映済み。
