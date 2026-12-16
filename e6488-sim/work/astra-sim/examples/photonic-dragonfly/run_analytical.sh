#!/bin/bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
: "${ASTRA_SIM:?Run inside the e6488-sim container or set ASTRA_SIM}"

DEFAULT_WORKLOAD="$ROOT/workloads/training_1024_32MiB_x8/training"
WORKLOAD=${WORKLOAD:-"$DEFAULT_WORKLOAD"}
SYSTEM=${SYSTEM:-"$HERE/system.json"}
MEM="$ASTRA_SIM/examples/remote_memory/analytical/no_memory_expansion.json"
OUT=${OUT:-"$HERE/runs/analytical-1024/results"}
CONFIG_DIR="$OUT/config"
BIN=${BIN:-AstraSim_Analytical_Congestion_Unaware}
RUN_NAME=${RUN_NAME:-"$(basename "$WORKLOAD")_analytical"}
LOG="$OUT/$RUN_NAME.log"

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
if ! command -v "$BIN" >/dev/null 2>&1; then
    printf 'ASTRA-Sim binary not found: %s\n' "$BIN" >&2
    exit 1
fi

python3 "$HERE/prepare_case.py" \
    --config-dir "$CONFIG_DIR" \
    --results-dir "$OUT"
mkdir -p "$OUT"
python3 "$HERE/plot_optical_report.py" "$OUT/optical_report.json" \
    --output "$OUT/optical_budget.png"
WORK_ROOT=$(cd "$ROOT/.." && pwd)
python3 "$HERE/plot_optical_sweep.py" \
    "$WORK_ROOT/optical-model/results/sweep_1024gpu_64mem_worst.csv" \
    --output "$OUT/radix_loss_sweep.png"
"$BIN" --workload-configuration="$WORKLOAD" \
       --system-configuration="$SYSTEM" \
       --remote-memory-configuration="$MEM" \
       --network-configuration="$CONFIG_DIR/network.yml" > "$LOG" 2>&1

if ! grep -qE 'sys\[0\] finished, [0-9]+ cycles' "$LOG"; then
    printf 'ASTRA did not report a completed workload. Log details:\n' >&2
    grep -iE '\[error\]|\[critical\]' "$LOG" >&2 || true
    exit 1
fi

python3 "$ROOT/plot_astra_log.py" "$LOG" \
    --output "$OUT/${RUN_NAME}_completion.png"
grep -m1 -o 'sys\[0\] finished, [0-9]* cycles' "$LOG"
