#!/bin/bash
set -euo pipefail

RUN_DIR=$(cd "$(dirname "$0")" && pwd)
EXAMPLE_DIR=$(cd "$RUN_DIR/../.." && pwd)
OUT=${OUT:-"$RUN_DIR/results"}

RADIX=64 \
P=4 \
A=8 \
H=4 \
ALLOW_OPTICAL_BUDGET_FAILURE=1 \
SKIP_RADIX_SWEEP=1 \
OUT="$OUT" \
RUN_NAME=${RUN_NAME:-"synthetic_transformer_1024_radix64"} \
  bash "$EXAMPLE_DIR/run_transformer_ns3.sh"
