# G-Visualization Design (Integrated): 3層構造に基づく最終可視化設計書

- **文書ID**: `G-VIS-INT-20261231-v1`
- **原則**: 実証されていない第2層の履歴表現を、そのまま第3層の「確認済み流れ効果」として表示しない。すべての探索的図表にデータ区画・目的・非証明注記を付す。

---

## 1. 3層可視化アーキテクチャ

| 層 | 表示対象 | 構成要素 | 表示上の必須制約 |
|---|---|---|---|
| **第1層：観測された試合展開** | 試合事実の時系列 | 得点、出塁、アウト、選手交代、攻守交代、`WE`, `RE`, `WPA`, `RE24`, `LI`, 予想外度 $U$ | 事実の記述に留め、「流れ」というラベルを貼らない。 |
| **第2層：履歴の数学的・ベクトル表現** | 履歴の幾何・軌跡 | 累積値、時間重み、正負・攻守別履歴、ノルム、コサイン類似度、PCA/UMAP、軌跡 | **`[EXPLORATORY — NOT MOMENTUM PROOF]`** を必ず明記し、第3層と視覚的に分離する。 |
| **第3層：実証的な関連・予測情報** | 調整済み統計効果 | 行動調整後関連、結果調整後関連、予測損失差、95% CI、証拠の強さ、`MDE`/判定不能区間、独立確認状況 | 非有意を「効果の不存在」と表示せず、検出力不足（`G-H12`）や未独立（`2026_train`）を明示する。 |

---

## 2. 12種可視化成果物の実装・設計状況（[G_Figure_Manifest.csv](G_Figure_Manifest.csv)）

- **作成済み（2026_train 保存済みメトリクス／表現より）**:
  1. 仮説別効果量フォレストプロット → [fig3_effect_sizes_forest.png](figures/fig3_effect_sizes_forest.png)
  2. DLモデル比較（5シード LogLoss） → [fig4_dl_model_comparison.png](figures/fig4_dl_model_comparison.png)
  3. 合成較正比較（`CR1` vs `Boot` vs `S09`） → [fig5_mc_calibration_summary.png](figures/fig5_mc_calibration_summary.png)
  4. `G-H10` Local Projections 曲線 → [fig6_gh10_local_projections.png](figures/fig6_gh10_local_projections.png)
  5. PCA・コサイン類似度分布 → [fig1_latent_pca_and_direction.png](figures/fig1_latent_pca_and_direction.png)
  6. 試合内時系列軌跡（交代・半回境界） → [fig2_game_trajectory.png](figures/fig2_game_trajectory.png)
- **設計案として保存（`K-N1` 追加列または `K-N5`/`G-Validation` 後に生成）**:
  7. 研究目的達成度・証拠対応表（CSV [K_N6_Pre_Research_Objective_Assessment.csv](K_N6_Pre_Research_Objective_Assessment.csv) として確定済、独立確認後に図化）
  8. `WPA`・`RE24`・予想外度 $U$ の3軸比較図（K-N1 `WE/LI` 正式列受領後）
  9. 同現在状態 $S_t^-$ 到達時の異展開軌跡比較（第2層記述用、確認データ解禁後）
  10. 出来事・行動・結果の波及関係図（`K-N5` / `G-Validation` で行動・結果の再現性が確定した後）
  11. 明示的履歴ベクトルとDL潜在表現の直接対比（`K-R5` で実施）
  12. 独立年度再現性・安定性比較図（`K-N5` / `G-Validation` 完了後）
