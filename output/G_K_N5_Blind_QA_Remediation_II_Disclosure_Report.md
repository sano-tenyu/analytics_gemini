# K-N5-Blind-QA-Setup-Remediation-II：盲検出力・情報漏洩防止報告

**作成日**: 2026-12-31

1. **閉じた許可出力スキーマ（`C03`, `R19`, `R20`）**:
   - `qa_aggregator.validate_whitelisted_output` がトップレベルだけでなく全ネスト辞書（`effective_n`, 各区間 `{"lower", "upper"}`）のキーと型を厳格検査し、未登録フィールドを `OUTPUT_SCHEMA_DENIED` で拒否（`R19`, `R20` PASS）。
2. **少数セル・区間丸め・原子的ペア保存（`H11`, `R17`, `R18`, `R21`–`R23`）**:
   - 最小試合数20未満・最小セル20未満は `None` 抑止、件数は幅10・率は幅0.05へ丸め、`stdout` への本番生集計出力を禁止。
   - `_commit_report_and_audit` により JSON と監査ログを排他原子保存し、監査ログ書込失敗時は集計JSONを `unlink` して片側残存を防止（`R23` PASS）。
   - 入力解析エラーは `ContractStop("READ_DENIED")` へ変換し、生例外・パス・値を露出しない（`R22` PASS）。
3. **残存課題**: 複数回実行や複数段階（`QA-1` と `QA-2`）を跨いだ累積公開予算・表間差分抑止の窓口横断管理は、運用審査および独立公開ゲートで補完する必要がある。
