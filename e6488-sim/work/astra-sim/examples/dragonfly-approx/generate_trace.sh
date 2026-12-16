#!/bin/bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
: "${ASTRA_SIM:?Run inside the e6488-sim container or set ASTRA_SIM}"

TEMPLATE="$ASTRA_SIM/examples/workload/microbenchmarks/all_reduce/8npus_1MB/all_reduce.0.et"
OUT=${OUT:-"$ROOT/workloads/dragonfly_1024_allreduce"}
TRACE_DIR="$OUT/all_reduce/1024npus_1MB"

if [[ ! -f "$TEMPLATE" ]]; then
    printf 'ASTRA-Sim 1 MB all-reduce template not found: %s\n' "$TEMPLATE" >&2
    exit 1
fi

mkdir -p "$TRACE_DIR"
for ((rank = 0; rank < 1024; rank++)); do
    cp "$TEMPLATE" "$TRACE_DIR/all_reduce.$rank.et"
done

printf 'Generated 1 MB all-reduce trace for 1024 NPUs:\n%s/all_reduce\n' "$TRACE_DIR"
