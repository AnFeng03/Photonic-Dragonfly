#!/bin/bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
    printf 'Usage: %s HOST_DEVICE_TRACE_DIR OUTPUT_DIR\n' "$0" >&2
    exit 2
fi

TRACE_DIR=$(cd "$1" && pwd)
OUTPUT_DIR=$2

for command_name in chakra_trace_link chakra_converter; do
    if ! command -v "$command_name" >/dev/null 2>&1; then
        printf 'Required Chakra command not found: %s\n' "$command_name" >&2
        exit 1
    fi
done

host_count=$(find "$TRACE_DIR" -maxdepth 1 -type f -name 'host.*.json' | wc -l | tr -d ' ')
if [[ "$host_count" -ne 1024 ]]; then
    printf 'Expected 1024 host traces in %s, found %s\n' "$TRACE_DIR" "$host_count" >&2
    exit 1
fi

mkdir -p "$OUTPUT_DIR"
OUTPUT_DIR=$(cd "$OUTPUT_DIR" && pwd)
for ((rank = 0; rank < 1024; rank++)); do
    host_trace="$TRACE_DIR/host.$rank.json"
    device_trace="$TRACE_DIR/device.$rank.json"
    linked_trace="$OUTPUT_DIR/linked.$rank.json"
    chakra_trace="$OUTPUT_DIR/chakra_trace.$rank.et"
    if [[ ! -f "$device_trace" ]]; then
        printf 'Missing device trace: %s\n' "$device_trace" >&2
        exit 1
    fi

    chakra_trace_link \
        --chakra-host-trace "$host_trace" \
        --chakra-device-trace "$device_trace" \
        --rank "$rank" \
        --output-file "$linked_trace"
    chakra_converter --log-filename /dev/null PyTorch \
        --input "$linked_trace" \
        --output "$chakra_trace"
done

printf 'Converted 1024 Chakra traces. Run with:\n'
printf 'WORKLOAD=%s/chakra_trace bash examples/photonic-dragonfly/runs/full-1024-ns3/run.sh\n' \
    "$OUTPUT_DIR"
