#!/bin/bash
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
GRAPH_DIR="$ROOT/graphs"
STATUS_FILE="$GRAPH_DIR/multirouter_run_status.txt"

PHOTONIC_DIR="$HERE/runs/synthetic-transformer-1024-radix64-multirouter-ns3"
ELECTRICAL_DIR="$HERE/runs/electrical-dragonfly-1024-radix64-multirouter-ns3"
OUTPUT_TAG="report-p32-a2-h30"

mkdir -p "$GRAPH_DIR"
: > "$STATUS_FILE"

copy_graph() {
    local source=$1
    local destination=$2
    if [[ -s "$source" ]]; then
        cp "$source" "$GRAPH_DIR/$destination"
    else
        printf 'Expected graph was not produced: %s\n' "$source" >&2
        return 1
    fi
}

run_case() {
    local label=$1
    local run_dir=$2
    local runner=$3
    local run_name=$4
    shift 4
    local output_dir="$run_dir/results/$OUTPUT_TAG"
    local status=0

    printf '\n===== %s =====\n' "$label"
    if env OUT="$output_dir" RUN_NAME="$run_name" "$@" bash "$runner"; then
        case "$label" in
            photonic)
                copy_graph \
                    "$output_dir/ns3/${run_name}_completion.png" \
                    photonic_multirouter_ranks.png || status=1
                copy_graph \
                    "$output_dir/ns3/${run_name}_flows.png" \
                    photonic_multirouter_flows.png || status=1
                copy_graph \
                    "$output_dir/optical_budget.png" \
                    photonic_multirouter_optical_budget.png || status=1
                ;;
            electrical)
                copy_graph \
                    "$output_dir/ns3/${run_name}_completion.png" \
                    electrical_multirouter_ranks.png || status=1
                copy_graph \
                    "$output_dir/ns3/${run_name}_flows.png" \
                    electrical_multirouter_flows.png || status=1
                ;;
        esac
        if ((status == 0)); then
            printf '%s: COMPLETED\n' "$label" | tee -a "$STATUS_FILE"
        else
            printf '%s: FAILED (simulation completed but graph copying failed)\n' \
                "$label" | tee -a "$STATUS_FILE"
        fi
    else
        status=$?
        printf '%s: FAILED (exit %s); see %s\n' \
            "$label" "$status" "$output_dir/ns3" | tee -a "$STATUS_FILE"
    fi
}

run_case photonic "$PHOTONIC_DIR" \
    "$PHOTONIC_DIR/run.sh" photonic_radix64_multirouter \
    NS3_LINK_RATE_SCALE=1 NS3_GLOBAL_DELAY_SCALE=1

run_case electrical "$ELECTRICAL_DIR" \
    "$ELECTRICAL_DIR/run.sh" electrical_radix64_multirouter

ELECTRICAL_REPORT="$ELECTRICAL_DIR/results/$OUTPUT_TAG/ns3/electrical_report.json"
if [[ -f "$ELECTRICAL_REPORT" ]]; then
    if ! python3 - "$ELECTRICAL_REPORT" "$GRAPH_DIR/electrical_multirouter_power.png" <<'PY'
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
power = report["power_estimate"]
rails = report["rails"]
photonic_kw = power["photonic_reference_power_kw"]
electrical_kw = power["total_power_kw"]
difference = power["difference_from_photonic_percent"]
labels = [
    "Photonic reference\n(model estimate)",
    f"Electrical Dragonfly\n({rails} x 800 Gb/s, estimate)",
]
values = [photonic_kw, electrical_kw]

fig, axis = plt.subplots(figsize=(8, 5))
bars = axis.bar(labels, values, color=["#276FBF", "#F28E2B"], width=0.58)
axis.set_ylabel("Estimated network power (kW)")
axis.set_title("Estimated power comparison for the a=2 topology")
axis.set_ylim(0, max(values) * 1.25)
axis.grid(axis="y", alpha=0.25)
axis.bar_label(bars, fmt="%.2f kW", padding=5, fontsize=11)
axis.text(
    0.5,
    -0.22,
    "Estimates only; electrical rail count is selected for closest power match.\n"
    f"Electrical is {difference:+.2f}% versus the photonic reference estimate.",
    ha="center",
    va="top",
    transform=axis.transAxes,
    fontsize=9,
)
fig.tight_layout()
fig.savefig(sys.argv[2], dpi=220, bbox_inches="tight")
PY
    then
        printf 'Electrical power plot generation failed.\n' >&2
        printf 'electrical power plot: FAILED\n' | tee -a "$STATUS_FILE"
    fi
fi

if [[ ! -s "$GRAPH_DIR/photonic_multirouter_optical_budget.png" ]]; then
    OPTICAL_PLOT="$PHOTONIC_DIR/results/$OUTPUT_TAG/optical_budget.png"
    if [[ -s "$OPTICAL_PLOT" ]]; then
        copy_graph "$OPTICAL_PLOT" photonic_multirouter_optical_budget.png
    fi
fi

printf '\nRun summary: %s\n' "$STATUS_FILE"
printf 'Multi-router plots: %s\n' "$GRAPH_DIR"
if grep -q ': FAILED ' "$STATUS_FILE"; then
    printf 'One or more simulations did not complete; do not treat their partial output as final.\n' >&2
    exit 1
fi
printf 'Both multi-router simulations completed and their plots were copied.\n'
