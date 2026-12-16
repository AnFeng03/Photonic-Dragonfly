#!/usr/bin/env python3
"""Plot worst-case optical link margin from the model's radix sweep CSV."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("sweep_csv", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()

    with args.sweep_csv.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    if not rows:
        raise ValueError(f"No radix results found in {args.sweep_csv}")

    radices = [int(row["radix"]) for row in rows]
    margins = [float(row["worst_margin_db"]) for row in rows]
    colors = ["#2E8B57" if margin >= 0 else "#C0392B" for margin in margins]

    figure, axis = plt.subplots(figsize=(8, 5))
    bars = axis.bar([str(radix) for radix in radices], margins, color=colors)
    axis.axhline(0, color="black", linewidth=1.2)
    for bar, row, margin in zip(bars, rows, margins):
        crossings = row["worst_switches_crossed"]
        offset = 0.12 if margin >= 0 else -0.22
        axis.text(
            bar.get_x() + bar.get_width() / 2,
            margin + offset,
            f"{margin:+.2f} dB\n{crossings} crossings",
            ha="center",
            va="bottom" if margin >= 0 else "top",
            fontsize=9,
        )
    axis.set_xlabel("Benes switch radix")
    axis.set_ylabel("Worst-case optical margin (dB)")
    axis.set_title("Link closure by radix (1,024 GPUs + 64 memory endpoints)")
    axis.grid(axis="y", alpha=0.25)
    figure.tight_layout()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(args.output, dpi=160)
    print(f"Radix sweep plot saved to {args.output}")


if __name__ == "__main__":
    main()
