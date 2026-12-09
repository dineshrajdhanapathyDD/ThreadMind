#!/usr/bin/env bash
# Download the private adapter dataset back to a temp dir and print SHA-256 per file (read-only check).
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # repository root, derived from this script's location
K="$ROOT/.venv/bin/kaggle"
T=$(mktemp -d)
"$K" datasets download dineshrajdhanapathy/threadmind-lora-adapter-v1 -p "$T" --unzip >/dev/null 2>&1 || "$K" datasets download dineshrajdhanapathy/threadmind-lora-adapter-v1 -p "$T" 2>&1 | tail -2
cd "$T" && for z in *.zip; do [ -f "$z" ] && unzip -q -o "$z" && rm "$z"; done
find "$T" -type f -printf '%f\n' | sort | while read -r f; do p=$(find "$T" -name "$f" -type f | head -1); echo "$(sha256sum "$p" | cut -d' ' -f1)  $f"; done
rm -rf "$T"
