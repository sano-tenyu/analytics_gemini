# NEXT TASK PROMPT

次工程は **`K-N5-Blind-QA`**（独立確認前の盲検品質監査本番）です。
詳細は [G_K_N5_Blind_QA_Setup_Next_Task.md](../output/G_K_N5_Blind_QA_Setup_Next_Task.md) および [G_K_N5_Blind_QA_Setup_Researcher_Approval.md](../output/G_K_N5_Blind_QA_Setup_Researcher_Approval.md) を参照してください。

**着手前ゲート（すべて研究者の完了・承認が必須）**:
1. ホストMac上にUTM + Ubuntu 24.04 ARM64 VMが構築され、`VM01`–`VM04` の実環境拒否試験に合格していること。
2. 参照年度（案A: 2022参照 / 2023–2025確認、または案B）および独立公式照合資料の有無が決定していること。
3. 「QA限定アクセス」「実データのVM搬入（`final_360` 除外）」「Blind-QA実行」が明示承認されていること。

上記が満たされるまで、2022–2025年個票へのアクセス・`K-N5-Blind-QA`・期待値モデル学習・`K-N5`・`G-Validation` を開始してはならない。
