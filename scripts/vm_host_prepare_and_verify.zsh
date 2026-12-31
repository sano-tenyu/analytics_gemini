#!/usr/bin/env zsh
# Host-side helper: download official UTM.dmg and Ubuntu 24.04 LTS Server ARM64 ISO,
# verify SHA256SUMS (+ optional GPG authenticity check), and verify macOS codesign for UTM.app.
set -euo pipefail

DL_DIR="${HOME}/Downloads/blind_qa_vm_installers"
mkdir -p "${DL_DIR}"
cd "${DL_DIR}"

echo "[1/5] Downloading official UTM.dmg from GitHub Releases..."
curl -fL -o UTM.dmg "https://github.com/utmapp/UTM/releases/latest/download/UTM.dmg"
echo "UTM.dmg SHA-256: $(shasum -a 256 UTM.dmg | awk '{print $1}')"

echo "[2/5] Downloading Ubuntu 24.04 LTS Server ARM64 SHA256SUMS and GPG signature..."
curl -fL -o SHA256SUMS "https://cdimage.ubuntu.com/releases/24.04/release/SHA256SUMS"
curl -fL -o SHA256SUMS.gpg "https://cdimage.ubuntu.com/releases/24.04/release/SHA256SUMS.gpg"

if command -v gpg >/dev/null 2>&1; then
  echo "[2b] Verifying Ubuntu SHA256SUMS.gpg signature (keyserver.ubuntu.com)..."
  gpg --keyid-format long --keyserver hkp://keyserver.ubuntu.com --recv-keys 0x843938DF228D22F7B3742BC0D94AA3F0EFE21092 || true
  gpg --keyid-format long --verify SHA256SUMS.gpg SHA256SUMS
else
  echo "[2b] NOTE: gpg not installed; install GnuPG or verify SHA256SUMS.gpg before trusting ISO."
fi

ISO_NAME=$(grep -E "live-server-arm64\.iso$" SHA256SUMS | awk '{print $2}' | sed 's/^\*//' | head -n 1)
if [[ -z "${ISO_NAME}" ]]; then
  echo "ERROR: Could not find live-server-arm64.iso in SHA256SUMS"
  exit 1
fi

echo "[3/5] Downloading official ISO: ${ISO_NAME}..."
curl -fL -o "${ISO_NAME}" "https://cdimage.ubuntu.com/releases/24.04/release/${ISO_NAME}"

echo "[4/5] Verifying SHA-256 checksum of ${ISO_NAME}..."
grep "${ISO_NAME}" SHA256SUMS | shasum -a 256 -c -

echo "[5/5] Next GUI steps for researcher:"
echo "  1. Open ${DL_DIR}/UTM.dmg and drag UTM.app to /Applications."
echo "  2. Verify macOS code signature & Gatekeeper:"
echo "     codesign -dv --verbose=4 /Applications/UTM.app"
echo "     spctl --assess -vv /Applications/UTM.app"
echo "  3. Create Ubuntu 24.04 ARM64 VM (4 vCPU, 6GB RAM, 40GB disk, clipboard/D&D disabled)."
