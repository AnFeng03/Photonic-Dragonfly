#!/bin/bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
: "${ASTRA_SIM:?Run inside the e6488-sim-ns3 container or set ASTRA_SIM}"

WORKLOAD_DIR="$ROOT/workloads/synthetic_transformer_1024"
WORKLOAD=${WORKLOAD:-"$WORKLOAD_DIR/training"}
OUT=${OUT:-"$HERE/runs/synthetic-transformer-1024-ns3/results"}
RUN_NAME=${RUN_NAME:-"synthetic_transformer_1024"}

if [[ ! -f "$WORKLOAD.0.et" ]]; then
    if [[ "$WORKLOAD" != "$WORKLOAD_DIR/training" ]]; then
        printf 'Workload trace rank 0 not found: %s.0.et\n' "$WORKLOAD" >&2
        exit 1
    fi
    python3 "$ROOT/workloads/generate_transformer_trace.py" \
        --npus 1024 \
        --output-dir "$WORKLOAD_DIR"
fi

for ((rank = 0; rank < 1024; rank++)); do
    if [[ ! -f "$WORKLOAD.$rank.et" ]]; then
        printf 'Expected 1024 rank traces; missing %s.%s.et\n' \
            "$WORKLOAD" "$rank" >&2
        exit 1
    fi
done

WORKLOAD="$WORKLOAD" OUT="$OUT" RUN_NAME="$RUN_NAME" \
    bash "$HERE/run.sh"
