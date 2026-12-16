#!/usr/bin/env python3
"""Plot per-NPU completion cycles from one or more ASTRA-Sim logs."""

import argparse
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


COMPLETION_RE = re.compile(r"\bsys\[(\d+)\]\s+finished,\s+(\d+)\s+cycles\b")


def parse_log(path: Path) -> dict[int, int]:
    """Return the latest reported completion cycle for each NPU in a log."""
    completions: dict[int, int] = {}
    with path.open(encoding="utf-8", errors="replace") as log:
        for line in log:
            match = COMPLETION_RE.search(line)
            if match:
                completions[int(match.group(1))] = int(match.group(2))

    if not completions:
        raise ValueError(f"No ASTRA completion records found in {path}")
    return completions


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Plot ASTRA-Sim completion cycles for each NPU."
    )
    parser.add_argument("logs", nargs="+", type=Path, help="ASTRA-Sim log file(s)")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="PNG output path (default: next to the first log)",
    )
    args = parser.parse_args()

    results = [(path, parse_log(path)) for path in args.logs]
    output = args.output or args.logs[0].with_name(
        f"{args.logs[0].stem}_completion.png"
    )
    output.parent.mkdir(parents=True, exist_ok=True)

    fig, (rank_axis, summary_axis) = plt.subplots(
        1, 2, figsize=(13, 5), gridspec_kw={"width_ratios": [1.5, 1]}
    )
    labels = []
    max_cycles_by_run = []
    colors = plt.get_cmap("tab10").colors
    for index, (path, completions) in enumerate(results):
        ranks = sorted(completions)
        cycles = [completions[rank] for rank in ranks]
        if len(results) == 1:
            label = "Run"
        elif path.parent.name == "results":
            label = f"{path.parent.parent.name}/{path.stem}"
        elif path.parent.parent.name == "results":
            label = f"{path.parent.parent.parent.name}/{path.stem}"
        else:
            label = f"{path.parent.name}/{path.stem}"
        color = colors[index % len(colors)]
        rank_axis.plot(ranks, cycles, linewidth=1.5, label=label, color=color)
        labels.append(label)
        max_cycles_by_run.append(max(cycles))
        slowest_rank = max(completions, key=completions.get)
        print(
            f"{path}: {len(completions)} NPUs; "
            f"min={min(cycles)} cycles, max={max(cycles)} cycles "
            f"(slowest rank {slowest_rank})"
        )

    rank_axis.set_title("Finish time by NPU")
    rank_axis.set_xlabel("NPU rank")
    rank_axis.set_ylabel("Completion time (simulated cycles)")
    rank_axis.grid(True, axis="y", alpha=0.3)
    if len(results) > 1:
        rank_axis.legend(title="Example")

    bar_colors = [colors[index % len(colors)] for index in range(len(results))]
    bars = summary_axis.bar(labels, max_cycles_by_run, color=bar_colors)
    summary_axis.bar_label(bars, fmt="%.0f")
    summary_axis.set_title("Iteration completion")
    summary_axis.set_ylabel("Latest NPU completion (simulated cycles)")
    summary_axis.tick_params(
        axis="x", labelrotation=25 if len(results) > 1 else 0
    )
    summary_axis.grid(True, axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(output, dpi=160)
    print(f"Plot saved to {output}")


if __name__ == "__main__":
    main()
