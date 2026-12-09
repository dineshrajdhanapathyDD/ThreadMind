#!/usr/bin/env bash
# Approved Kaggle steps, one at a time:  bash wsl_kaggle_step.sh <step>
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # repository root, derived from this script's location
K="$ROOT/.venv/bin/kaggle"
P="$ROOT"
DS="dineshrajdhanapathy/threadmind-eval-inputs"
AD="dineshrajdhanapathy/threadmind-lora-adapter-v1"
KN="dineshrajdhanapathy/threadmind-eval-baseline-smoke"
case "${1:-}" in
  quota)    "$K" quota ;;
  dataset)  test -e "$P/kaggle/push/dataset/adapter" && { echo "REFUSING: adapter present"; exit 1; }
            "$K" datasets create -p "$P/kaggle/push/dataset" ;;          # no -u: private
  dversion) test -e "$P/kaggle/push/dataset/adapter" && { echo "REFUSING: adapter present"; exit 1; }
            "$K" datasets version -p "$P/kaggle/push/dataset" -m "${2:-update}" ;;
  dstatus)  "$K" datasets status "$DS"; "$K" datasets files "$DS" 2>&1 | head -20 ;;
  adcreate) "$K" datasets create -p "$P/kaggle/push/adapter" ;;          # no -u: private
  adstatus) "$K" datasets status "$AD"; "$K" datasets files "$AD" 2>&1 | head -20 ;;
  push)     "$K" kernels push -p "$P/kaggle/push/kernel" --accelerator NvidiaTeslaT4 ;;
  kstatus)  "$K" kernels status "$KN" ;;
  output)   mkdir -p "$P/reports/eval/kaggle_download"
            "$K" kernels output "$KN" -p "$P/reports/eval/kaggle_download" -o ;;
  dsver)    "$K" datasets status "$DS" --format "json(status,current_version_number)"; "$K" datasets status "$AD" --format "json(status,current_version_number)" ;;
  tmpush)   "$K" kernels push -p "$P/kaggle/push/kernel_tm" --accelerator NvidiaTeslaT4 ;;
  tmstatus) "$K" kernels status dineshrajdhanapathy/threadmind-eval-threadmind-smoke ;;
  tmoutput) mkdir -p "$P/reports/eval/kaggle_download_tm"
            "$K" kernels output dineshrajdhanapathy/threadmind-eval-threadmind-smoke -p "$P/reports/eval/kaggle_download_tm" -o ;;
  bspush)   "$K" kernels push -p "$P/kaggle/push/kernel_short" --accelerator NvidiaTeslaT4 ;;
  bsstatus) "$K" kernels status dineshrajdhanapathy/threadmind-eval-baseline-short ;;
  bsoutput) mkdir -p "$P/reports/eval/kaggle_download_bshort"
            "$K" kernels output dineshrajdhanapathy/threadmind-eval-baseline-short -p "$P/reports/eval/kaggle_download_bshort" -o ;;
  tspush)   "$K" kernels push -p "$P/kaggle/push/kernel_tm_short" --accelerator NvidiaTeslaT4 ;;
  tsstatus) "$K" kernels status dineshrajdhanapathy/threadmind-eval-threadmind-short ;;
  tsoutput) mkdir -p "$P/reports/eval/kaggle_download_tshort"
            "$K" kernels output dineshrajdhanapathy/threadmind-eval-threadmind-short -p "$P/reports/eval/kaggle_download_tshort" -o ;;
  trpush)   "$K" kernels push -p "$P/kaggle/push/kernel_trained_short" --accelerator NvidiaTeslaT4 ;;
  trstatus) "$K" kernels status dineshrajdhanapathy/threadmind-eval-trained-short ;;
  troutput) mkdir -p "$P/reports/eval/kaggle_download_trained_short"
            "$K" kernels output dineshrajdhanapathy/threadmind-eval-trained-short -p "$P/reports/eval/kaggle_download_trained_short" -o ;;
  bfpush)   "$K" kernels push -p "$P/kaggle/push/kernel_baseline_full" --accelerator NvidiaTeslaT4 ;;
  bfstatus) "$K" kernels status dineshrajdhanapathy/threadmind-eval-baseline-full ;;
  bfoutput) mkdir -p "$P/reports/eval/kaggle_download_baseline_full"
            "$K" kernels output dineshrajdhanapathy/threadmind-eval-baseline-full -p "$P/reports/eval/kaggle_download_baseline_full" -o ;;
  tfpush)   "$K" kernels push -p "$P/kaggle/push/kernel_trained_full" --accelerator NvidiaTeslaT4 ;;
  tfstatus) "$K" kernels status dineshrajdhanapathy/threadmind-eval-trained-full ;;
  tfoutput) mkdir -p "$P/reports/eval/kaggle_download_trained_full"
            "$K" kernels output dineshrajdhanapathy/threadmind-eval-trained-full -p "$P/reports/eval/kaggle_download_trained_full" -o ;;
  *) echo "unknown step"; exit 2 ;;
esac
