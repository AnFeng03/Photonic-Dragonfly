#!/usr/bin/env python3
"""Compare matched-workload photonic/electrical sensitivity runs."""

import argparse
import csv
import json
import math
import re
from pathlib import Path


COMPLETION_RE = re.compile(r"\bsys\[(\d+)\]\s+finished,\s+(\d+)\s+cycles\b")
RATE_LEVELS = (("0125", 0.125), ("0250", 0.25))
ENERGY_LEVELS_FJ = (259, 5000)


def parse_completions(path: Path) -> dict[int, int]:
    completions: dict[int, int] = {}
    with path.open(encoding="utf-8", errors="replace") as log:
        for line in log:
            match = COMPLETION_RE.search(line)
            if match:
                completions[int(match.group(1))] = int(match.group(2))
    if set(completions) != set(range(1024)):
        raise ValueError(
            f"{path} must contain completion records for all 1,024 ranks."
        )
    return completions


def load_case(results_root: Path, rate_tag: str, rate_scale: float, energy_fj: int) -> dict:
    energy_tag = f"{energy_fj:04d}"
    case_dir = results_root / f"rate_{rate_tag}_energy_{energy_tag}"
    photonic_name = f"sensitivity_rate_{rate_tag}_energy_{energy_tag}_photonic"
    electrical_name = f"sensitivity_rate_{rate_tag}_energy_{energy_tag}_electrical"
    photonic_dir = case_dir / "photonic"
    electrical_dir = case_dir / "electrical"

    physical_report = json.loads(
        (photonic_dir / "config/ns3/physical_report.json").read_text(
            encoding="utf-8"
        )
    )
    if not math.isclose(
        physical_report["sensitivity_scales"]["link_rate"], rate_scale
    ):
        raise ValueError(f"Unexpected photonic link-rate scale in {case_dir}")

    electrical_report = json.loads(
        (electrical_dir / "ns3/electrical_report.json").read_text(
            encoding="utf-8"
        )
    )
    assumptions = electrical_report["photonic_power_sensitivity"]
    if not math.isclose(assumptions["link_rate_scale"], rate_scale):
        raise ValueError(f"Unexpected electrical reference rate in {case_dir}")
    if not math.isclose(
        assumptions["optical_transceiver_energy_fj_per_bit"], energy_fj
    ):
        raise ValueError(f"Unexpected transceiver energy in {case_dir}")

    photonic = parse_completions(
        photonic_dir / f"ns3/{photonic_name}.log"
    )
    electrical = parse_completions(
        electrical_dir / f"ns3/{electrical_name}.log"
    )
    photonic_e2e = max(photonic.values())
    electrical_e2e = max(electrical.values())
    photonic_advantage_percent = (
        100.0 * (electrical_e2e - photonic_e2e) / electrical_e2e
    )
    power = electrical_report["power_estimate"]

    return {
        "link_rate_scale": rate_scale,
        "photonic_link_rate_gbps": physical_report["link_rate_gbps"],
        "optical_transceiver_energy_fj_per_bit": energy_fj,
        "photonic_e2e_iteration_cycles": photonic_e2e,
        "electrical_e2e_iteration_cycles": electrical_e2e,
        "photonic_speedup_vs_electrical": electrical_e2e / photonic_e2e,
        "photonic_e2e_advantage_percent": photonic_advantage_percent,
        "faster_fabric": (
            "photonic"
            if photonic_e2e < electrical_e2e
            else "electrical"
            if electrical_e2e < photonic_e2e
            else "tie"
        ),
        "electrical_rails": electrical_report["rails"],
        "photonic_reference_power_kw": power["photonic_reference_power_kw"],
        "electrical_power_kw": power["total_power_kw"],
        "power_difference_percent": power["difference_from_photonic_percent"],
    }


