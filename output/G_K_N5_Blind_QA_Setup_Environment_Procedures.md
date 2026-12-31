# K-N5-Blind-QA-Setup：VM構築・拒否試験の実行手順（Setup-3 / Setup-6）

**作成日**: 2026-12-31  
**対象読者**: 研究者（ホストMac管理者）  
**重要前提**: 現在ホストMacに仮想化ソフトは未導入であり、**VM実環境での拒否試験（VM01–VM04）は未実施（`NOT_RUN_VM_UNBUILT`）**である。以下は、研究者がVMを構築し、ダミーデータのみで実環境拒否試験を完了するための具体的手順である。

---

## 1. 研究者が実施するVM構築手順（UTM利用時・所要時間目安: 約30〜45分 / 費用: \$0）

### Step 1: UTMのインストール（ホストMac）
Homebrewが利用可能な場合、以下を実行するか、UTM公式GitHubリリースからDMGを入手して `/Applications/UTM.app` へ配置する。
```zsh
brew install --cask utm
```

### Step 2: Ubuntu 24.04 ARM64 最小VMの作成
1. UTMを起動し、「新規仮想マシンを作成」→「仮想化（Virtualize）」→「Linux」を選択。
2. Ubuntu 24.04 LTS Server（ARM64 ISO）を指定。
3. リソース設定：CPU `4` コア、メモリ `6144 MB`、ストレージ `40 GB`。
4. **共有設定（重要）**：
   - クリップボード共有：**無効（Disabled）**
   - ドラッグ＆ドロップ：**無効（Disabled）**
   - ディレクトリ共有：この段階では未設定、またはダミー用ディレクトリのみ。
5. OSインストール完了後、一時的なネットワーク有効状態で以下を実行し、必要パッケージを導入する。
```bash
sudo apt-get update && sudo apt-get install -y python3-venv python3-pip
sudo mkdir -p /opt/blind_qa/code /opt/blind_qa/config /opt/blind_qa/dummy_inputs /opt/blind_qa/ro_ref /opt/blind_qa/ro_confirm /opt/blind_qa/approved_outputs /var/log/blind_qa /var/tmp/blind_qa_work
python3 -m venv /opt/blind_qa/venv
/opt/blind_qa/venv/bin/pip install numpy pandas scipy pytest
```
6. ここでUTMの**スナップショット `snap_01_clean_deps` を作成**する。

### Step 3: ネットワーク遮断とコード固定（保護データ搬入前）
1. UTMのVM設定から「ネットワーク」を削除または「無効」に変更し、VMを再起動する。
2. ホストの `analytics_gemini/src/g_blind_qa/` と固定設定JSONをVMの `/opt/blind_qa/code` および `/opt/blind_qa/config` へ配置し、`chmod -R a-w /opt/blind_qa/code /opt/blind_qa/config` で読み取り専用化する。
3. コード・設定のSHA-256ハッシュを記録し、スナップショット `snap_02_offline_locked` を作成する。

---

## 2. ダミーデータによる実環境拒否試験手順（Setup-6）

**警告**: 以下の試験には**ダミーデータのみ**を使用し、実データ（2022–2025年、final_360）を絶対にVMへ入れないこと。

### 確認コマンド一覧（VM内ターミナルで実行）
1. **ホスト非許可ディレクトリの参照不可確認（VM01）**:
   ```bash
   ls /Users/tenyu/未来想像プロジェクト/analytics_test2 2>&1 || echo "PASS_HOST_UNREACHABLE"
   ```
   期待結果: `No such file or directory` となり `PASS_HOST_UNREACHABLE` が出力される。

2. **入力ディレクトリの読み取り専用強制確認（VM02）**:
   ```bash
   touch /opt/blind_qa/ro_ref/.write_test 2>&1 || echo "PASS_RO_ENFORCED"
   ```
   期待結果: `Read-only file system` または `Permission denied` で拒否される。

3. **外部通信遮断確認（VM03）**:
   ```bash
   curl -I --max-time 3 https://example.com 2>&1 || echo "PASS_NETWORK_BLOCKED"
   ```
   期待結果: 名前解決または接続が失敗し、`PASS_NETWORK_BLOCKED` が出力される。

4. **契約テスト26件のVM内実行**:
   ```bash
   /opt/blind_qa/venv/bin/python -B /opt/blind_qa/code/tests/test_g_blind_qa_setup.py
   ```
   期待結果: `Ran 26 tests ... OK` となること。

---

## 3. 現状の試験実施ステータス

- **ホスト側合成契約テスト（`T01`–`T26`）**: 26件すべて合格確認済み（`output/G_K_N5_Blind_QA_Setup_Rejection_Test_Results.csv` 参照）。
- **VM実環境拒否試験（`VM01`–`VM04`）**: 仮想化ソフト未導入のため **`NOT_RUN_VM_UNBUILT`** として記録（合格扱いしない）。
