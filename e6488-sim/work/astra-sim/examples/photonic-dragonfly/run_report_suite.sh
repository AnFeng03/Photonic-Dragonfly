#!/bin/bash
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
GRAPH_DIR="$ROOT/graphs"
STATUS_FILE="$GRAPH_DIR/run_status.txt"

CALIBRATION_DIR="$HERE/runs/ns3-calibration-8-rank"
PHOTONIC_DIR="$HERE/runs/synthetic-transformer-1024-radix64-ns3"
ELECTRICAL_DIR="$HERE/runs/electrical-dragonfly-1024-radix64-ns3"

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
    local output_dir="$run_dir/results/report-run"
    local status=0

    printf '\n===== %s =====\n' "$label"
    if env OUT="$output_dir" RUN_NAME="$run_name" "$@" bash "$runner"; then
        case "$label" in
            calibration)
                copy_graph \
                    "$output_dir/ns3/calibration_8_rank_completion.png" \
                    calibration_ranks.png || status=1
                copy_graph \
                    "$output_dir/ns3/calibration_8_rank_flows.png" \
                    calibration_flows.png || status=1
                ;;
            photonic)
                copy_graph \
                    "$output_dir/ns3/${run_name}_completion.png" \
                    photonic_radix64_ranks.png || status=1
                copy_graph \
                    "$output_dir/ns3/${run_name}_flows.png" \
                    photonic_radix64_flows.png || status=1
                copy_graph \
                    "$output_dir/optical_budget.png" \
                    photonic_optical_budget.png || status=1
                ;;
            electrical)
                copy_graph \
                    "$output_dir/ns3/${run_name}_completion.png" \
                    electrical_radix64_ranks.png || status=1
                copy_graph \
                    "$output_dir/ns3/${run_name}_flows.png" \
                    electrical_radix64_flows.png || status=1
                ;;
        esac || status=$?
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
    return 0
}

run_case calibration "$CALIBRATION_DIR" \
    "$CALIBRATION_DIR/run.sh" calibration_8_rank

LINK_CAL_OUT="$HERE/runs/ns3-link-calibration/results/report-run"
printf '\n===== ns-3 fixed-path calibration =====\n'
if OUT="$LINK_CAL_OUT" bash "$HERE/run_ns3_link_calibration.sh"; then
    if copy_graph \
        "$LINK_CAL_OUT/ns3_link_calibration.png" \
        ns3_link_calibration.png \
        && cp "$LINK_CAL_OUT/ns3_link_calibration_metrics.csv" \
            "$GRAPH_DIR/ns3_link_calibration_metrics.csv" \
        && cp "$LINK_CAL_OUT/ns3_link_calibration_analysis.txt" \
            "$GRAPH_DIR/ns3_link_calibration_analysis.txt"; then
        printf 'ns-3 fixed-path calibration: COMPLETED\n' | tee -a "$STATUS_FILE"
    else
        printf 'ns-3 fixed-path calibration: FAILED (output copy failed)\n' \
            | tee -a "$STATUS_FILE"
    fi
else
    status=$?
    printf 'ns-3 fixed-path calibration: FAILED (exit %s); see %s\n' \
        "$status" "$LINK_CAL_OUT" | tee -a "$STATUS_FILE"
fi

ANALYTICAL_OUT="$HERE/runs/known-analytical-calibration/results/report-run"
if OUT="$ANALYTICAL_OUT" bash "$HERE/run_analytical_calibration.sh"; then
    if copy_graph \
        "$ANALYTICAL_OUT/analytical_calibration.png" \
        known_analytical_calibration.png \
        && cp "$ANALYTICAL_OUT/analytical_calibration_metrics.csv" \
            "$GRAPH_DIR/analytical_calibration_metrics.csv"; then
        printf 'known analytical calibration: COMPLETED\n' | tee -a "$STATUS_FILE"
    else
        printf 'known analytical calibration: FAILED (output copy failed)\n' \
            | tee -a "$STATUS_FILE"
    fi
else
    status=$?
    printf 'known analytical calibration: FAILED (exit %s)\n' "$status" \
        | tee -a "$STATUS_FILE"
fi

run_case photonic "$PHOTONIC_DIR" \
    "$PHOTONIC_DIR/run.sh" photonic_radix64 \
    ALLOW_OPTICAL_BUDGET_FAILURE=1 SKIP_RADIX_SWEEP=1 \
    NS3_LINK_RATE_SCALE=1 NS3_GLOBAL_DELAY_SCALE=1

run_case electrical "$ELECTRICAL_DIR" \
    "$ELECTRICAL_DIR/run.sh" electrical_radix64

ELECTRICAL_REPORT="$ELECTRICAL_DIR/results/report-run/ns3/electrical_report.json"
if [[ -f "$ELECTRICAL_REPORT" ]]; then
    python3 - "$ELECTRICAL_REPORT" "$GRAPH_DIR/electrical_power_estimate.png" <<'PY'
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
power = report["power_estimate"]
rails = report["rails"]
labels = [
    "Photonic reference\n(model estimate)",
    f"Electrical Dragonfly\n({rails} x 800 Gb/s, estimate)",
]
values = [
    power["photonic_reference_power_kw"],
    power["total_power_kw"],
]

fig, axis = plt.subplots(figsize=(8, 5))
bars = axis.bar(labels, values, color=["#276FBF", "#F28E2B"], width=0.58)
axis.set_ylabel("Estimated network power (kW)")
axis.set_title("Estimated power comparison at radix 64")
axis.set_ylim(0, max(values) * 1.25)
axis.grid(axis="y", alpha=0.25)
axis.bar_label(bars, fmt="%.1f kW", padding=5, fontsize=11)
axis.text(
    0.5,
    -0.22,
    "Estimates only; electrical rails are selected to match modeled power.\n"
    "The photonic case fails its optical budget and is packet-analysis only.",
    ha="center",
    va="top",
    transform=axis.transAxes,
    fontsize=9,
)
fig.tight_layout()
fig.savefig(sys.argv[2], dpi=220, bbox_inches="tight")
PY
fi

if [[ ! -f "$GRAPH_DIR/photonic_optical_budget.png" ]]; then
    OPTICAL_PLOT="$PHOTONIC_DIR/results/report-run/optical_budget.png"
    if [[ -s "$OPTICAL_PLOT" ]]; then
        copy_graph "$OPTICAL_PLOT" photonic_optical_budget.png
    fi
fi

printf '\nRun summary: %s\n' "$STATUS_FILE"
printf 'Report graphs: %s\n' "$GRAPH_DIR"
if grep -q ': FAILED ' "$STATUS_FILE"; then
    printf 'One or more simulations did not complete; do not treat their partial output as final.\n' >&2
    exit 1
fi
printf 'All report-suite simulations completed and their plots were copied.\n'
