#!/bin/bash
set -euo pipefail

RUN_DIR=$(cd "$(dirname "$0")" && pwd)
EXAMPLE_DIR=$(cd "$RUN_DIR/../.." && pwd)
OUT=${OUT:-"$RUN_DIR/results"}

RADIX=64 \
P=32 \
A=2 \
H=30 \
PLANES=16 \
SKIP_RADIX_SWEEP=1 \
OUT="$OUT" \
RUN_NAME=${RUN_NAME:-"synthetic_transformer_1024_radix64_multirouter"} \
  bash "$EXAMPLE_DIR/run_transformer_ns3.sh"
