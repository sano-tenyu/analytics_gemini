# v4 候補ISO：VM07 個別確認用最小コマンド手順

**対象ISO**: `blind_qa_transfer_pkg_v4.iso`（SHA-256: `024fee5a10d8f260fcdb5731d4103d004364e70ae3bf575542b7bf7063efe21d`、**内容変更なし・保全済み**）  
**目的**: v4内の既存 `run.sh` とは別に、研究者が Ubuntu VM（`/home/tenyu/blind-qa/pkg_v4` 展開後）で `VM07` の **終了値・正確な拒否理由・出力なし** を確認するための最小手入力コマンドを示す。

```bash
P=/home/tenyu/blind-qa/pkg_v4; PY=/home/tenyu/blind-qa/.venv/bin/python; T=$(mktemp -d)
PYTHONPATH=$P/code $PY -B $P/code/src/g_blind_qa/retrosheet_cli.py --zip $P/dummy_inputs/synthetic_2023_confirm.zip --year 2023 --output-dir $T/qa2 --mode synthetic --qa-stage blind_qa_2 --contract $P/config/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json; echo "QA2_EXIT=$?"; ls -la $T/qa2 2>&1 || true
PYTHONPATH=$P/code $PY -B $P/code/src/g_blind_qa/retrosheet_cli.py --zip $P/dummy_inputs/synthetic_2023_confirm.zip --year 2023 --output-dir $T/prod --mode production --contract $P/config/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json; echo "PROD_EXIT=$?"; ls -la $T/prod 2>&1 || true
rm -rf $T
```

**期待観測**: `QA2_EXIT=1`（`MISSING_AUTHENTICATED_P_PRE`、`$T/qa2` 不在）、`PROD_EXIT=1`（`PRODUCTION_MODE_UNAPPROVED`、`$T/prod` 不在）。
