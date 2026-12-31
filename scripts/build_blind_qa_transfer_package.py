#!/usr/bin/env python3
"""Setup-Transfer-2 (v2): Build allowlisted limited transfer package + UDF ISO + run.sh.

Preserves existing blind_qa_transfer_pkg.iso as an audit artifact and writes
blind_qa_transfer_pkg_v2.iso using UDF (255-char case-sensitive filenames) plus
deterministic tar.gz & one-shot run.sh for Ubuntu VM execution.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import os
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG_DIR = ROOT / "blind_qa_transfer_pkg"
ISO_V5 = ROOT / "blind_qa_transfer_pkg_v5.iso"

ALLOWLIST: list[tuple[str, str, str]] = [
    ("src/g_blind_qa/__init__.py", "code/src/g_blind_qa/__init__.py", "Blind-QA package marker"),
    ("src/g_blind_qa/fixture_session.py", "code/src/g_blind_qa/fixture_session.py", "Contract & safety stop session"),
    ("src/g_blind_qa/retrosheet_parser.py", "code/src/g_blind_qa/retrosheet_parser.py", "Pre-3 first pitch & Swing parser"),
    ("src/g_blind_qa/state_sequence.py", "code/src/g_blind_qa/state_sequence.py", "Pre-4 state & sequence validator"),
    ("src/g_blind_qa/ic02a_builder.py", "code/src/g_blind_qa/ic02a_builder.py", "Pre-5 IC02a T04->T08 lane builder"),
    ("src/g_blind_qa/qa_aggregator.py", "code/src/g_blind_qa/qa_aggregator.py", "Pre-6 funnel, support & ESS aggregator"),
    ("src/g_blind_qa/retrosheet_cli.py", "code/src/g_blind_qa/retrosheet_cli.py", "Retrosheet ZIP CLI (synthetic-locked)"),
    ("tests/test_g_blind_qa_setup.py", "code/tests/test_g_blind_qa_setup.py", "26 contract & rejection tests"),
    ("tests/test_g_blind_qa_production.py", "code/tests/test_g_blind_qa_production.py", "9 production synthetic tests"),
    ("tests/test_g_blind_qa_cli.py", "code/tests/test_g_blind_qa_cli.py", "5 CLI synthetic & refusal tests"),
    ("scripts/run_blind_qa_dummy_check.py", "code/scripts/run_blind_qa_dummy_check.py", "Dummy session runner"),
    ("scripts/vm_guest_rejection_tests.sh", "code/scripts/vm_guest_rejection_tests.sh", "VM guest 7-step verification script"),
    ("output/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json", "config/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json", "Frozen I/O contract (live_qa=false)"),
    ("output/G_K_N5_Blind_QA_Setup_Quality_Gates.csv", "config/G_K_N5_Blind_QA_Setup_Quality_Gates.csv", "12 quality gates definition"),
]


def _write_synthetic_zip(zip_path: Path, year: int, n_games: int = 22) -> None:
    fields = [
        "gid", "pn", "inning", "top_bot", "vis_home", "batteam", "pitteam",
        "score_v", "score_h", "batter", "pitcher", "pitches", "nump", "pa",
        "single", "double", "triple", "hr", "walk", "iw", "hbp",
        "outs_pre", "outs_post", "br1_pre", "br2_pre", "br3_pre",
        "br1_post", "br2_post", "br3_post", "runs", "gametype", "pbp", "p_pre",
    ]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields)
    w.writeheader()
    for g in range(n_games):
        gid = f"TEST-G{g:04d}"
        pn = 1
        for inning in (1, 2):
            for top_bot in (0, 1):
                outs = 0
                for p in range(5):
                    is_hit = 1 if p < 2 else 0
                    outs_post = outs if is_hit else min(3, outs + 1)
                    w.writerow({
                        "gid": gid, "pn": pn, "inning": inning, "top_bot": top_bot, "vis_home": top_bot,
                        "batteam": "VIS" if top_bot == 0 else "HOM",
                        "pitteam": "HOM" if top_bot == 0 else "VIS",
                        "score_v": 0, "score_h": 0, "batter": f"b{p}", "pitcher": f"p{1-top_bot}",
                        "pitches": "SBX", "nump": 3, "pa": 1,
                        "single": is_hit, "double": 0, "triple": 0, "hr": 0, "walk": 0, "iw": 0, "hbp": 0,
                        "outs_pre": outs, "outs_post": outs_post,
                        "br1_pre": "", "br2_pre": "", "br3_pre": "",
                        "br1_post": "", "br2_post": "", "br3_post": "",
                        "runs": 0, "gametype": "regular", "pbp": "full",
                        "p_pre": 0.15 if g % 2 == 0 else 0.45,
                    })
                    pn += 1
                    outs = outs_post
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{year}plays.csv", buf.getvalue())


def _patch_contract_relpath(dst: Path) -> None:
    """Ensure copied scripts/tests resolve config inside pkg/config when run from pkg/code."""
    text = dst.read_text(encoding="utf-8")
    text = text.replace(
        'Path(__file__).resolve().parents[2] / "output" / "G_K_N5_Blind_QA_Setup_Input_Output_Contract.json"',
        'Path(__file__).resolve().parents[3] / "config" / "G_K_N5_Blind_QA_Setup_Input_Output_Contract.json"',
    )
    text = text.replace(
        'ROOT / "output" / "G_K_N5_Blind_QA_Setup_Input_Output_Contract.json"',
        'ROOT.parent / "config" / "G_K_N5_Blind_QA_Setup_Input_Output_Contract.json"',
    )
    dst.write_text(text, encoding="utf-8")


def _write_run_sh(pkg_dir: Path) -> None:
    script = """#!/usr/bin/env bash
