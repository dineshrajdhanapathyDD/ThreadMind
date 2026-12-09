#!/usr/bin/env bash
# Local-only: identify, list and extract the AutoScientist archive (archive left unchanged).
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # repository root, derived from this script's location
D="$ROOT/models/checkpoints"
A="$D/dc3d7dda-b817-4464-b462-9a21514cf09d.tgz"
OUT="$D/dc3d7dda-b817-4464-b462-9a21514cf09d"
echo "file type: $(file -b "$A" 2>/dev/null || echo 'file(1) not installed')"
echo "sha256: $(sha256sum "$A" | cut -d' ' -f1)"
command -v zstd >/dev/null && echo "zstd: $(zstd --version)" || echo "zstd: NOT INSTALLED"
echo "--- listing"
tar --zstd -tvf "$A" 2>&1 | head -60
echo "--- extract"
mkdir -p "$OUT" && tar --zstd -xf "$A" -C "$OUT" 2>&1 && echo "extracted to $OUT"
echo "--- sha256 after extract (must be unchanged): $(sha256sum "$A" | cut -d' ' -f1)"
