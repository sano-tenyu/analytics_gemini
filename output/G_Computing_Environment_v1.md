# G-Computing Environment: 計算環境・リソース・構築計画

- **文書ID**: `G-ENV-20261230-v1`
- **作成日時**: `2026-12-30T10:40:00+09:00`
- **版**: `v1.0`
- **調査方法**: 読み取り専用コマンドによる実機確認（パッケージのインストールや大規模学習は未実施）。

---

## 1. 実機環境の確認結果

| 項目 | 実測値・状態 | 備考 |
|---|---|---|
| **OS / ハードウェア** | macOS / **Apple M5** | Apple Silicon（MPSアクセラレーション対応世代） |
| **物理メモリ（RAM）** | **16 GB** (`17,179,869,184 bytes`) | ユニファイドメモリ。大規模バッチや巨大Transformerはメモリ圧迫に注意 |
| **ディスク空き容量** | **216 GiB** 空き（全体460 GiB中） | 十分な空き容量あり |
| **Python** | `Python 3.9.6`（システム） | `README.md` 指定の `python3 -m venv .venv` が利用可能 |
| **導入済みライブラリ** | `numpy 2.0.2`, `pandas 2.3.3`, `scipy 1.13.1`, `scikit-learn (sklearn) 1.6.1`, `matplotlib 3.9.4` | 基礎統計・線形/表形式・可視化は即利用可能（ただし `.matplotlib` キャッシュ先設定推奨） |
| **未導入ライブラリ** | `torch` (PyTorch), `lightgbm`, `xgboost`, `statsmodels` | **DL実装には専用 `.venv` 内への PyTorch 等導入が必須（研究者承認後）** |

---

## 2. 環境構築提案（G-Analysis承認後に実施）

`README.md` の方針に従い、既存Codex仮想環境を継承せず、`analytics_gemini/.venv` を新規作成し、`requirements.txt` に記録する。

- **推奨パッケージ構成**:
  - PyTorch（Apple Silicon MPS対応版 `torch`）
  - 表形式・統計ベースライン：`lightgbm`, `statsmodels`, `doubleml`（または自作直交化）
  - 潜在空間・可視化：`umap-learn`, `scikit-learn`, `matplotlib`, `seaborn`
- **モデル保存・再現性**:
  - 学習済み重み（`.pt`）とスケーラ・次元削減器（`.pkl`/`.joblib`）は `output/models/<experiment_id>/` に保存し、設定JSON・乱数シード・学習データハッシュを同梱する。

---

## 3. 計算時間・必要資源の概算（16GB RAM / Apple M5 想定）

- **データ規模（1,705試合）**: 約12〜13万完了PA（約60万実投球）。数値テンソル化すればメモリ使用量は **1〜2 GB未満** に収まる（バッチサイズ 256〜512、最大系列長 100PA で余裕をもって学習可能）。
- **学習時間の概算（Apple M5 MPS / CPU）**:
  - `MLP`（M01–M03）: 1 Fold あたり数十秒〜1分。
  - `GRU / 2〜4層軽量Causal Transformer`（隠れ次元 64〜128、約10万〜50万パラメータ）: 1 Fold × 20〜30 epoch で **約2〜5分**。
  - 5-Fold × 5シード × 主要4モデル（M04, M05, M06, M07）の全実験でも **数時間以内** でローカル完結可能。外部GPUクラウドへのデータ送信は不要（データ外部送信禁止制約とも完全に整合）。
