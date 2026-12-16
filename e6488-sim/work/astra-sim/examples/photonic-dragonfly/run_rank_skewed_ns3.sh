#!/bin/bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
: "${ASTRA_SIM:?Run inside the e6488-sim-ns3 container or set ASTRA_SIM}"

NPUS=128
WORKLOAD_DIR="$ROOT/workloads/rank_skewed_128_4MiB_x4"
WORKLOAD=${WORKLOAD:-"$WORKLOAD_DIR/training"}
SYSTEM=${SYSTEM:-"$HERE/system.json"}
MEM="$ASTRA_SIM/examples/remote_memory/analytical/no_memory_expansion.json"
NS3_ROOT="$ASTRA_SIM/extern/network_backend/ns-3"
BIN=${ASTRA_NS3_BIN:-"$NS3_ROOT/build/scratch/ns3.42-AstraSimNetwork-default"}
OUT=${OUT:-"$HERE/runs/rank-skewed-128-ns3/results"}
CONFIG_DIR="$OUT/config"
RUN_NAME=${RUN_NAME:-"rank_skewed_128"}
LOG="$OUT/$RUN_NAME.log"

if [[ ! -x "$BIN" ]]; then
    printf 'ASTRA ns-3 binary not found: %s\n' "$BIN" >&2
    exit 1
fi

if [[ ! -f "$WORKLOAD.0.et" ]]; then
    if [[ "$WORKLOAD" != "$WORKLOAD_DIR/training" ]]; then
        printf 'Workload trace rank 0 not found: %s.0.et\n' "$WORKLOAD" >&2
        exit 1
    fi
    python3 "$ROOT/workloads/generate_rank_skewed_trace.py" \
        --npus "$NPUS" \
        --ranks-per-group 8 \
        --stragglers-per-group 1 \
        --straggler-compute-scale 1.25 \
        --buckets 4 \
        --bucket-mib 4 \
        --compute-ms 40 \
        --output-dir "$WORKLOAD_DIR"
fi

for ((rank = 0; rank < NPUS; rank++)); do
    if [[ ! -f "$WORKLOAD.$rank.et" ]]; then
        printf 'Expected %s rank traces; missing %s.%s.et\n' \
            "$NPUS" "$WORKLOAD" "$rank" >&2
        exit 1
    fi
done

mkdir -p "$OUT"
python3 "$HERE/prepare_ns3_case.py" \
    --gpus "$NPUS" \
    --planes 16 \
    --radix 32 \
    --p 8 \
    --a 1 \
    --h 15 \
    --config-dir "$CONFIG_DIR" \
    --results-dir "$OUT"

(
    cd "$NS3_ROOT/build/scratch"
    "$BIN" --workload-configuration="$WORKLOAD" \
           --system-configuration="$SYSTEM" \
           --remote-memory-configuration="$MEM" \
           --network-configuration="$CONFIG_DIR/network_config.txt" \
           --logical-topology-configuration="$CONFIG_DIR/logical_topology.json" \
           --comm-group-configuration=empty
) > "$LOG" 2>&1

if ! grep -qE 'sys\[0\] finished, [0-9]+ cycles' "$LOG"; then
    printf 'ASTRA did not report a completed workload. Log details:\n' >&2
    grep -iE '\[error\]|\[critical\]' "$LOG" >&2 || true
    exit 1
fi

python3 "$ROOT/plot_astra_log.py" "$LOG" \
    --output "$OUT/${RUN_NAME}_completion.png"
python3 "$HERE/plot_flow_completion.py" \
    "$OUT/backend-output/flow_completion.txt" \
    --output "$OUT/${RUN_NAME}_flows.png"
grep -m1 -o 'sys\[0\] finished, [0-9]* cycles' "$LOG"
