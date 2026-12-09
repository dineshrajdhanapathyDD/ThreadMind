#!/usr/bin/env bash
# Read-only: kernel status, quota, and the metadata templates the CLI generates (local files only).
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # repository root, derived from this script's location
export PATH="$ROOT/.venv/bin:$PATH"
echo "--- status of existing notebook"; kaggle kernels status dineshrajdhanapathy/notebook687919b76c 2>&1
echo "--- files of existing notebook"; kaggle kernels files dineshrajdhanapathy/notebook687919b76c 2>&1 | head -20
echo "--- quota"; kaggle quota --help 2>&1 | head -12; kaggle quota 2>&1 | head -20
T=$(mktemp -d)
echo "--- kernels init template (local temp dir)"; kaggle kernels init -p "$T/k" >/dev/null 2>&1 || mkdir -p "$T/k" && kaggle kernels init -p "$T/k" 2>&1 | tail -1; cat "$T/k/kernel-metadata.json" 2>/dev/null
mkdir -p "$T/d"; echo "--- datasets init template"; kaggle datasets init -p "$T/d" 2>&1 | tail -1; cat "$T/d/dataset-metadata.json" 2>/dev/null
echo "--- kernels output help (full)"; kaggle kernels output --help 2>&1 | head -6
rm -rf "$T"
