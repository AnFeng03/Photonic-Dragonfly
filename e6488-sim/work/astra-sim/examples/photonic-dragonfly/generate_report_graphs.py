#!/usr/bin/env python3
"""Generate cross-topology comparison plots and a CSV from completed suite runs."""

import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


EXAMPLE_DIR = Path(__file__).resolve().parent
ASTRA_ROOT = EXAMPLE_DIR.parents[1]
RUNS_DIR = EXAMPLE_DIR / "runs"
GRAPH_DIR = ASTRA_ROOT / "graphs"
sys.path.insert(0, str(ASTRA_ROOT))

from plot_astra_log import parse_log
from plot_flow_completion import parse_flow_completion


CASES = (
    {
        "topology": "Original",
        "fabric": "Photonic",
        "shape": "p=4,a=8,h=4,g=32",
        "folder": "synthetic-transformer-1024-radix64-ns3",
        "tag": "report-run",
        "log": "photonic_radix64.log",
        "optical": True,
    },
    {
        "topology": "Original",
        "fabric": "Electrical",
        "shape": "p=4,a=8,h=4,g=32",
        "folder": "electrical-dragonfly-1024-radix64-ns3",
        "tag": "report-run",
        "log": "electrical_radix64.log",
        "electrical": True,
    },
    {
        "topology": "a=2",
        "fabric": "Photonic",
        "shape": "p=32,a=2,h=30,g=16",
        "folder": "synthetic-transformer-1024-radix64-multirouter-ns3",
        "tag": "report-p32-a2-h30",
        "log": "photonic_radix64_multirouter.log",
        "optical": True,
    },
    {
        "topology": "a=2",
        "fabric": "Electrical",
        "shape": "p=32,a=2,h=30,g=16",
        "folder": "electrical-dragonfly-1024-radix64-multirouter-ns3",
        "tag": "report-p32-a2-h30",
        "log": "electrical_radix64_multirouter.log",
        "electrical": True,
    },
    {
        "topology": "a=16",
        "fabric": "Photonic",
        "shape": "p=32,a=16,h=16,g=2",
        "folder": "synthetic-transformer-1024-radix64-a16-ns3",
        "tag": "report-p32-a16-h16",
        "log": "photonic_radix64_a16.log",
        "optical": True,
    },
    {
        "topology": "a=16",
        "fabric": "Electrical",
        "shape": "p=32,a=16,h=16,g=2",
        "folder": "electrical-dragonfly-1024-radix64-a16-ns3",
        "tag": "report-p32-a16-h16",
        "log": "electrical_radix64_a16.log",
        "electrical": True,
    },
)


