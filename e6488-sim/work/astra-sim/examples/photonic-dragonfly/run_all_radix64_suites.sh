#!/bin/bash
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
GRAPH_DIR="$ROOT/graphs"
STATUS_FILE="$GRAPH_DIR/all_radix64_run_status.txt"
overall_status=0

mkdir -p "$GRAPH_DIR"
: > "$STATUS_FILE"

run_suite() {
    local label=$1
    local script=$2

    printf '\n===== %s =====\n' "$label"
    if bash "$HERE/$script"; then
        printf '%s: COMPLETED\n' "$label" | tee -a "$STATUS_FILE"
    else
        local status=$?
        printf '%s: FAILED (exit %s)\n' "$label" "$status" | tee -a "$STATUS_FILE"
        overall_status=1
    fi
}

run_suite "Original calibration and requested-shape cases" \
    "run_report_suite.sh"
run_suite "a=2 multi-router cases" \
    "run_multirouter_suite.sh"
run_suite "a=16 maximum-closing-a cases" \
    "run_a16_suite.sh"

if ((overall_status == 0)); then
    printf '\n===== Bandwidth and transceiver-energy sensitivity =====\n'
    if bash "$HERE/run_sensitivity_suite.sh"; then
        printf 'Bandwidth and transceiver-energy sensitivity: COMPLETED\n' \
            | tee -a "$STATUS_FILE"
    else
        status=$?
        printf 'Bandwidth and transceiver-energy sensitivity: FAILED (exit %s)\n' \
            "$status" | tee -a "$STATUS_FILE"
        overall_status=1
    fi
else
    printf 'Bandwidth and transceiver-energy sensitivity: SKIPPED (a required suite failed)\n' \
        | tee -a "$STATUS_FILE"
fi

if ((overall_status == 0)); then
    printf '\n===== Cross-run report graphs =====\n'
    if python3 "$HERE/generate_report_graphs.py"; then
        printf 'Cross-run report graphs: COMPLETED\n' | tee -a "$STATUS_FILE"
    else
        status=$?
        printf 'Cross-run report graphs: FAILED (exit %s)\n' "$status" \
            | tee -a "$STATUS_FILE"
        overall_status=1
    fi
else
    printf 'Cross-run report graphs: SKIPPED (one or more suites failed)\n' \
        | tee -a "$STATUS_FILE"
fi

printf '\nCombined run summary: %s\n' "$STATUS_FILE"
printf 'Graphs: %s\n' "$GRAPH_DIR"
if ((overall_status != 0)); then
    printf 'One or more suites or graph generation failed; check status files and result logs.\n' >&2
    exit 1
fi
printf 'All suites, calibration, sensitivity, and report graphs completed successfully.\n'
