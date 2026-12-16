#!/usr/bin/env python3
"""Analyze the separate a=16 link-rate/global-delay crossover sweep."""

import argparse
import csv
import json
import math
from pathlib import Path

from analyze_sensitivity import find_crossover, parse_completions


RATE_LEVELS = (
    ("003125", 0.03125),
    ("0125", 0.125),
)
DELAY_LEVELS = (("001", 1.0), ("010", 10.0))
TRANSCEIVER_ENERGY_FJ_PER_BIT = 259
REFINEMENT_RATE = ("0120", 0.12)
REFINEMENT_DELAY = ("001", 1.0)


def load_case(
    results_root: Path,
    rate_tag: str,
    rate_scale: float,
    delay_tag: str,
    delay_scale: float,
) -> dict:
    case_dir = results_root / f"rate_{rate_tag}_delay_{delay_tag}"
    photonic_dir = case_dir / "photonic"
    electrical_dir = results_root / f"electrical_rate_{rate_tag}"
    photonic_name = f"rate_delay_{rate_tag}_{delay_tag}_photonic"
    electrical_name = f"rate_delay_{rate_tag}_electrical"

    physical_report = json.loads(
        (photonic_dir / "config/ns3/physical_report.json").read_text(
            encoding="utf-8"
        )
    )
    scales = physical_report["sensitivity_scales"]
    if not math.isclose(scales["link_rate"], rate_scale):
        raise ValueError(f"Unexpected photonic link-rate scale in {case_dir}")
    if not math.isclose(scales["global_delay"], delay_scale):
        raise ValueError(f"Unexpected photonic delay scale in {case_dir}")

    electrical_report = json.loads(
        (electrical_dir / "ns3/electrical_report.json").read_text(
            encoding="utf-8"
        )
    )
    power_assumptions = electrical_report["photonic_power_sensitivity"]
    if not math.isclose(power_assumptions["link_rate_scale"], rate_scale):
        raise ValueError(f"Unexpected electrical power reference in {case_dir}")
    if not math.isclose(
        power_assumptions["optical_transceiver_energy_fj_per_bit"],
        TRANSCEIVER_ENERGY_FJ_PER_BIT,
    ):
        raise ValueError(f"Unexpected transceiver energy in {case_dir}")

    photonic_completions = parse_completions(
        photonic_dir / f"ns3/{photonic_name}.log"
    )
    electrical_completions = parse_completions(
        electrical_dir / f"ns3/{electrical_name}.log"
    )
    photonic_e2e = max(photonic_completions.values())
    electrical_e2e = max(electrical_completions.values())
    power = electrical_report["power_estimate"]

    return {
        "link_rate_scale": rate_scale,
        "photonic_link_rate_gbps": physical_report["link_rate_gbps"],
        "global_delay_scale": delay_scale,
        "photonic_global_delay_ns": (
            physical_report["link_delays_ms"]["between_group_switch"] * 1e6
        ),
        "photonic_e2e_iteration_cycles": photonic_e2e,
        "electrical_e2e_iteration_cycles": electrical_e2e,
        "photonic_speedup_vs_electrical": electrical_e2e / photonic_e2e,
        "photonic_e2e_advantage_percent": (
            100.0 * (electrical_e2e - photonic_e2e) / electrical_e2e
        ),
        "faster_fabric": (
            "photonic"
            if photonic_e2e < electrical_e2e
            else "electrical"
            if electrical_e2e < photonic_e2e
            else "tie"
        ),
        "electrical_rails": electrical_report["rails"],
        "electrical_link_rate_gbps": electrical_report[
            "aggregated_link_rate_gbps"
        ],
        "photonic_reference_power_kw": power["photonic_reference_power_kw"],
        "electrical_power_kw": power["total_power_kw"],
        "power_difference_percent": power["difference_from_photonic_percent"],
    }


def crossover_summaries(records: list[dict]) -> list[str]:
    by_rate = find_crossover(
        records,
        "link_rate_scale",
        "global_delay_scale",
    )
    by_delay = find_crossover(
        records,
        "global_delay_scale",
        "link_rate_scale",
    )
    return by_rate + by_delay