def load_case(case: dict) -> dict:
    output_dir = RUNS_DIR / case["folder"] / "results" / case["tag"]
    ns3_dir = output_dir / "ns3"
    completions = parse_log(ns3_dir / case["log"])
    if len(completions) != 1024:
        raise ValueError(
            f"{case['topology']} {case['fabric']} has {len(completions)} "
            "completion records; expected 1,024."
        )

    flow_file = ns3_dir / "backend-output" / "flow_completion.txt"
    _, fct_ms, slowdowns = parse_flow_completion(flow_file)
    completion_cycles = np.asarray(list(completions.values()), dtype=np.int64)
    slowest_rank = max(completions, key=completions.get)
    row = {
        **case,
        "completion_count": len(completions),
        "completion_min": int(completion_cycles.min()),
        "completion_median": float(np.median(completion_cycles)),
        "completion_p95": float(np.percentile(completion_cycles, 95)),
        "completion_max": int(completion_cycles.max()),
        "slowest_rank": slowest_rank,
        "flow_count": len(slowdowns),
        "fct_ms_p50": float(np.percentile(fct_ms, 50)),
        "fct_ms_p95": float(np.percentile(fct_ms, 95)),
        "fct_ms_p99": float(np.percentile(fct_ms, 99)),
        "slowdown_p50": float(np.percentile(slowdowns, 50)),
        "slowdown_p95": float(np.percentile(slowdowns, 95)),
        "slowdown_p99": float(np.percentile(slowdowns, 99)),
        "slowdown_max": float(max(slowdowns)),
        "optical_margin_db": "",
        "optical_closes": "",
        "photonic_link_rate_gbps": "",
        "rails": "",
        "link_rate_gbps": "",
        "power_kw": "",
        "photonic_reference_power_kw": "",
        "power_difference_percent": "",
        "photonic_e2e_speedup_vs_electrical": "",
        "photonic_e2e_time_change_percent": "",
        "e2e_winner": "",
    }

    if case.get("optical"):
        report = json.loads((output_dir / "optical_report.json").read_text())
        optical = report["model"]["optical"]
        row["optical_margin_db"] = optical["worst_case_margin_db"]
        row["optical_closes"] = optical["link_closes_for_all_pairs"]
        row["photonic_link_rate_gbps"] = report["model"]["bandwidth"][
            "per_endpoint_gbps"
        ]
    if case.get("electrical"):
        report = json.loads((ns3_dir / "electrical_report.json").read_text())
        power = report["power_estimate"]
        row["rails"] = report["rails"]
        row["link_rate_gbps"] = report["aggregated_link_rate_gbps"]
        row["power_kw"] = power["total_power_kw"]
        row["photonic_reference_power_kw"] = power["photonic_reference_power_kw"]
        row["power_difference_percent"] = power["difference_from_photonic_percent"]
    return row


def plot_completion(rows: list[dict]) -> None:
    topologies = ["Original", "a=2", "a=16"]
    positions = np.arange(len(topologies))
    width = 0.34
    fig, axis = plt.subplots(figsize=(9, 5.5))
    for offset, fabric, color in (
        (-width / 2, "Photonic", "#276FBF"),
        (width / 2, "Electrical", "#F28E2B"),
    ):
        selected = [
            next(
                row for row in rows
                if row["topology"] == topology and row["fabric"] == fabric
            )
            for topology in topologies
        ]
        values = [row["completion_max"] / 1e6 for row in selected]
        bars = axis.bar(positions + offset, values, width, label=fabric, color=color)
        axis.bar_label(bars, fmt="%.3f", padding=3, fontsize=8)
    axis.set_xticks(positions, topologies)
    axis.set_ylabel("Slowest-rank completion (million simulated cycles)")
    axis.set_title("ASTRA-Sim iteration completion by topology and fabric")
    axis.grid(axis="y", alpha=0.25)
    axis.legend()
    link_rates = []
    for topology in topologies:
        photonic = next(
            row for row in rows
            if row["topology"] == topology and row["fabric"] == "Photonic"
        )
        electrical = next(
            row for row in rows
            if row["topology"] == topology and row["fabric"] == "Electrical"
        )
        link_rates.append(
            f"{topology}: photo {float(photonic['photonic_link_rate_gbps']) / 1000:.3f} "
            f"Tb/s, electrical {float(electrical['link_rate_gbps']) / 1000:.3f} "
            f"Tb/s ({electrical['rails']} rails)"
        )
    fig.text(0.5, 0.01, "; ".join(link_rates), ha="center", fontsize=8)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(GRAPH_DIR / "report_iteration_comparison.png", dpi=200)
    plt.close(fig)


def plot_flow_tails(rows: list[dict]) -> None:
    topologies = ["Original", "a=2", "a=16"]
    positions = np.arange(len(topologies))
    width = 0.34
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
    for axis, percentile in zip(axes, (95, 99)):
        for offset, fabric, color in (
            (-width / 2, "Photonic", "#276FBF"),
            (width / 2, "Electrical", "#F28E2B"),
        ):
            selected = [
                next(
                    row for row in rows
                    if row["topology"] == topology and row["fabric"] == fabric
                )
                for topology in topologies
            ]
            values = [row[f"slowdown_p{percentile}"] for row in selected]
            bars = axis.bar(
                positions + offset, values, width, label=fabric, color=color
            )
            axis.bar_label(bars, fmt="%.2f", padding=2, fontsize=8)
        axis.set_xticks(positions, topologies)
        axis.set_title(f"p{percentile} flow slowdown")
        axis.set_ylabel("FCT / isolated-path baseline")
        axis.grid(axis="y", alpha=0.25)
    axes[0].legend()
    fig.suptitle("Flow-completion slowdown tails across all 1,024-rank runs")
    fig.tight_layout()
    fig.savefig(GRAPH_DIR / "report_flow_slowdown_comparison.png", dpi=200)
    plt.close(fig)


