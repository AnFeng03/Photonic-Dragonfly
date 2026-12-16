#!/bin/bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
exec bash "$HERE/examples/dragonfly-approx/generate_trace.sh" "$@"
