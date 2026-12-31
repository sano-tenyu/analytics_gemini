#!/usr/bin/env zsh
# Host-side helper: download official UTM.dmg and Ubuntu 24.04 LTS Server ARM64 ISO,
# and verify SHA256SUMS before GUI installation.
set -euo pipefail

DL_DIR="${HOME}/Downloads/blind_qa_vm_installers"
mkdir -p "${DL_DIR}"
cd "${DL_DIR}"

echo "[1/4] Downloading official UTM.dmg from GitHub Releases..."
curl -fL -o UTM.dmg "https://github.com/utmapp/UTM/releases/latest/download/UTM.dmg"

echo "[2/4] Downloading Ubuntu 24.04 LTS Server ARM64 SHA256SUMS..."
curl -fL -o SHA256SUMS "https://cdimage.ubuntu.com/releases/24.04/release/SHA256SUMS"
curl -fL -o SHA256SUMS.gpg "https://cdimage.ubuntu.com/releases/24.04/release/SHA256SUMS.gpg"

ISO_NAME=$(grep -E "live-server-arm64\.iso$" SHA256SUMS | awk '{print $2}' | sed 's/^\*//' | head -n 1)
if [[ -z "${ISO_NAME}" ]]; then
  echo "ERROR: Could not find live-server-arm64.iso in SHA256SUMS"
  exit 1
fi

echo "[3/4] Downloading official ISO: ${ISO_NAME}..."
curl -fL -o "${ISO_NAME}" "https://cdimage.ubuntu.com/releases/24.04/release/${ISO_NAME}"

echo "[4/4] Verifying SHA-256 checksum of ${ISO_NAME}..."
grep "${ISO_NAME}" SHA256SUMS | shasum -a 256 -c -

echo "OK: Installers downloaded and ISO verified in ${DL_DIR}."
echo "Next: Open UTM.dmg, drag UTM.app to /Applications, and create Ubuntu 24.04 ARM64 VM (4 vCPU, 6GB RAM, 40GB disk)."