def plot_optical_margin(rows: list[dict]) -> None:
    photonic = [row for row in rows if row["fabric"] == "Photonic"]
    labels = [row["topology"] for row in photonic]
    margins = [row["optical_margin_db"] for row in photonic]
    colors = ["#B22222" if margin < 0 else "#2E8B57" for margin in margins]
    fig, axis = plt.subplots(figsize=(8, 5))
    bars = axis.bar(labels, margins, color=colors, width=0.58)
    axis.axhline(0, color="black", linewidth=1)
    axis.bar_label(bars, labels=[f"{margin:+.3f} dB" for margin in margins], padding=4)
    axis.set_ylabel("Worst-case optical link-budget margin (dB)")
    axis.set_title("Modeled optical feasibility (separate from ASTRA packet results)")
    axis.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(GRAPH_DIR / "report_optical_margin_comparison.png", dpi=200)
    plt.close(fig)


def add_e2e_comparisons(rows: list[dict]) -> None:
    for topology in ("Original", "a=2", "a=16"):
        photonic = next(
            row
            for row in rows
            if row["topology"] == topology and row["fabric"] == "Photonic"
        )
        electrical = next(
            row
            for row in rows
            if row["topology"] == topology and row["fabric"] == "Electrical"
        )
        photonic_cycles = photonic["completion_max"]
        electrical_cycles = electrical["completion_max"]
        speedup = electrical_cycles / photonic_cycles
        time_change = (
            100.0 * (photonic_cycles - electrical_cycles) / electrical_cycles
        )
        winner = (
            "photonic"
            if photonic_cycles < electrical_cycles
            else "electrical"
            if electrical_cycles < photonic_cycles
            else "tie"
        )
        for row in (photonic, electrical):
            row["photonic_e2e_speedup_vs_electrical"] = speedup
            row["photonic_e2e_time_change_percent"] = time_change
            row["e2e_winner"] = winner


