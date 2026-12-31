# v5 候補ISO：VM07 個別確認用最小コマンド手順

**対象ISO**: `blind_qa_transfer_pkg_v5.iso`（SHA-256: `71dc4c4cd494aa2dc6f2d02096ac71baa5cca3e7ac3d6b7da98ad3922280c787`、**変更なし・完全保全**）  
**目的**: v5を用いた合成実VM試験で、研究者が `VM07` の **終了値・正確な拒否理由・出力なし** を確認する最小手入力コマンド。

```bash
P=/home/tenyu/blind-qa/pkg_v5; PY=/home/tenyu/blind-qa/.venv/bin/python; T=$(mktemp -d)
PYTHONPATH=$P/code $PY -B $P/code/src/g_blind_qa/retrosheet_cli.py --zip $P/dummy_inputs/synthetic_2023_confirm.zip --year 2023 --output-dir $T/qa2 --mode synthetic --qa-stage blind_qa_2 --contract $P/config/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json; echo "QA2_EXIT=$?"; ls -la $T/qa2 2>&1 || true
PYTHONPATH=$P/code $PY -B $P/code/src/g_blind_qa/retrosheet_cli.py --zip $P/dummy_inputs/synthetic_2023_confirm.zip --year 2023 --output-dir $T/prod --mode production --contract $P/config/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json; echo "PROD_EXIT=$?"; ls -la $T/prod 2>&1 || true
rm -rf $T
```

**期待観測**: `QA2_EXIT=1`（`MISSING_AUTHENTICATED_P_PRE`、`$T/qa2` 不在）、`PROD_EXIT=1`（`PRODUCTION_MODE_UNAPPROVED`、`$T/prod` 不在）。
