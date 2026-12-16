#!/bin/bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
: "${ASTRA_SIM:?Run inside the e6488-sim-ns3 container or set ASTRA_SIM}"

RESULT_ROOT=${OUT:-"$HERE/runs/sensitivity-a16-rate-delay/results"}
GRAPH_DIR=${GRAPH_DIR:-"$ROOT/graphs"}
PHOTONIC_RUNNER="$HERE/run_transformer_ns3.sh"
ELECTRICAL_RUNNER="$HERE/run.sh"
WORKLOAD="$ROOT/workloads/synthetic_transformer_1024/training"
OPTICAL_TRANSCEIVER_ENERGY_FJ=259

# Use a wide 2x2 grid to keep the exploratory sweep manageable.
RATE_LEVELS=("003125:0.03125" "0125:0.125")
DELAY_LEVELS=("001:1" "010:10")

mkdir -p "$RESULT_ROOT" "$GRAPH_DIR"
printf 'Running separate a=16 2x2 link-rate/global-delay sweep.\n'
printf 'Outputs: %s\n' "$RESULT_ROOT"

for rate_setting in "${RATE_LEVELS[@]}"; do
    rate_tag=${rate_setting%%:*}
    rate_scale=${rate_setting#*:}
    electrical_dir="$RESULT_ROOT/electrical_rate_${rate_tag}"
    electrical_name="rate_delay_${rate_tag}_electrical"
    printf '\n===== Electrical reference at rate %sx =====\n' "$rate_scale"

    OUT="$electrical_dir" \
    RUN_NAME="$electrical_name" \
    WORKLOAD="$WORKLOAD" \
    FABRIC=electrical RAILS=auto \
    RADIX=64 P=32 A=16 H=16 PLANES=16 \
    OPTICAL_LINK_RATE_SCALE="$rate_scale" \
    OPTICAL_TRANSCEIVER_ENERGY_FJ_PER_BIT="$OPTICAL_TRANSCEIVER_ENERGY_FJ" \
        bash "$ELECTRICAL_RUNNER"
done

for delay_setting in "${DELAY_LEVELS[@]}"; do
    delay_tag=${delay_setting%%:*}
    delay_scale=${delay_setting#*:}
    for rate_setting in "${RATE_LEVELS[@]}"; do
        rate_tag=${rate_setting%%:*}
        rate_scale=${rate_setting#*:}
        case_dir="$RESULT_ROOT/rate_${rate_tag}_delay_${delay_tag}"
        photonic_name="rate_delay_${rate_tag}_${delay_tag}_photonic"
        printf '\n===== Photonic rate %sx; global delay %sx =====\n' \
            "$rate_scale" "$delay_scale"

        OUT="$case_dir/photonic" \
        RUN_NAME="$photonic_name" \
        RADIX=64 P=32 A=16 H=16 PLANES=16 \
        FABRIC=photonic SKIP_RADIX_SWEEP=1 \
        NS3_LINK_RATE_SCALE="$rate_scale" \
        NS3_GLOBAL_DELAY_SCALE="$delay_scale" \
            bash "$PHOTONIC_RUNNER"
    done
done

python3 "$HERE/analyze_rate_delay_sensitivity.py" \
    --results-root "$RESULT_ROOT" \
    --csv "$GRAPH_DIR/rate_delay_sensitivity_metrics.csv" \
    --plot "$GRAPH_DIR/rate_delay_sensitivity.png" \
    --analysis "$GRAPH_DIR/rate_delay_sensitivity_analysis.txt"

printf '\nRate-delay sensitivity outputs: %s\n' "$GRAPH_DIR"
