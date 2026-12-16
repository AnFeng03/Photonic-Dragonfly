#!/usr/bin/env python3
"""Check the course ASTRA analytical examples against their documented results."""

import argparse
import csv
import re
from pathlib import Path


COMPLETION_RE = re.compile(r"\bsys\[(\d+)\]\s+finished,\s+(\d+)\s+cycles\b")
REFERENCES = {
    "ring_8npus_ring_allreduce": 64440,
    "switch_8npus_halvingDoubling": 59168,
    "fullyconnected_8npus_direct": 9240,
    "ring4_switch4_16npus": 42510,
}


def parse_completions(path: Path) -> dict[int, int]:
    completions: dict[int, int] = {}
    with path.open(encoding="utf-8", errors="replace") as log:
        for line in log:
            match = COMPLETION_RE.search(line)
            if match:
                completions[int(match.group(1))] = int(match.group(2))
    if not completions:
        raise ValueError(f"No ASTRA completion records found in {path}")
    return completions


def compare_reference(case: str, expected: int, observed: int) -> dict:
    difference = observed - expected
    error_percent = 100.0 * difference / expected
    return {
        "case": case,
        "reference_cycles": expected,
        "observed_cycles": observed,
        "difference_cycles": difference,
        "error_percent": error_percent,
        "within_1_percent": abs(error_percent) <= 1.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--plot", type=Path, required=True)
    args = parser.parse_args()

    rows = []
    for case, expected in REFERENCES.items():
        completions = parse_completions(args.results_dir / f"{case}.log")
        if 0 not in completions:
            raise ValueError(f"No rank-0 completion record in {case}.log")
        observed = completions[0]
        rows.append(compare_reference(case, expected, observed))
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with args.csv.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(
            output,
            fieldnames=rows[0].keys(),
        )
        writer.writeheader()
        writer.writerows(rows)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    positions = range(len(rows))
    fig, axis = plt.subplots(figsize=(10, 5.5))
    width = 0.36
    reference_bars = axis.bar(
        [position - width / 2 for position in positions],
        [row["reference_cycles"] for row in rows],
        width,
        label="Documented reference",
        color="#777777",
    )
    observed_bars = axis.bar(
        [position + width / 2 for position in positions],
        [row["observed_cycles"] for row in rows],
        width,
        label="Reproduced",
        color="#276FBF",
    )
    axis.bar_label(reference_bars, fmt="%.0f", fontsize=8, padding=2)
    axis.bar_label(observed_bars, fmt="%.0f", fontsize=8, padding=2)
    axis.set_xticks(list(positions), [row["case"] for row in rows], rotation=15)
    axis.set_ylabel("ASTRA completion time (simulated cycles)")
    axis.set_title("Reproducing documented ASTRA analytical examples")
    axis.grid(axis="y", alpha=0.25)
    axis.legend()
    fig.text(
        0.5,
        0.01,
        "Reference values are the saved course-starter outputs in work/astra-sim/README.md.",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    args.plot.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.plot, dpi=180)

    matched = all(row["within_1_percent"] for row in rows)
    for row in rows:
        print(
            f"{row['case']}: reference={row['reference_cycles']} cycles, "
            f"observed={row['observed_cycles']} cycles, "
            f"error={row['error_percent']:+.2f}%"
        )
    if not matched:
        raise SystemExit(
            "At least one analytical example differs from its documented "
            "reference by more than 1%; inspect the calibration CSV."
        )


if __name__ == "__main__":
    main()
