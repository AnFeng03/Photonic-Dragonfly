#!/usr/bin/env python3
"""Plot ASTRA ns-3 flow completion time and slowdown records."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def parse_flow_completion(path: Path) -> tuple[list[float], list[float], list[float]]:
    sizes_mib = []
    fct_ms = []
    slowdowns = []
    with path.open(encoding="utf-8") as flow_file:
        for line_number, line in enumerate(flow_file, start=1):
            fields = line.split()
            if not fields:
                continue
            if len(fields) != 8:
                raise ValueError(
                    f"Expected 8 columns in {path} line {line_number}, "
                    f"found {len(fields)}"
                )
            size_bytes, fct_ns, baseline_ns = (
                int(fields[column]) for column in (4, 6, 7)
            )
            if size_bytes <= 0 or fct_ns <= 0 or baseline_ns <= 0:
                raise ValueError(
                    f"Expected positive size and completion times in "
                    f"{path} line {line_number}"
                )
            sizes_mib.append(size_bytes / (1024 * 1024))
            fct_ms.append(fct_ns / 1_000_000)
            slowdowns.append(fct_ns / baseline_ns)

    if not sizes_mib:
        raise ValueError(f"No flow completion records found in {path}")
    return sizes_mib, fct_ms, slowdowns


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Plot ns-3 flow completion times and slowdown."
    )
    parser.add_argument("flow_file", type=Path, help="ASTRA ns-3 flow_completion.txt")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="PNG output path (default: next to the flow file)",
    )
    args = parser.parse_args()

    sizes_mib, fct_ms, slowdowns = parse_flow_completion(args.flow_file)
    output = args.output or args.flow_file.with_name(
        f"{args.flow_file.stem}_plot.png"
    )
    output.parent.mkdir(parents=True, exist_ok=True)

    fig, (flow_axis, slowdown_axis) = plt.subplots(1, 2, figsize=(12, 5))
    points = flow_axis.scatter(
        sizes_mib, fct_ms, c=slowdowns, cmap="viridis", s=18, alpha=0.75
    )
    flow_axis.set_xscale("log")
    flow_axis.set_yscale("log")
    flow_axis.set_title("Flow completion time")
    flow_axis.set_xlabel("Flow size (MiB)")
    flow_axis.set_ylabel("Completion time (ms)")
    flow_axis.grid(True, which="both", alpha=0.25)
    colorbar = fig.colorbar(points, ax=flow_axis)
    colorbar.set_label("Slowdown vs. isolated-path baseline")

    sorted_slowdowns = np.sort(slowdowns)
    cdf = np.arange(1, len(sorted_slowdowns) + 1) / len(sorted_slowdowns)
    slowdown_axis.plot(sorted_slowdowns, cdf, color="tab:blue")
    slowdown_axis.set_title("Flow slowdown distribution")
    slowdown_axis.set_xlabel("FCT / isolated-path baseline")
    slowdown_axis.set_ylabel("Cumulative fraction")
    slowdown_axis.set_ylim(0, 1)
    slowdown_axis.grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(output, dpi=160)
    p50, p95, p99 = np.percentile(slowdowns, [50, 95, 99])
    print(
        f"{args.flow_file}: {len(slowdowns)} flows; "
        f"slowdown p50={p50:.3f}x, p95={p95:.3f}x, p99={p99:.3f}x"
    )
    print(f"Plot saved to {output}")


if __name__ == "__main__":
    main()