def load_sweep_records(results_root: Path, include_refinement: bool) -> list[dict]:
    records = [
        load_case(results_root, rate_tag, rate_scale, delay_tag, delay_scale)
        for delay_tag, delay_scale in DELAY_LEVELS
        for rate_tag, rate_scale in RATE_LEVELS
    ]
    if include_refinement:
        records.append(
            load_case(
                results_root,
                *REFINEMENT_RATE,
                *REFINEMENT_DELAY,
            )
        )
    records.sort(
        key=lambda row: (row["global_delay_scale"], row["link_rate_scale"])
    )
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--plot", type=Path, required=True)
    parser.add_argument("--analysis", type=Path, required=True)
    parser.add_argument(
        "--include-refinement",
        action="store_true",
        help="Include the additional 0.120x rate point at 1x delay",
    )
    args = parser.parse_args()

    records = load_sweep_records(args.results_root, args.include_refinement)
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with args.csv.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(
        1, len(DELAY_LEVELS), figsize=(11, 4.8), sharey=True
    )
    for axis, (_, delay_scale) in zip(axes, DELAY_LEVELS):
        selected = sorted(
            (row for row in records if row["global_delay_scale"] == delay_scale),
            key=lambda row: row["photonic_link_rate_gbps"],
        )
        axis.plot(
            [row["photonic_link_rate_gbps"] for row in selected],
            [row["photonic_speedup_vs_electrical"] for row in selected],
            marker="o",
        )
        axis.axhline(1.0, color="black", linestyle="--", linewidth=1)
        axis.set_xlabel("Photonic endpoint rate (Gb/s)")
        axis.set_title(f"Global delay {delay_scale:g}x")
        axis.grid(alpha=0.25)
    axes[0].set_ylabel("Photonic speedup vs. electrical (E2E cycles)")
    fig.suptitle("a=16 link-rate and global-delay sensitivity")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    args.plot.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.plot, dpi=180)
    plt.close(fig)

    sampled_rates = sorted({row["link_rate_scale"] for row in records})
    lines = [
        "Sensitivity analysis: a=16 photonic/electrical Dragonfly",
        "Parameters: photonic aggregate link-rate scale ("
        + ", ".join(f"{scale:g}x" for scale in sampled_rates)
        + ") and photonic global-link propagation-delay scale ("
        + ", ".join(f"{scale:g}x" for _, scale in DELAY_LEVELS)
        + ").",
        "Metric: latest-rank completion cycles for the same 1,024-rank "
        "synthetic transformer-style trace.",
        "Electrical rails are reselected to the nearest modeled photonic-power "
        "match at each link-rate point; each electrical result is reused "
        "across the photonic delay settings because the electrical config "
        "does not depend on photonic propagation delay. Transceiver energy "
        f"is fixed at {TRANSCEIVER_ENERGY_FJ_PER_BIT} fJ/bit.",
        "The 10x delay point is a latency stress case, not a measured "
        "deployment distance.",
        "",
    ]
    if args.include_refinement:
        lines[-1:-1] = [
            "The 0.120x refinement point was sampled only at 1x global delay.",
            "At 1x delay, the 0.120x and 0.125x samples have identical "
            "latest-rank cycles; treat the interpolation as a bracket "
            "estimate, not a validated linear response curve.",
        ]
    for row in records:
        lines.append(
            f"rate={row['link_rate_scale']:g}x "
            f"({row['photonic_link_rate_gbps']:g} Gb/s), "
            f"global delay={row['global_delay_scale']:g}x "
            f"({row['photonic_global_delay_ns']:g} ns): "
            f"photonic={row['photonic_e2e_iteration_cycles']:,} cycles, "
            f"electrical={row['electrical_e2e_iteration_cycles']:,} cycles, "
            f"speedup={row['photonic_speedup_vs_electrical']:.3f}x, "
            f"winner={row['faster_fabric']}, rails="
            f"{row['electrical_rails']}, "
            f"power delta={row['power_difference_percent']:+.2f}%."
        )
    crossovers = crossover_summaries(records)
    lines.extend(
        ["", *crossovers]
        if crossovers
        else [
            "",
            "No winner crossover occurred in the sampled points. Expand the "
            "parameter range before claiming a crossover.",
        ]
    )
    args.analysis.parent.mkdir(parents=True, exist_ok=True)
    args.analysis.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
