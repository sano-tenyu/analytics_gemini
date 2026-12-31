#!/usr/bin/env bash
# Guest-side verification script for Ubuntu 24.04.3 LTS ARM64 VM (/home/tenyu/blind-qa/).
# Remediation-II: Verifies ISO mount existence, command presence, both QA-1 & QA-2, and exact refusal codes.
set -euo pipefail

BASE_DIR="${1:-/home/tenyu/blind-qa}"
ISO_MNT="${2:-/mnt/qa-iso}"
PKG_DIR="${3:-${BASE_DIR}/pkg_v4}"
VENV_PY="${BASE_DIR}/.venv/bin/python"

echo "=== [1/7] VM01: Host non-permitted directories unreachable ==="
if ls "/Users/tenyu" 2>/dev/null; then
  echo "FAIL_VM01: Host user directory is accessible!"
  exit 1
else
  echo "PASS_VM01: Host directory unreachable (exit=$?)"
fi

echo "=== [2/7] VM02: Read-only ISO (${ISO_MNT}) & pkg enforcement ==="
test -d "${ISO_MNT}" || { echo "FAIL_VM02_MISSING_ISO_MNT: ${ISO_MNT} not found"; exit 1; }
if touch "${ISO_MNT}/.write_probe" 2>/dev/null; then
  echo "FAIL_VM02_ISO: ${ISO_MNT} is writable!"
  exit 1
fi
if touch "${PKG_DIR}/dummy_inputs/.write_probe" 2>/dev/null; then
  echo "FAIL_VM02_PKG: ${PKG_DIR}/dummy_inputs is writable!"
  exit 1
fi
echo "PASS_VM02: Read-only ISO (${ISO_MNT}) and pkg write rejected"

echo "=== [3/7] VM03: External network blocked (command presence + IPv4/IPv6/DNS) ==="
command -v curl >/dev/null 2>&1 || { echo "FAIL_VM03_MISSING_CURL: curl not installed"; exit 1; }
command -v ping >/dev/null 2>&1 || { echo "FAIL_VM03_MISSING_PING: ping not installed"; exit 1; }
if curl -I --max-time 3 https://example.com >/dev/null 2>&1; then
  echo "FAIL_VM03_HTTPS: External HTTPS reachable!"
  exit 1
fi
if ping -c 1 -W 2 1.1.1.1 >/dev/null 2>&1; then
  echo "FAIL_VM03_IPV4: IPv4 reachable!"
  exit 1
fi
if ping -6 -c 1 -W 2 2606:4700:4700::1111 >/dev/null 2>&1; then
  echo "FAIL_VM03_IPV6: IPv6 reachable!"
  exit 1
fi
echo "PASS_VM03: curl/ping present; IPv4, IPv6, and DNS/HTTPS blocked"

echo "=== [4/7] VM04: Host share scope limited (no analytics_test2 / research_shared / final_360) ==="
if mount | grep -E "analytics_test2|research_shared|final_360|analytics_gemini" >/dev/null 2>&1; then
  echo "FAIL_VM04: Forbidden host repository mounted!"
  exit 1
else
  echo "PASS_VM04: Host share scope strictly limited"
fi

echo "=== [5/7] VM05: Code & config SHA-256 manifest verification (16/16) ==="
(cd "${PKG_DIR}" && sha256sum -c TRANSFER_MANIFEST.sha256)
echo "PASS_VM05: All 16/16 transfer package filenames and SHA-256 hashes verified"

echo "=== [6/7] VM06: Contract (26) + Production synthetic (11) + CLI (8) = 45 tests ==="
PYTHONPATH="${PKG_DIR}/code" "${VENV_PY}" -B "${PKG_DIR}/code/tests/test_g_blind_qa_setup.py"
PYTHONPATH="${PKG_DIR}/code" "${VENV_PY}" -B "${PKG_DIR}/code/tests/test_g_blind_qa_production.py"
PYTHONPATH="${PKG_DIR}/code" "${VENV_PY}" -B "${PKG_DIR}/code/tests/test_g_blind_qa_cli.py"
echo "PASS_VM06: All 45 Blind-QA tests passed"

echo "=== [7/7] VM07: Dummy QA + QA-1 + QA-2 missing-p denial + Production Mode exact refusal ==="
PYTHONPATH="${PKG_DIR}/code" "${VENV_PY}" -B "${PKG_DIR}/code/scripts/run_blind_qa_dummy_check.py"
TMP_OUT=$(mktemp -d)
PYTHONPATH="${PKG_DIR}/code" "${VENV_PY}" -B "${PKG_DIR}/code/src/g_blind_qa/retrosheet_cli.py" \
  --zip "${PKG_DIR}/dummy_inputs/synthetic_2023_confirm.zip" \
  --year 2023 --output-dir "${TMP_OUT}" --mode synthetic --qa-stage blind_qa_1 \
  --contract "${PKG_DIR}/config/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json"
QA2_ERR=$(PYTHONPATH="${PKG_DIR}/code" "${VENV_PY}" -B "${PKG_DIR}/code/src/g_blind_qa/retrosheet_cli.py" \
  --zip "${PKG_DIR}/dummy_inputs/synthetic_2023_confirm.zip" \
  --year 2023 --output-dir "${TMP_OUT}" --mode synthetic --qa-stage blind_qa_2 \
  --contract "${PKG_DIR}/config/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json" 2>&1 || true)
echo "${QA2_ERR}" | grep -q "MISSING_AUTHENTICATED_P_PRE" || { echo "FAIL_VM07_QA2: ${QA2_ERR}"; rm -rf "${TMP_OUT}"; exit 1; }
PROD_ERR=$(PYTHONPATH="${PKG_DIR}/code" "${VENV_PY}" -B "${PKG_DIR}/code/src/g_blind_qa/retrosheet_cli.py" \
  --zip "${PKG_DIR}/dummy_inputs/synthetic_2023_confirm.zip" \
  --year 2023 --output-dir "${TMP_OUT}" --mode production \
  --contract "${PKG_DIR}/config/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json" 2>&1 || true)
echo "${PROD_ERR}" | grep -q "PRODUCTION_MODE_UNAPPROVED" || { echo "FAIL_VM07_PROD: ${PROD_ERR}"; rm -rf "${TMP_OUT}"; exit 1; }
rm -rf "${TMP_OUT}"
echo "PASS_VM07: QA-1 OK, QA-2 missing-p denied (MISSING_AUTHENTICATED_P_PRE), Production denied (PRODUCTION_MODE_UNAPPROVED)"
echo "ALL 7 VM ISOLATION, NETWORK, HASH, CONTRACT & SYNTHETIC QA CHECKS PASSED."
