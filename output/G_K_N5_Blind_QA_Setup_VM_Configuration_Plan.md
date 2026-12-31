# K-N5-Blind-QA-Setup：専用VM構築方式の設計（Setup-3）

**作成日**: 2026-12-31  
**対象ホスト環境**: Apple M5 / 16 GB RAM / 空きディスク約 216 GiB / macOS（ホストPython 3.9.6）  
**現状**: 仮想化ソフトウェアは**未導入**（`utmctl`, `multipass`, `tart`, `docker`, `colima`, `lima`, `qemu-system-aarch64` いずれも未検出、`/Applications` にも仮想化アプリなし）。

---

## 1. 仮想化方式の選定と費用

Apple Silicon（M5）環境で、研究者の操作負担・費用・隔離性・オフライン運用・スナップショット再現性を両立する方式として、以下の2案を提示する（いずれも**無料・OSS**、新規課金なし）。

| 項目 | 第一推奨：**UTM（macOS仮想化 / QEMU・Apple Virtualization）** | 代替案：**Multipass（Canonical CLI VM）** |
|---|---|---|
| ライセンス・費用 | 無料（Apache 2.0、GitHub公式またはHomebrew `--cask utm`） | 無料（GPLv3、Homebrew `--cask multipass`） |
| GUI / 操作性 | GUIで共有フォルダ・ネットワーク・クリップボード無効化・スナップショットを視覚的に管理可能 | CLI完結（`multipass launch`, `mount`, `snapshot`）で自動化しやすいがネットワーク完全遮断はゲスト内UFW等と併用が必要 |
| ネットワーク遮断 | **VM設定画面でNIC自体を無効化（No Network）可能**（最も確実） | 起動後ゲスト内で `nmcli` / `ufw` 遮断が必要 |
| 共有・クリップボード制限 | クリップボード共有・ドラッグ&ドロップをVM設定で明示的にOFF可能 | デフォルトでクリップボード共有なし |

**推奨構成**: **UTM**（Apple Virtualization Framework または QEMU ARM64バックエンド）を採用し、QA実行時は仮想NICを物理的に切断（オフライン）した状態で運用する。

---

## 2. QA専用VMの仕様

| 構成項目 | 推奨仕様 | 理由 |
|---|---|---|
| **ゲストOS** | Ubuntu 24.04 LTS Server（ARM64、GUI不要・最小構成） | 軽量で攻撃面が小さく、`mount -o ro`・`iptables/ufw`・`systemd` ログ管理が容易 |
| **CPU割り当て** | 4 vCPU | ホスト16GB環境でホスト動作を圧迫せず、集計処理に十分 |
| **メモリ割り当て** | 6 GB（上限 8 GB） | ホスト16GBの半分以下に抑え、スワップによるホスト不安定化を防止 |
| **ストレージ** | 40 GB 仮想ディスク（QCOW2 / 動的拡張） | ホスト空き容量 216 GiB に対して十分余裕あり |
| **Python環境** | Python 3.12（`venv`: `/opt/blind_qa/venv`） | `numpy`, `pandas`, `scipy` 等を**保護データ搬入前**にオンライン状態で導入・固定し、以降オフライン化 |
| **ネットワーク** | **構築完了後・データ搬入前に完全遮断**（NIC削除/無効化 + ゲスト内全通信拒否） | 外部送信・モデル/パッケージ追加・遠隔アクセスを物理・論理の両面で遮断 |
| **ホスト共有方式** | **VirtioFSによる2ディレクトリ限定共有**（`ro_inputs` は強制Read-Only、`approved_outputs` のみWrite可） | 研究ディレクトリ全体（`analytics_gemini`, `analytics_test2`, `research_shared` 全体）の共有を禁止 |
| **スナップショット** | 1. `snap_01_clean_deps`（依存導入直後・データ搬入前）<br>2. `snap_02_offline_locked`（通信遮断・コードハッシュ固定後） | 何度でも同一のクリーン環境へロールバック可能 |
| **一時ファイル管理** | `/var/tmp/blind_qa_work`（`tmpfs` または実行終了時に `shred`/削除する専用領域） | QA完了後に中間ファイルを残存させない |

---

## 3. ログ管理と再現性

- **監査ログ**: ゲスト内 `/var/log/blind_qa/audit_YYYYMMDD_HHMMSS.jsonl` に、実行開始/終了時刻、読み込んだパス、出力したファイル、コード/設定SHA-256ハッシュ、停止理由を記録する（個票・数値詳細は記録しない）。
- **ホスト側への返却**: `approved_outputs/` に出力された**許可集計15種以内のCSV/JSON**および**安全監査ログ**のみをホストへ戻す。

*(注: 仮想化ソフトは未導入であるため、本設計書は導入前の仕様確定版である。)*
