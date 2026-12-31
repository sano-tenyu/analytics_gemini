# K-N5-Blind-QA-Setup：限定コード搬入・隔離・実環境検証準備報告書（v1）

**作成日**: 2026-12-31  
**対象ブランチ**: `development_gemini_15`（基準コミット: `bb981480`）  
**対象VM**: `Baseball-Blind-QA`（ホスト名 `baseball-qa` / Ubuntu Server 24.04.3 LTS ARM64 / Python 3.12.16 / `uv 0.14.0`）

---

## 1. 依存関係の互換性確認（Setup-Transfer-1）
- **QAコードの依存要件**: `src/g_blind_qa/` 全7モジュールおよび `tests/test_g_blind_qa_*.py` は **Python 3.12 標準ライブラリのみ**（`csv`, `dataclasses`, `hashlib`, `io`, `json`, `math`, `os`, `pathlib`, `re`, `stat`, `tempfile`, `typing`, `zipfile`, `unittest`）で動作する設計であり、サードパーティ依存の破壊的変更の影響を受けない。
- **VM側導入済みパッケージとの互換性**:
  - `Python 3.12.16`：完全互換（`from __future__ import annotations` および `X | Y` 型記法に対応）。
  - `NumPy 2.6.0` / `pandas 3.1.2` / `SciPy 1.18.1` / `pytest 9.2.0`：既存QAコアはこれらに依存せず稼働可能。将来的なバッチ処理・Wilson区間算出等で用いる場合も、追加インストール不要で充足している（**Mac側 `.venv` のコピーは禁止・未実施**）。
- **不足ライブラリ**: **なし**（追加パッケージ導入不要）。再現性確保のため、VM上の `uv pip freeze > /home/tenyu/blind-qa/requirements-qa-lock.txt` による固定手順を提示する。

---

## 2. 限定搬入パッケージと読み取り専用ISO（Setup-Transfer-2 / Setup-Transfer-4）
- **保存場所（Git管理外）**:
  - ステージングディレクトリ: `analytics_gemini/blind_qa_transfer_pkg/`（`.gitignore` 登録済み）
  - **読み取り専用ISOイメージ**: `analytics_gemini/blind_qa_transfer_pkg.iso`  
    SHA-256: `e05652efb1095fd427c2d73d0dec9ab67e86c2eee46fa154e83969947032416a`
- **収録内容**: 許可リスト14ファイル（コード7本・テスト3本・スクリプト2本・設定2本）＋ 合成Retrosheet ZIP 2本（`synthetic_2022_ref.zip`, `synthetic_2023_confirm.zip`）＝ **計16ファイル**、および `TRANSFER_MANIFEST.csv` / `TRANSFER_MANIFEST.sha256`（合計18ファイル）。
- **混入防止**: リポジトリ全体のコピー/cloneは行わず、シンボリックリンク・`.git`・`.venv`・認証情報・過年度実データ・`final_360`・球速列を一切含まない。
- **搬入方式**: UTM（QEMU）の **「リムーバブルドライブ（CD/DVD ISO）」として `blind_qa_transfer_pkg.iso` を接続** する方式を採用する。ホスト研究ディレクトリ共有（VirtioFS）を一切設定しないため、VMからホスト側ディレクトリへの越境リスクを物理的に断てる。

---

## 3. Retrosheet入力CLIの実装状況（Setup-Transfer-3）
- **実装ファイル**: [retrosheet_cli.py](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/src/g_blind_qa/retrosheet_cli.py)
- **合成/本番モード分離**:
  - `--mode synthetic`: `TEST-*` プレフィックスの合成 `gid` のみ許可。実データ形式の `gid` が含まれると `ContractStop("REAL_DATA_DENIED_IN_SYNTHETIC_MODE")` で即座に停止。
  - `--mode production`: 設定JSON `approval.live_qa == true` かつ `network_during_qa == "disabled"` が満たされない限り `ContractStop("PRODUCTION_MODE_UNAPPROVED")` で強制停止する。
- **単体テスト**: [test_g_blind_qa_cli.py](file:///Users/tenyu/未来想像プロジェクト/analytics_gemini/tests/test_g_blind_qa_cli.py)（5件すべて合格）。

---

## 4. 研究者が実行する具体的手順（Mac側 / Ubuntu VM側）

### Mac側手順（ホスト）
1. UTMで `Baseball-Blind-QA` を停止し、VM設定を開く。
2. **共有設定の確認**:
   - 共有ディレクトリ（Shared Directory）：**なし（未設定を維持）**
   - クリップボード共有：**無効**
   - ドラッグ＆ドロップ：**無効**
3. **バックアップ（スナップショット / クローン）作成**:
   - UTM左ペインで `Baseball-Blind-QA` を右クリック →「複製（Clone）」またはスナップショットを作成し、`Baseball-Blind-QA-clean-deps` として保全する。
4. **ネットワーク遮断**:
   - VM設定 →「ネットワーク」→ ネットワークインターフェースを**削除**または「エミュレートされたVLAN/無効（None）」に設定する（環境構築完了後・パッケージ検証前に実施）。
5. **限定ISOの接続**:
   - VM設定 →「ドライブ」→ 新規リムーバブルドライブ（USB/CD-DVD）を追加し、`analytics_gemini/blind_qa_transfer_pkg.iso` を**読み取り専用**で選択してVMを起動する。

### Ubuntu VM側手順（`baseball-qa`）
```bash
# 1. 依存バージョン固定ファイルの保存（まだなら）
cd /home/tenyu/blind-qa
.venv/bin/python -m pip freeze > requirements-qa-lock.txt

# 2. ISOの読み取り専用マウントとパッケージ確認
sudo mkdir -p /mnt/qa_iso
sudo mount -o ro /dev/sr0 /mnt/qa_iso || sudo mount -o ro /dev/cdrom /mnt/qa_iso
mkdir -p /home/tenyu/blind-qa/pkg
cp -r /mnt/qa_iso/* /home/tenyu/blind-qa/pkg/
chmod -R a-w /home/tenyu/blind-qa/pkg

# 3. 7段階実環境拒否試験・ハッシュ照合・40テスト・本番モード拒否試験の実行
bash /home/tenyu/blind-qa/pkg/code/scripts/vm_guest_rejection_tests.sh /home/tenyu/blind-qa
```
*(注: `mount -o ro` のデバイス名が `/dev/sr0` でない場合は `lsblk` でCD-ROMデバイスを確認してください。また、`/mnt/qa_iso` 自体に対する書き込み拒否試験も `touch /mnt/qa_iso/.probe` で確認します。)*

---

## 5. 実VM拒否試験の実施状況・残存課題・隔離の限界
- **ホスト側合成テスト**: 契約26 + 本番合成9 + CLI 5 + 既存21 ＝ **全61件合格**。
- **実VM拒否試験（`VM01`–`VM07`）**: 研究者によるネットワーク遮断・ISOマウント・上記コマンド実行前のため **`NOT_RUN`**。
- **残存課題**:
  1. VM上でのネットワーク完全遮断（IPv4/IPv6/DNS）およびISO `ro` マウントの実機確認（`NOT_RUN` 解消）。
  2. 独立公式照合（`G05`–`G07`）の資料確保または `UNMEASURED` 進行の最終確定。
- **隔離の限界**: 研究者自身がホストMacと `Baseball-Blind-QA` VM双方の管理者（`sudo`）権限を保持しているため、技術的閲覧可能性を完全には排除できない（独立した人間データ管理者による盲検化とは異なる）。
