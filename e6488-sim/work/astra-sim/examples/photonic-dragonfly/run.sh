#!/bin/bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
: "${ASTRA_SIM:?Run inside the e6488-sim container or set ASTRA_SIM}"

DEFAULT_WORKLOAD="$ROOT/workloads/training_1024_32MiB_x8/training"
WORKLOAD=${WORKLOAD:-"$DEFAULT_WORKLOAD"}
SYSTEM=${SYSTEM:-"$HERE/system.json"}
MEM="$ASTRA_SIM/examples/remote_memory/analytical/no_memory_expansion.json"
OUT=${OUT:-"$HERE/runs/full-1024-ns3/results"}
CONFIG_DIR="$OUT/config"
RADIX=${RADIX:-128}
P=${P:-64}
A=${A:-1}
H=${H:-15}
PLANES=${PLANES:-16}
RAILS=${RAILS:-auto}
ALLOW_OPTICAL_BUDGET_FAILURE=${ALLOW_OPTICAL_BUDGET_FAILURE:-0}
NS3_LINK_RATE_SCALE=${NS3_LINK_RATE_SCALE:-1}
NS3_GLOBAL_DELAY_SCALE=${NS3_GLOBAL_DELAY_SCALE:-1}
FABRIC=${FABRIC:-photonic}
NS3_ROOT="$ASTRA_SIM/extern/network_backend/ns-3"
BIN=${ASTRA_NS3_BIN:-"$NS3_ROOT/build/scratch/ns3.42-AstraSimNetwork-default"}
NS3_OUT="$OUT/ns3"
RUN_NAME=${RUN_NAME:-"$(basename "$WORKLOAD")_ns3"}
LOG="$NS3_OUT/$RUN_NAME.log"

if [[ ! -x "$BIN" ]]; then
    printf 'ASTRA ns-3 binary not found: %s\n' "$BIN" >&2
    printf 'Build or rebuild e6488-sim-ns3 with Dockerfile.ns3.\n' >&2
    exit 1
fi

if [[ ! -f "$WORKLOAD.0.et" ]]; then
    if [[ "$WORKLOAD" == "$DEFAULT_WORKLOAD" ]]; then
        python3 "$ROOT/workloads/generate_training_trace.py"
    else
        printf 'Workload trace rank 0 not found: %s.0.et\n' "$WORKLOAD" >&2
        exit 1
    fi
fi
if [[ ! -f "$WORKLOAD.0.et" ]]; then
    printf 'Workload trace rank 0 not found: %s.0.et\n' "$WORKLOAD" >&2
    exit 1
fi
for ((rank = 0; rank < 1024; rank++)); do
    if [[ ! -f "$WORKLOAD.$rank.et" ]]; then
        printf 'Expected 1024 rank traces; missing %s.%s.et\n' "$WORKLOAD" "$rank" >&2
        exit 1
    fi
done

mkdir -p "$OUT" "$NS3_OUT"
case "$FABRIC" in
    photonic)
        OPTICAL_BUDGET_ARGS=()
        if [[ "$ALLOW_OPTICAL_BUDGET_FAILURE" == "1" ]]; then
            OPTICAL_BUDGET_ARGS+=(--allow-optical-budget-failure)
        fi
        NS3_SENSITIVITY_ARGS=(
            --link-rate-scale "$NS3_LINK_RATE_SCALE"
            --global-delay-scale "$NS3_GLOBAL_DELAY_SCALE"
        )

        python3 "$HERE/prepare_case.py" \
            --config-dir "$CONFIG_DIR" \
            --results-dir "$OUT" \
            --planes "$PLANES" \
            --radix "$RADIX" \
            --p "$P" \
            --a "$A" \
            --h "$H" \
            "${OPTICAL_BUDGET_ARGS[@]}"
        python3 "$HERE/prepare_ns3_case.py" \
            --planes "$PLANES" \
            --radix "$RADIX" \
            --p "$P" \
            --a "$A" \
            --h "$H" \
            --config-dir "$CONFIG_DIR/ns3" \
            --results-dir "$NS3_OUT" \
            "${OPTICAL_BUDGET_ARGS[@]}" \
            "${NS3_SENSITIVITY_ARGS[@]}"
        python3 "$HERE/plot_optical_report.py" "$OUT/optical_report.json" \
            --output "$OUT/optical_budget.png"
        if [[ "${SKIP_RADIX_SWEEP:-0}" != "1" ]]; then
            WORK_ROOT=$(cd "$ROOT/.." && pwd)
            python3 "$HERE/plot_optical_sweep.py" \
                "$WORK_ROOT/optical-model/results/sweep_1024gpu_64mem_worst.csv" \
                --output "$OUT/radix_loss_sweep.png"
        fi
        ;;
    electrical)
        python3 "$HERE/prepare_electrical_case.py" \
            --radix "$RADIX" \
            --p "$P" \
            --a "$A" \
            --h "$H" \
            --planes "$PLANES" \
            --rails "$RAILS" \
            --photonic-link-rate-scale "${OPTICAL_LINK_RATE_SCALE:-1}" \
            --optical-transceiver-energy-fj-per-bit \
                "${OPTICAL_TRANSCEIVER_ENERGY_FJ_PER_BIT:-259}" \
            --config-dir "$CONFIG_DIR/ns3" \
            --results-dir "$NS3_OUT"
        ;;
    *)
        printf 'Unsupported FABRIC value: %s (use photonic or electrical)\n' \
            "$FABRIC" >&2
        exit 2
        ;;
esac
(
    cd "$NS3_ROOT/build/scratch"
    "$BIN" --workload-configuration="$WORKLOAD" \
           --system-configuration="$SYSTEM" \
           --remote-memory-configuration="$MEM" \
           --network-configuration="$CONFIG_DIR/ns3/network_config.txt" \
           --logical-topology-configuration="$CONFIG_DIR/ns3/logical_topology.json" \
           --comm-group-configuration=empty
) > "$LOG" 2>&1

if ! grep -qE 'sys\[0\] finished, [0-9]+ cycles' "$LOG"; then
    printf 'ASTRA did not report a completed workload. Log details:\n' >&2
    grep -iE '\[error\]|\[critical\]' "$LOG" >&2 || true
    exit 1
fi

python3 "$ROOT/plot_astra_log.py" "$LOG" \
    --output "$NS3_OUT/${RUN_NAME}_completion.png"
python3 "$HERE/plot_flow_completion.py" \
    "$NS3_OUT/backend-output/flow_completion.txt" \
    --output "$NS3_OUT/${RUN_NAME}_flows.png"
grep -m1 -o 'sys\[0\] finished, [0-9]* cycles' "$LOG"