def plot_e2e_advantage(rows: list[dict]) -> None:
    topologies = ["Original", "a=2", "a=16"]
    selected = [
        next(
            row for row in rows
            if row["topology"] == topology and row["fabric"] == "Photonic"
        )
        for topology in topologies
    ]
    values = [
        row["photonic_e2e_time_change_percent"] for row in selected
    ]
    colors = ["#276FBF" if value < 0 else "#F28E2B" for value in values]
    fig, axis = plt.subplots(figsize=(8, 5))
    bars = axis.bar(topologies, values, color=colors, width=0.58)
    axis.axhline(0, color="black", linewidth=1)
    axis.bar_label(bars, labels=[f"{value:+.2f}%" for value in values], padding=4)
    axis.set_ylabel("Photonic E2E time change vs electrical (%)")
    axis.set_title("Paired slowest-rank completion on the same workload")
    axis.grid(axis="y", alpha=0.25)
    fig.text(
        0.5,
        0.01,
        "Negative means photonic completes sooner. Metric: latest-rank "
        "completion cycles; power-match accuracy and optical feasibility "
        "are reported separately.",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(GRAPH_DIR / "report_e2e_advantage.png", dpi=200)
    plt.close(fig)


def write_performance_analysis(rows: list[dict]) -> None:
    photonic_rows = [row for row in rows if row["fabric"] == "Photonic"]
    lines = [
        "Paired end-to-end performance analysis",
        "Metric: latest-rank completion cycles for the same synthetic "
        "1,024-rank transformer-style workload within each topology.",
        "",
    ]
    for photonic in photonic_rows:
        electrical = next(
            row
            for row in rows
            if row["topology"] == photonic["topology"]
            and row["fabric"] == "Electrical"
        )
        p_cycles = photonic["completion_max"]
        e_cycles = electrical["completion_max"]
        p_rate = float(photonic["photonic_link_rate_gbps"])
        e_rate = float(electrical["link_rate_gbps"])
        power_delta = float(electrical["power_difference_percent"])
        lines.append(
            f"{photonic['topology']} ({photonic['shape']}): "
            f"photonic={p_cycles:,} cycles, electrical={e_cycles:,} cycles; "
            f"photonic/electrical speedup="
            f"{photonic['photonic_e2e_speedup_vs_electrical']:.3f}x, "
            f"photonic time change="
            f"{photonic['photonic_e2e_time_change_percent']:+.2f}%, "
            f"winner={photonic['e2e_winner']}."
        )
        lines.append(
            f"  Modeled aggregate endpoint rate: photonic={p_rate:,.0f} Gb/s, "
            f"electrical={e_rate:,.0f} Gb/s ({p_rate / e_rate:.2f}x); "
            f"electrical estimated-power difference={power_delta:+.2f}%."
        )
        margin = float(photonic["optical_margin_db"])
        if margin < 0:
            lines.append(
                f"  Feasibility limit: photonic link budget is open by "
                f"{abs(margin):.3f} dB, so its packet result is not a feasible "
                "photonic implementation."
            )
        elif margin == 0:
            lines.append(
                "  Feasibility limit: modeled optical margin is 0 dB; no "
                "additional link-budget margin is available."
            )
    lines.extend(
        [
            "",
            "Interpretation limits: each pair holds workload and Dragonfly "
            "shape fixed, but does not equalize aggregate bandwidth or "
            "per-hop latency. The completion difference therefore combines "
            "serialization, modeled latency, and packet queueing; it is not "
            "an isolated optical-medium effect. The optical model separately "
            "checks loss budget, while ASTRA ns-3 does not simulate optical "
            "attenuation, wavelength contention, or OCS reconfiguration. "
            "Use the flow-tail plots and physical reports to discuss "
            "contention and modeled assumptions; do not treat estimated "
            "power as measured power.",
        ]
    )
    (GRAPH_DIR / "report_performance_analysis.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def write_metrics(rows: list[dict]) -> None:
    columns = (
        "topology", "fabric", "shape", "completion_count", "completion_min",
        "completion_median", "completion_p95", "completion_max", "slowest_rank",
        "flow_count", "fct_ms_p50", "fct_ms_p95", "fct_ms_p99",
        "slowdown_p50", "slowdown_p95", "slowdown_p99", "slowdown_max",
        "optical_margin_db", "optical_closes", "photonic_link_rate_gbps",
        "rails", "link_rate_gbps",
        "power_kw", "photonic_reference_power_kw", "power_difference_percent",
        "photonic_e2e_speedup_vs_electrical",
        "photonic_e2e_time_change_percent", "e2e_winner",
    )
    with (GRAPH_DIR / "report_metrics.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        writer.writerows({column: row[column] for column in columns} for row in rows)


def main() -> None:
    GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    rows = [load_case(case) for case in CASES]
    add_e2e_comparisons(rows)
    plot_completion(rows)
    plot_flow_tails(rows)
    plot_optical_margin(rows)
    plot_e2e_advantage(rows)
    write_metrics(rows)
    write_performance_analysis(rows)
    for filename in (
        "report_iteration_comparison.png",
        "report_flow_slowdown_comparison.png",
        "report_optical_margin_comparison.png",
        "report_e2e_advantage.png",
        "report_metrics.csv",
        "report_performance_analysis.txt",
    ):
        print(GRAPH_DIR / filename)


if __name__ == "__main__":
    main()
