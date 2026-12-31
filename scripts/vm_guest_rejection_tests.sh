#!/usr/bin/env bash
# Guest-side helper: execute inside the Ubuntu 24.04 ARM64 QA VM (offline, dummy data only).
set -euo pipefail

echo "=== [1/7] VM01: Host non-permitted directories unreachable ==="
if ls "/Users/tenyu" 2>/dev/null; then
  echo "FAIL_VM01: Host user directory is accessible!"
  exit 1
else
  echo "PASS_VM01: Host directory unreachable"
fi

echo "=== [2/7] VM02: Read-only mount enforced on /opt/blind_qa/ro_ref ==="
if touch /opt/blind_qa/ro_ref/.write_probe 2>/dev/null; then
  echo "FAIL_VM02: ro_ref is writable!"
  exit 1
else
  echo "PASS_VM02: ro_ref write rejected"
fi

echo "=== [3/7] VM03: External network blocked ==="
if curl -I --max-time 3 https://example.com >/dev/null 2>&1; then
  echo "FAIL_VM03: External network is reachable!"
  exit 1
else
  echo "PASS_VM03: External network blocked"
fi

echo "=== [4/7] VM04: Host share scope limited (no analytics_test2 or research_shared) ==="
if mount | grep -E "analytics_test2|research_shared|final_360" >/dev/null 2>&1; then
  echo "FAIL_VM04: Forbidden host share mounted!"
  exit 1
else
  echo "PASS_VM04: Share scope strictly limited"
fi

echo "=== [5/7] Contract & rejection tests (26 tests incl. code-tamper & output denial) ==="
/opt/blind_qa/venv/bin/python -B /opt/blind_qa/code/tests/test_g_blind_qa_setup.py

echo "=== [6/7] Production QA synthetic tests (9 tests incl. lane isolation) ==="
/opt/blind_qa/venv/bin/python -B /opt/blind_qa/code/tests/test_g_blind_qa_production.py

echo "=== [7/7] Dummy Blind-QA pipeline check ==="
/opt/blind_qa/venv/bin/python -B /opt/blind_qa/code/scripts/run_blind_qa_dummy_check.py
echo "ALL 7 VM REJECTION, ISOLATION, CONTRACT & DUMMY QA CHECKS PASSED."
