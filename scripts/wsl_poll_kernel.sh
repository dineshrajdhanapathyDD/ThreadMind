#!/usr/bin/env bash
# Read-only poller: status + quota every N seconds until the kernel leaves RUNNING/QUEUED.
# Usage: wsl_poll_kernel.sh <kernel-slug> <logfile> [interval] [max_hours]
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # repository root, derived from this script's location
K="$ROOT/.venv/bin/kaggle"
KN="$1"; LOG="$2"; IV="${3:-600}"; MAXH="${4:-9}"
END=$(( $(date +%s) + MAXH*3600 ))
while :; do
  st=$("$K" kernels status "$KN" 2>&1 | tail -1)
  q=$("$K" quota 2>&1 | grep '^GPU')
  echo "$(date -u +%FT%TZ) | $st | $q" >> "$LOG"
  case "$st" in *RUNNING*|*QUEUED*) ;; *) echo "$(date -u +%FT%TZ) DONE" >> "$LOG"; exit 0;; esac
  [ "$(date +%s)" -gt "$END" ] && { echo "$(date -u +%FT%TZ) POLLER TIMEOUT" >> "$LOG"; exit 1; }
  sleep "$IV"
done
