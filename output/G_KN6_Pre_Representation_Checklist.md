# G_KN6_Pre & G-Representation-Review 品質チェックリスト

- **文書ID**: `G-KN6P-CHK-20261231-v1`

- [x] **作業ブランチ遵守**: `development_gemini_10` のみで作業し、`main`・他ブランチ・`analytics_test2`・`research_shared` への変更なし。
- [x] **無断Git操作なし**: `git add/commit/push/pull/fetch/merge/rebase/reset/stash/clean` 未使用。
- [x] **既存成果物保全**: `v1`〜`v5` 等既存ファイルの上書き・削除なし。
- [x] **データ保護**: 2022–2025年確認データ、`final360`、`val_364` 個票へのアクセスなし。
- [x] **球速除外**: 球速列・球速由来特徴量の使用なし。
- [x] **新規学習・検定なし**: 本工程で新たな実データモデル学習・仮説検定・ハイパラ探索を行わず、保存済みJSONと既存開発成果のみを統合・可視化。
- [x] **重複・独立性区別**: 同一2026年試合比較を独立再現と数えず、効果量を合算しない（`Q24`, `Q26` 遵守）。
- [x] **4成果区別**: 「数学的表現」「予測情報」「統計的関連」「持続的流れの実証」を厳格に分離。
- [x] **図表注記**: `fig1`〜`fig6` すべてについてデータ区画・目的・非証明注記を [G_Figure_Manifest.csv](G_Figure_Manifest.csv) に記録。
