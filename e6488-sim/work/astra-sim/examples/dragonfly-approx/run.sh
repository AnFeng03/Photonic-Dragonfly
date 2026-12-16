#!/bin/bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
: "${ASTRA_SIM:?Run inside the e6488-sim container or set ASTRA_SIM}"

DEFAULT_WORKLOAD="$ROOT/workloads/training_1024_32MiB_x8/training"
WORKLOAD=${WORKLOAD:-"$DEFAULT_WORKLOAD"}
SYSTEM=${SYSTEM:-"$HERE/system.json"}
NETWORK="$HERE/network.yml"
MEM="$ASTRA_SIM/examples/remote_memory/analytical/no_memory_expansion.json"
OUT=${OUT:-"$HERE/results"}
BIN=${BIN:-AstraSim_Analytical_Congestion_Unaware}
LOG="$OUT/training_256MiB.log"

for path in "$SYSTEM" "$NETWORK" "$MEM"; do
    if [[ ! -e "$path" ]]; then
        printf 'Required input not found: %s\n' "$path" >&2
        exit 1
    fi
done
if [[ ! -f "$WORKLOAD.0.et" ]]; then
    if [[ "$WORKLOAD" == "$DEFAULT_WORKLOAD" ]]; then
        python3 "$ROOT/workloads/generate_training_trace.py"
    else
        printf 'Expected a Chakra trace prefix with a rank-0 file, e.g. %s.0.et\n' "$WORKLOAD" >&2
        exit 1
    fi
fi
if [[ ! -f "$WORKLOAD.0.et" ]]; then
    printf 'Workload trace rank 0 not found: %s.0.et\n' "$WORKLOAD" >&2
    exit 1
fi

mkdir -p "$OUT"
"$BIN" --workload-configuration="$WORKLOAD" \
       --system-configuration="$SYSTEM" \
       --remote-memory-configuration="$MEM" \
       --network-configuration="$NETWORK" > "$LOG" 2>&1

if ! grep -qE 'sys\[0\] finished, [0-9]+ cycles' "$LOG"; then
    printf 'ASTRA did not report a completed workload. Log details:\n' >&2
    grep -iE '\[error\]|\[critical\]' "$LOG" >&2 || true
    exit 1
fi

python3 "$ROOT/plot_astra_log.py" "$LOG" \
    --output "$OUT/training_256MiB_completion.png"
grep -m1 -o 'sys\[0\] finished, [0-9]* cycles' "$LOG" || \
    printf 'Simulation finished; inspect %s\n' "$LOG"
