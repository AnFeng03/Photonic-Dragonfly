#!/bin/bash
set -euo pipefail

RUN_DIR=$(cd "$(dirname "$0")" && pwd)
EXAMPLE_DIR=$(cd "$RUN_DIR/../.." && pwd)
OUT=${OUT:-"$RUN_DIR/results"}

OUT="$OUT" bash "$EXAMPLE_DIR/run_rank_skewed_ns3.sh"
