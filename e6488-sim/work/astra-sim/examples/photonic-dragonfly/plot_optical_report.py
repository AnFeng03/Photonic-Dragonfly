#!/usr/bin/env python3
"""Plot optical link budget and the bandwidth mapping used by ASTRA."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()

    report = json.loads(args.report.read_text(encoding="utf-8"))
    optical = report["model"]["optical"]
    bandwidth = report["astra_mapping"]
    fixed_db = optical["fixed_link_loss_db"]
    switch_db = optical["switch_loss_db"] * optical["worst_case_crossings"]
    fiber_db = max(
        0.0,
        optical["worst_case_loss_db"] - fixed_db - switch_db,
    )
    loss_budget_db = optical["launch_dbm_per_line"] - optical["rx_sensitivity_dbm"]
    margin_db = optical["worst_case_margin_db"]

    figure, (loss_axis, bandwidth_axis) = plt.subplots(
        1, 2, figsize=(12, 5), gridspec_kw={"width_ratios": [1.4, 1]}
    )
    left = 0.0
    components = (
        ("Fixed link", fixed_db, "#4C78A8"),
        ("Switches", switch_db, "#F58518"),
        ("Fiber", fiber_db, "#72B7B2"),
    )
    for label, value, color in components:
        loss_axis.barh(
            ["Worst path"], [value], left=left, label=f"{label}: {value:.2f} dB",
            color=color
        )
        left += value
    loss_axis.axvline(
        loss_budget_db,
        color="#B22222",
        linestyle="--",
        linewidth=2,
        label=f"Maximum loss: {loss_budget_db:.2f} dB",
    )
    loss_axis.set_xlabel("Optical path loss (dB)")
    loss_axis.set_title(f"Link budget (margin {margin_db:+.3f} dB)")
    loss_axis.legend(loc="lower right", fontsize=8)
    loss_axis.grid(axis="x", alpha=0.25)

    labels = ["Local tier", "Global tier"]
    values = [
        bandwidth["local_bandwidth_gbs_per_npu"],
        bandwidth["global_bandwidth_gbs_per_npu"],
    ]
    bars = bandwidth_axis.bar(labels, values, color=["#4C78A8", "#F58518"])
    bandwidth_axis.bar_label(bars, fmt="%.0f GB/s")
    bandwidth_axis.set_ylabel("Effective bandwidth (GB/s per NPU)")
    bandwidth_axis.set_title("ASTRA network inputs")
    bandwidth_axis.grid(axis="y", alpha=0.25)

    figure.suptitle("Photonic Dragonfly model inputs")
    figure.tight_layout()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(args.output, dpi=160)
    print(f"Optical plot saved to {args.output}")


if __name__ == "__main__":
    main()
