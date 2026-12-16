#!/bin/bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
: "${ASTRA_SIM:?Run inside the e6488-sim-ns3 container or set ASTRA_SIM}"

OUT=${OUT:-"$HERE/runs/ns3-link-calibration/results/report-run"}
SYSTEM=${SYSTEM:-"$HERE/system.json"}
MEM="$ASTRA_SIM/examples/remote_memory/analytical/no_memory_expansion.json"
NS3_ROOT="$ASTRA_SIM/extern/network_backend/ns-3"
BIN=${ASTRA_NS3_BIN:-"$NS3_ROOT/build/scratch/ns3.42-AstraSimNetwork-default"}
WORKLOAD_ROOT="$OUT/workloads"

if [[ ! -x "$BIN" ]]; then
    printf 'ASTRA ns-3 binary not found: %s\n' "$BIN" >&2
    exit 1
fi

python3 "$ROOT/workloads/generate_ns3_link_calibration.py" \
    --output-dir "$WORKLOAD_ROOT"

for message_size in 65536 1048576; do
    case_dir="$OUT/bytes_$message_size"
    config_dir="$case_dir/config"
    ns3_dir="$case_dir/ns3"
    workload="$WORKLOAD_ROOT/bytes_$message_size/allreduce"
    log="$ns3_dir/ns3_fixed_path_calibration.log"
    mkdir -p "$ns3_dir"

    python3 "$HERE/prepare_ns3_case.py" \
        --gpus 2 \
        --planes 16 \
        --radix 64 \
        --p 1 \
        --a 1 \
        --h 1 \
        --config-dir "$config_dir" \
        --results-dir "$ns3_dir"

    (
        cd "$NS3_ROOT/build/scratch"
        "$BIN" \
            --workload-configuration="$workload" \
            --system-configuration="$SYSTEM" \
            --remote-memory-configuration="$MEM" \
            --network-configuration="$config_dir/network_config.txt" \
            --logical-topology-configuration="$config_dir/logical_topology.json" \
            --comm-group-configuration=empty
    ) > "$log" 2>&1

    if ! grep -qE 'sys\[0\] finished, [0-9]+ cycles' "$log"; then
        printf 'ASTRA did not complete the %s-byte ns-3 calibration.\n' \
            "$message_size" >&2
        grep -iE '\[error\]|\[critical\]' "$log" >&2 || true
        exit 1
    fi
done

python3 "$HERE/analyze_ns3_link_calibration.py" \
    --results-root "$OUT" \
    --csv "$OUT/ns3_link_calibration_metrics.csv" \
    --plot "$OUT/ns3_link_calibration.png" \
    --analysis "$OUT/ns3_link_calibration_analysis.txt"