# One-shot verifier for /mnt/qa-iso -> /home/tenyu/blind-qa/pkg_v5 (unique log, preserves v2/v3/v4).
set -euo pipefail

ISO_MNT="/mnt/qa-iso"
BASE_DIR="/home/tenyu/blind-qa"
PKG_DIR="${BASE_DIR}/pkg_v5"
RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)"
LOG_FILE="${BASE_DIR}/vm_audit_v5_${RUN_ID}.log"

{
  echo "[1/4] Verifying 16/16 filenames and SHA-256 directly on ${ISO_MNT}..."
  (cd "${ISO_MNT}" && sha256sum -c TRANSFER_MANIFEST.sha256)

  echo "[2/4] Verifying pkg.tar.gz SHA-256 and extracting to ${PKG_DIR} (preserving v2/v3)..."
  (cd "${ISO_MNT}" && sha256sum -c pkg.tar.gz.sha256)
  if [[ -d "${PKG_DIR}" ]]; then
    echo "ERROR: ${PKG_DIR} already exists; remove or archive before re-running."
    exit 1
  fi
  mkdir -p "${PKG_DIR}"
  tar -xzf "${ISO_MNT}/pkg.tar.gz" -C "${PKG_DIR}"
  chmod -R a-w "${PKG_DIR}"

  echo "[3/4] Re-verifying 16/16 SHA-256 inside ${PKG_DIR}..."
  (cd "${PKG_DIR}" && sha256sum -c TRANSFER_MANIFEST.sha256)

  echo "[4/4] Running 7-step VM isolation, network, and 45 synthetic tests..."
  bash "${PKG_DIR}/code/scripts/vm_guest_rejection_tests.sh" "${BASE_DIR}" "${ISO_MNT}" "${PKG_DIR}"
} 2>&1 | tee "${LOG_FILE}"
"""
    run_path = pkg_dir / "run.sh"
    run_path.write_text(script, encoding="utf-8")
    os.chmod(run_path, 0o755)


def main() -> int:
    if PKG_DIR.exists():
        for p in PKG_DIR.rglob("*"):
            try:
                os.chmod(p, 0o755 if p.is_dir() else 0o644)
            except OSError:
                pass
        shutil.rmtree(PKG_DIR)
    PKG_DIR.mkdir(parents=True)

    manifest_rows: list[tuple[str, int, str, str]] = []
    for src_rel, dst_rel, reason in ALLOWLIST:
        src = ROOT / src_rel
        dst = PKG_DIR / dst_rel
        if src.is_symlink():
            raise RuntimeError(f"Symlink forbidden in transfer package: {src}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if dst.suffix == ".py":
            _patch_contract_relpath(dst)
        if dst.suffix == ".sh":
            os.chmod(dst, 0o755)
        data = dst.read_bytes()
        manifest_rows.append((dst_rel, len(data), hashlib.sha256(data).hexdigest(), reason))

    dummy_dir = PKG_DIR / "dummy_inputs"
    dummy_dir.mkdir(parents=True, exist_ok=True)
    for fname, yr in [("synthetic_2022_ref.zip", 2022), ("synthetic_2023_confirm.zip", 2023)]:
        zp = dummy_dir / fname
        _write_synthetic_zip(zp, year=yr, n_games=22)
        data = zp.read_bytes()
        manifest_rows.append((f"dummy_inputs/{fname}", len(data), hashlib.sha256(data).hexdigest(), f"Synthetic Retrosheet ZIP ({yr})"))

    with (PKG_DIR / "TRANSFER_MANIFEST.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["path", "bytes", "sha256", "inclusion_reason"])
        for row in manifest_rows:
            w.writerow(row)

    with (PKG_DIR / "TRANSFER_MANIFEST.sha256").open("w", encoding="utf-8") as f:
        for path_rel, _b, sha, _r in manifest_rows:
            f.write(f"{sha}  {path_rel}\n")

    # Build byte-deterministic tar.gz (mtime=0, uid=0, gid=0)
    tar_path = PKG_DIR / "pkg.tar.gz"
    tar_items = [r[0] for r in manifest_rows] + ["TRANSFER_MANIFEST.csv", "TRANSFER_MANIFEST.sha256"]
    def _det_filter(ti: tarfile.TarInfo) -> tarfile.TarInfo:
        ti.mtime = 0
        ti.uid = 0
        ti.gid = 0
        ti.uname = "root"
        ti.gname = "root"
        return ti
    with gzip.GzipFile(tar_path, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tf:
            for rel in sorted(tar_items):
                tf.add(PKG_DIR / rel, arcname=rel, filter=_det_filter)
    tar_sha = hashlib.sha256(tar_path.read_bytes()).hexdigest()
    (PKG_DIR / "pkg.tar.gz.sha256").write_text(f"{tar_sha}  pkg.tar.gz\n", encoding="utf-8")

    _write_run_sh(PKG_DIR)

    if ISO_V5.exists():
        ISO_V5.unlink()
    subprocess.run(
        ["hdiutil", "makehybrid", "-udf", "-udf-volume-name", "BLIND_QA_V5", "-o", str(ISO_V5), str(PKG_DIR)],
        check=True,
    )
    iso_sha = hashlib.sha256(ISO_V5.read_bytes()).hexdigest()
    print(f"Built {ISO_V5} (UDF, 16 core files + run.sh + deterministic pkg.tar.gz)")
    print(f"v5 ISO SHA-256: {iso_sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
