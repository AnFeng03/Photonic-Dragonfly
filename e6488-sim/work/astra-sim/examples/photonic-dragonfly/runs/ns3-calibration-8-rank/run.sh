#!/bin/bash
set -euo pipefail

RUN_DIR=$(cd "$(dirname "$0")" && pwd)
EXAMPLE_DIR=$(cd "$RUN_DIR/../.." && pwd)
ROOT=$(cd "$EXAMPLE_DIR/../.." && pwd)
: "${ASTRA_SIM:?Run inside the e6488-sim-ns3 container or set ASTRA_SIM}"

NPUS=8
OUT=${OUT:-"$RUN_DIR/results"}
WORKLOAD_DIR="$ROOT/workloads/dragonfly_calibration_8"
WORKLOAD="$WORKLOAD_DIR/all_reduce"
SYSTEM=${SYSTEM:-"$EXAMPLE_DIR/system.json"}
MEM="$ASTRA_SIM/examples/remote_memory/analytical/no_memory_expansion.json"
NS3_ROOT="$ASTRA_SIM/extern/network_backend/ns-3"
BIN=${ASTRA_NS3_BIN:-"$NS3_ROOT/build/scratch/ns3.42-AstraSimNetwork-default"}
CONFIG_DIR="$OUT/config"
NS3_OUT="$OUT/ns3"
LOG="$NS3_OUT/calibration_8_rank.log"
TEMPLATE="$ASTRA_SIM/examples/workload/microbenchmarks/all_reduce/8npus_1MB/all_reduce.0.et"

if [[ ! -x "$BIN" ]]; then
    printf 'ASTRA ns-3 binary not found: %s\n' "$BIN" >&2
    printf 'Build or rebuild e6488-sim-ns3 with Dockerfile.ns3.\n' >&2
    exit 1
fi
if [[ ! -f "$TEMPLATE" ]]; then
    printf 'ASTRA 8-NPU, 1 MiB all-reduce template not found: %s\n' "$TEMPLATE" >&2
    exit 1
fi

mkdir -p "$WORKLOAD_DIR" "$OUT" "$NS3_OUT"
for ((rank = 0; rank < NPUS; rank++)); do
    if [[ ! -f "$WORKLOAD.$rank.et" ]]; then
        cp "$TEMPLATE" "$WORKLOAD.$rank.et"
    fi
done

python3 "$EXAMPLE_DIR/prepare_ns3_case.py" \
    --gpus "$NPUS" \
    --planes 16 \
    --radix 64 \
    --p 4 \
    --a 1 \
    --h 1 \
    --config-dir "$CONFIG_DIR" \
    --results-dir "$NS3_OUT"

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
    printf 'ASTRA did not report a completed calibration workload. Log details:\n' >&2
    grep -iE '\[error\]|\[critical\]' "$LOG" >&2 || true
    exit 1
fi

python3 "$ROOT/plot_astra_log.py" "$LOG" \
    --output "$NS3_OUT/calibration_8_rank_completion.png"
python3 "$EXAMPLE_DIR/plot_flow_completion.py" \
    "$NS3_OUT/backend-output/flow_completion.txt" \
    --output "$NS3_OUT/calibration_8_rank_flows.png"
grep -m1 -o 'sys\[0\] finished, [0-9]* cycles' "$LOG"