def find_crossover(records: list[dict], varying_key: str, group_key: str) -> list[str]:
    crossovers = []
    groups = sorted({record[group_key] for record in records})
    for group in groups:
        selected = sorted(
            (record for record in records if record[group_key] == group),
            key=lambda record: record[varying_key],
        )
        for lower, upper in zip(selected, selected[1:]):
            if lower["faster_fabric"] == upper["faster_fabric"]:
                continue
            x1, x2 = lower[varying_key], upper[varying_key]
            y1 = lower["photonic_speedup_vs_electrical"]
            y2 = upper["photonic_speedup_vs_electrical"]
            threshold = x1 + (1.0 - y1) * (x2 - x1) / (y2 - y1)
            crossovers.append(
                f"At {group_key}={group}, winner changes between "
                f"{varying_key}={x1:g} ({lower['faster_fabric']}) and "
                f"{varying_key}={x2:g} ({upper['faster_fabric']}); "
                f"linear estimate of equal E2E time: {threshold:.4g}."
            )
    return crossovers


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--plot", type=Path, required=True)
    parser.add_argument("--analysis", type=Path, required=True)
    args = parser.parse_args()

    records = [
        load_case(args.results_root, rate_tag, rate_scale, energy_fj)
        for energy_fj in ENERGY_LEVELS_FJ
        for rate_tag, rate_scale in RATE_LEVELS
    ]
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with args.csv.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)

    matrix = [
        [
            next(
                record["photonic_e2e_advantage_percent"]
                for record in records
                if record["optical_transceiver_energy_fj_per_bit"] == energy
                and math.isclose(record["link_rate_scale"], rate_scale)
            )
            for _, rate_scale in RATE_LEVELS
        ]
        for energy in ENERGY_LEVELS_FJ
    ]
    extent = max(1.0, max(abs(value) for row in matrix for value in row))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axis = plt.subplots(figsize=(8, 5.5))
    image = axis.imshow(
        matrix,
        cmap="RdYlGn",
        aspect="auto",
        vmin=-extent,
        vmax=extent,
    )
    axis.set_xticks(
        range(len(RATE_LEVELS)),
        [f"{scale:g}x" for _, scale in RATE_LEVELS],
    )
    axis.set_yticks(
        range(len(ENERGY_LEVELS_FJ)),
        [f"{energy / 1000:g} pJ/bit" for energy in ENERGY_LEVELS_FJ],
    )
    axis.set_xlabel("Photonic aggregate link-rate scale")
    axis.set_ylabel("Optical transceiver energy used for power matching")
    axis.set_title("Photonic vs electrical end-to-end iteration completion")
    for row, energy in enumerate(ENERGY_LEVELS_FJ):
        for column, (_, rate_scale) in enumerate(RATE_LEVELS):
            record = next(
                item
                for item in records
                if item["optical_transceiver_energy_fj_per_bit"] == energy
                and math.isclose(item["link_rate_scale"], rate_scale)
            )
            advantage = record["photonic_e2e_advantage_percent"]
            winner = record["faster_fabric"]
            result_text = (
                "Tie"
                if winner == "tie"
                else f"{winner.title()} faster\n{abs(advantage):.1f}%"
            )
            axis.text(
                column,
                row,
                f"{result_text}\n"
                f"{record['photonic_speedup_vs_electrical']:.3f}x",
                ha="center",
                va="center",
                fontsize=9,
            )
    fig.colorbar(
        image,
        ax=axis,
        label="Photonic E2E time reduction vs electrical (%)",
    )
    fig.text(
        0.5,
        0.01,
        "Metric: latest-rank completion cycles for the same 1,024-rank trace. "
        "Electrical rails are reselected to the nearest modeled photonic power.",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    args.plot.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.plot, dpi=180)

    bandwidth_crossovers = find_crossover(
        records,
        "link_rate_scale",
        "optical_transceiver_energy_fj_per_bit",
    )
    energy_crossovers = find_crossover(
        records,
        "optical_transceiver_energy_fj_per_bit",
        "link_rate_scale",
    )
    lines = [
        "Sensitivity analysis: photonic/electrical Dragonfly",
        "End-to-end metric: latest-rank ASTRA completion cycles for the same "
        "1,024-rank synthetic transformer-style trace.",
        "Design parameters: photonic aggregate link rate (0.125x, 0.25x) and "
        "optical transceiver energy (259, 5000 fJ/bit).",
        "The 5000 fJ/bit point is a high-energy stress assumption, not a "
        "validated device specification.",
        "At each point, electrical rails are reselected to the nearest "
        "estimated photonic-power match; this remains an estimate, not "
        "measured power.",
        "",
    ]
    for record in records:
        lines.append(
            f"rate={record['link_rate_scale']:g}x, "
            f"energy={record['optical_transceiver_energy_fj_per_bit']} fJ/bit: "
            f"photonic={record['photonic_e2e_iteration_cycles']:,} cycles, "
            f"electrical={record['electrical_e2e_iteration_cycles']:,} cycles, "
            f"speedup={record['photonic_speedup_vs_electrical']:.3f}x, "
            f"winner={record['faster_fabric']}, rails="
            f"{record['electrical_rails']}, power delta="
            f"{record['power_difference_percent']:+.2f}%."
        )
    lines.append("")
    crossovers = bandwidth_crossovers + energy_crossovers
    lines.extend(
        crossovers
        if crossovers
        else [
            "No winner crossover occurred inside the tested 2x2 matrix; "
            "the sampled range does not locate a change in outcome."
        ]
    )
    lines.extend(
        [
            "",
            "Interpretation: link-rate changes affect packet serialization "
            "capacity; transceiver energy changes the estimated photonic "
            "power and therefore the selected electrical rail count. ASTRA "
            "does not model optical attenuation, wavelength contention, or "
            "OCS reconfiguration, so those effects cannot explain packet "
            "completion differences in this sweep.",
        ]
    )
    args.analysis.parent.mkdir(parents=True, exist_ok=True)
    args.analysis.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
