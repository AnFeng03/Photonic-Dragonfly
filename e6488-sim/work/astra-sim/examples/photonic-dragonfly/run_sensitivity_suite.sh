#!/bin/bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
GRAPH_DIR="$ROOT/graphs"
SENSITIVITY_DIR="$HERE/runs/sensitivity-a16-bandwidth-energy/results"
PHOTONIC_RUNNER="$HERE/run_transformer_ns3.sh"

mkdir -p "$SENSITIVITY_DIR" "$GRAPH_DIR"
for rate_setting in "0125:0.125" "0250:0.25"; do
    rate_tag=${rate_setting%%:*}
    rate_scale=${rate_setting#*:}
    for energy_fj in 259 5000; do
        energy_tag=$(printf '%04d' "$energy_fj")
        case_dir="$SENSITIVITY_DIR/rate_${rate_tag}_energy_${energy_tag}"
        photonic_name="sensitivity_rate_${rate_tag}_energy_${energy_tag}_photonic"
        electrical_name="sensitivity_rate_${rate_tag}_energy_${energy_tag}_electrical"
        printf '\n===== Rate scale %s; optical transceiver energy %s fJ/bit =====\n' \
            "$rate_scale" "$energy_fj"

        OUT="$case_dir/photonic" \
        RUN_NAME="$photonic_name" \
        RADIX=64 P=32 A=16 H=16 PLANES=16 \
        FABRIC=photonic SKIP_RADIX_SWEEP=1 \
        NS3_LINK_RATE_SCALE="$rate_scale" \
        NS3_GLOBAL_DELAY_SCALE=1 \
            bash "$PHOTONIC_RUNNER"

        OUT="$case_dir/electrical" \
        RUN_NAME="$electrical_name" \
        WORKLOAD="$ROOT/workloads/synthetic_transformer_1024/training" \
        FABRIC=electrical RAILS=auto \
        RADIX=64 P=32 A=16 H=16 PLANES=16 \
        OPTICAL_LINK_RATE_SCALE="$rate_scale" \
        OPTICAL_TRANSCEIVER_ENERGY_FJ_PER_BIT="$energy_fj" \
            bash "$HERE/run.sh"
    done
done

python3 "$HERE/analyze_sensitivity.py" \
    --results-root "$SENSITIVITY_DIR" \
    --csv "$GRAPH_DIR/dragonfly_sensitivity_metrics.csv" \
    --plot "$GRAPH_DIR/dragonfly_sensitivity_matrix.png" \
    --analysis "$GRAPH_DIR/dragonfly_sensitivity_analysis.txt"
