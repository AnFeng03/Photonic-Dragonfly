#!/bin/bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
: "${ASTRA_SIM:?Run inside the e6488-sim-ns3 container or set ASTRA_SIM}"

OUT=${OUT:-"$HERE/runs/known-analytical-calibration/results/report-run"}
BIN=${ANALYTICAL_BIN:-AstraSim_Analytical_Congestion_Unaware}

if ! command -v "$BIN" >/dev/null 2>&1; then
    printf 'ASTRA analytical executable not found: %s\n' "$BIN" >&2
    exit 1
fi

ASTRA_SIM="$ASTRA_SIM" OUT="$OUT" BIN="$BIN" bash "$ROOT/run.sh"
python3 "$HERE/analyze_calibration.py" \
    --results-dir "$OUT" \
    --csv "$OUT/analytical_calibration_metrics.csv" \
    --plot "$OUT/analytical_calibration.png"
