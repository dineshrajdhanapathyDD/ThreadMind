#!/usr/bin/env bash
# Read-only Kaggle CLI checks. Prints no credential values.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # repository root, derived from this script's location
export PATH="$ROOT/.venv/bin:$HOME/.local/bin:$PATH"
for v in "$HOME"/*/bin "$HOME"/.local/pipx/venvs/*/bin; do [ -d "$v" ] && PATH="$PATH:$v"; done
echo "distro: $(. /etc/os-release; echo "$PRETTY_NAME")"
echo "kaggle path: $(command -v kaggle || echo NOT FOUND)"
command -v kaggle >/dev/null || { echo "searching..."; ls -1 /usr/local/bin/kaggle ~/.local/bin/kaggle 2>/dev/null; exit 1; }
echo "--- version"; kaggle --version 2>&1
echo "--- credential files (names only)"; ls -1 ~/.kaggle 2>/dev/null || echo "no ~/.kaggle"
echo "--- KAGGLE_* env var names"; env | grep -o '^KAGGLE_[A-Z_]*' | sort -u
echo "--- kernels list --mine"; kaggle kernels list --mine 2>&1 | head -20
echo "--- datasets list --mine"; kaggle datasets list --mine 2>&1 | head -20
echo "--- models list --owner (skipped: needs username)"
echo "=== HELP: top level"; kaggle --help 2>&1 | head -30
for c in "datasets create" "datasets version" "datasets init" "datasets status" "kernels push" "kernels init" "kernels status" "kernels output" "kernels pull" "models create" "models instances create"; do
  echo "=== HELP: $c"; kaggle $c --help 2>&1 | head -40
done
