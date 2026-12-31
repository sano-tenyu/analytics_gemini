# K-N5-Blind-QA-Setup-Remediation-IV 最終報告書

**作成日**: 2026-12-31  
**対象ブランチ**: `development_gemini_21`（`HEAD = main = 46deb423691972804471442d4eb1f08584e5361e`）  
**Codex第3次再監査（`development_41`, 判定C）受理**: 独立評価 **解消6・部分解消11・未解消1**（残存 Critical 3 / High 7）を受理。  
**第4次修正結果**: **Codex第3次追加11件 `III01`–`III11` すべて 11/11 PASS、Gemini Blind-QA合成 48/48 PASS、`blind_qa_transfer_pkg_v6.iso` 候補作成完了（v1–v5 ISO完全保全）**

---

## 1. 18項目の正確集計と技術修正 vs 運用承認事項の区別
- **Codex第3次再監査時点の独立集計**: 解消 `6` / 部分解消 `11` / 未解消 `1`（Critical 3・High 7残存）。
- **今回の技術的修正（Gate B 阻害要因優先）**:
  1. `QA-1` CSVヘッダー段階での禁止列（`p_pre`, `U` 等）・未知列拒否（`III03` PASS）
  2. `QA-1` `gameinfo.csv` の厳格ヘッダー検証（`III04` PASS）
  3. 非有限 `nump` 含む全行の型・有限性検証（`III05` PASS）
  4. 単一 `O_NOFOLLOW` オープン由来の `input_sha256` 確定と `approval_manifest_path` 照合（`C01`, `H07`）
  5. `PENDING:<key>` / `COMMITTED:<key>` の2相予約付き一回公開台帳と本番固定パス強制（`C03`, `H11`）
- **コード修正のみで解消しない運用・研究者承認事項**:
  - 独立承認管理方式（案A: 第三者管理 vs 案B: 単一研究者限定盲検）、回復率分母3案の選択、実VM試験（`VM01`–`VM07`, `NOT_RUN`）、単一管理者 `sudo` 限界（`M03`）、`G05`–`G07`（`UNMEASURED`）。

## 2. Gate A〜E の現状
- **Gate A（合成実VM）**: v5/v6 にて実VM試験実施待ち（`NOT_RUN`）。
- **Gate B（QA-1実データ）**: コード上の `III03`–`III05` 等は解消。残る阻害は Codex再監査、運用A/B・回復率分母の決定、独立承認/物理区画、実VM証跡。
- **Gate C / D / E**: 設計保全・ロック維持（今回変更なし）。
