#!/usr/bin/env python3
"""Compare two-rank ns-3 flow times with fixed-path bandwidth/latency estimates."""

import argparse
import csv
import heapq
import math
import re
import statistics
from pathlib import Path


MESSAGE_SIZES_BYTES = (64 * 1024, 1024 * 1024)
BASELINE_TOLERANCE = 0.05
FCT_TOLERANCE = 0.25
RTT_TOLERANCE_NS = 1.0
RATE_RE = re.compile(r"^([0-9.]+)Gbps$", re.IGNORECASE)
DELAY_RE = re.compile(r"^([0-9.]+)ms$", re.IGNORECASE)


def parse_topology(path: Path) -> dict[int, list[tuple[int, float, float]]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) < 3:
        raise ValueError(f"Incomplete ASTRA topology file: {path}")
    try:
        node_count, switch_count, link_count = (
            int(value) for value in lines[0].split()
        )
    except ValueError as error:
        raise ValueError(f"Invalid topology header in {path}") from error
    if node_count < 2 or switch_count < 1:
        raise ValueError(f"Calibration topology must contain two endpoints and a switch: {path}")
    if len(lines) != link_count + 2:
        raise ValueError(
            f"Topology declares {link_count} links but contains "
            f"{len(lines) - 2}: {path}"
        )

    graph: dict[int, list[tuple[int, float, float]]] = {
        node: [] for node in range(node_count)
    }
    for line_number, line in enumerate(lines[2:], start=3):
        fields = line.split()
        if len(fields) != 5:
            raise ValueError(f"Invalid topology link at {path}:{line_number}")
        source, destination = int(fields[0]), int(fields[1])
        rate_match = RATE_RE.fullmatch(fields[2])
        delay_match = DELAY_RE.fullmatch(fields[3])
        if not rate_match or not delay_match:
            raise ValueError(f"Unsupported rate or delay at {path}:{line_number}")
        rate_gbps, delay_ms = float(rate_match.group(1)), float(delay_match.group(1))
        if (
            source not in graph
            or destination not in graph
            or rate_gbps <= 0
            or delay_ms < 0
        ):
            raise ValueError(f"Invalid topology link at {path}:{line_number}")
        graph[source].append((destination, rate_gbps, delay_ms))
        graph[destination].append((source, rate_gbps, delay_ms))
    return graph


def shortest_path(
    graph: dict[int, list[tuple[int, float, float]]],
    source: int,
    destination: int,
) -> list[tuple[float, float]]:
    pending = [(0.0, source, [])]
    best: dict[int, float] = {}
    while pending:
        delay_ms, node, path = heapq.heappop(pending)
        if node == destination:
            return path
        if delay_ms >= best.get(node, math.inf):
            continue
        best[node] = delay_ms
        for neighbor, rate_gbps, edge_delay_ms in graph[node]:
            next_delay = delay_ms + edge_delay_ms
            if next_delay < best.get(neighbor, math.inf):
                heapq.heappush(
                    pending,
                    (
                        next_delay,
                        neighbor,
                        path + [(rate_gbps, edge_delay_ms)],
                    ),
                )
    raise ValueError(f"No route between calibration endpoints {source} and {destination}")


def predict_flow_fct_ns(
    path: list[tuple[float, float]],
    flow_bytes: int,
) -> float:
    if not path or flow_bytes <= 0:
        raise ValueError("Calibration route and flow size must be positive.")
    bottleneck_gbps = min(rate for rate, _ in path)
    propagation_ns = 2 * sum(delay_ms for _, delay_ms in path) * 1_000_000
    serialization_ns = flow_bytes * 8 / bottleneck_gbps
    return propagation_ns + serialization_ns


def read_flow_records(path: Path) -> list[dict]:
    records = []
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
            size_bytes = int(fields[4])
            completion_ns, baseline_ns = int(fields[6]), int(fields[7])
            if size_bytes <= 0 or completion_ns <= 0 or baseline_ns <= 0:
                raise ValueError(f"Invalid flow record in {path}:{line_number}")
            records.append(
                {
                    "flow_id": fields[2],
                    "source": fields[0],
                    "destination": fields[1],
                    "flow_bytes": size_bytes,
                    "observed_fct_ns": completion_ns,
                    "reported_baseline_ns": baseline_ns,
                }
            )
    if not records:
        raise ValueError(f"No flow records found in {path}")
    return records


def load_case(results_root: Path, message_size: int) -> tuple[list[dict], dict]:
    case_dir = results_root / f"bytes_{message_size}"
    config_dir = case_dir / "config"
    ns3_dir = case_dir / "ns3"
    graph = parse_topology(config_dir / "dragonfly_2_topology.txt")
    path = shortest_path(graph, 0, 1)
    round_trip_propagation_ns = (
        2 * sum(delay for _, delay in path) * 1_000_000
    )
    log_text = (ns3_dir / "ns3_fixed_path_calibration.log").read_text(
        encoding="utf-8"
    )
    rtt_match = re.search(r"\bmaxRtt=(\d+)\b", log_text)
    if not rtt_match:
        raise ValueError(f"Missing maxRtt in {ns3_dir}/ns3_fixed_path_calibration.log")
    logged_max_rtt_ns = float(rtt_match.group(1))
    records = read_flow_records(ns3_dir / "backend-output/flow_completion.txt")
    for record in records:
        record["message_size_bytes"] = message_size
        record["expected_fct_ns"] = predict_flow_fct_ns(
            path,
            record["flow_bytes"],
        )
        record["fct_error_percent"] = (
            100.0
            * (record["observed_fct_ns"] - record["expected_fct_ns"])
            / record["expected_fct_ns"]
        )
        record["baseline_error_percent"] = (
            100.0
            * (record["reported_baseline_ns"] - record["expected_fct_ns"])
            / record["expected_fct_ns"]
        )
    metadata = {
        "message_size_bytes": message_size,
        "path_hops": len(path),
        "round_trip_propagation_ns": round_trip_propagation_ns,
        "bottleneck_rate_gbps": min(rate for rate, _ in path),
        "logged_max_rtt_ns": logged_max_rtt_ns,
    }
    return records, metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--plot", type=Path, required=True)
    parser.add_argument("--analysis", type=Path, required=True)
    args = parser.parse_args()

    records = []
    metadata = []
    for message_size in MESSAGE_SIZES_BYTES:
        case_records, case_metadata = load_case(args.results_root, message_size)
        records.extend(case_records)
        metadata.append(case_metadata)

    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with args.csv.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axis = plt.subplots(figsize=(7, 6))
    expected = [row["expected_fct_ns"] for row in records]
    observed = [row["observed_fct_ns"] for row in records]
    baseline = [row["reported_baseline_ns"] for row in records]
    for message_size, color, label in (
        (min(MESSAGE_SIZES_BYTES), "#276FBF", "64 KiB"),
        (max(MESSAGE_SIZES_BYTES), "#F28E2B", "1 MiB"),
    ):
        selected = [
            row for row in records if row["message_size_bytes"] == message_size
        ]
        axis.scatter(
            [row["expected_fct_ns"] for row in selected],
            [row["reported_baseline_ns"] for row in selected],
            c=color,
            marker="x",
            alpha=0.8,
            label=f"{label} ASTRA baseline",
        )
        axis.scatter(
            [row["expected_fct_ns"] for row in selected],
            [row["observed_fct_ns"] for row in selected],
            c=color,
            marker="o",
            alpha=0.8,
            label=f"{label} ns-3 FCT",
        )
    upper = max(expected + observed + baseline)
    axis.plot([0, upper], [0, upper], color="black", linewidth=1, label="Analytical estimate")
    axis.set_xlabel("Predicted flow completion (ns)")
    axis.set_ylabel("Reported completion time (ns)")
    axis.set_title("Two-rank fixed-path timing calibration")
    axis.grid(alpha=0.25)
    axis.legend(fontsize=8)
    fig.tight_layout()
    args.plot.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.plot, dpi=180)
    plt.close(fig)

    lines = [
        "ASTRA ns-3 fixed-path calibration",
        "Traffic: two-rank Chakra all-reduce traces at 64 KiB and 1 MiB, "
        "over a fixed three-link Dragonfly path.",
        "Independent prediction per flow: twice the sum of configured "
        "one-way link propagation delays + flow serialization at the "
        "path bottleneck. ASTRA's maxRtt log value is checked against the "
        "derived round-trip propagation.",
        f"Pass criteria per message size: median absolute error <= "
        f"{BASELINE_TOLERANCE:.0%} for ASTRA's reported analytical baseline "
        f"and <= {FCT_TOLERANCE:.0%} for ns-3 FCT.",
        "",
    ]
    passed = True
    for item in metadata:
        case_records = [
            row
            for row in records
            if row["message_size_bytes"] == item["message_size_bytes"]
        ]
        fct_error = statistics.median(
            abs(row["fct_error_percent"]) for row in case_records
        )
        baseline_error = statistics.median(
            abs(row["baseline_error_percent"]) for row in case_records
        )
        case_passed = (
            abs(
                item["logged_max_rtt_ns"] - item["round_trip_propagation_ns"]
            )
            <= RTT_TOLERANCE_NS
            and baseline_error <= BASELINE_TOLERANCE * 100
            and fct_error <= FCT_TOLERANCE * 100
        )
        passed = passed and case_passed
        lines.append(
            f"{item['message_size_bytes']:,} byte all-reduce: "
            f"{len(case_records)} flows, {item['path_hops']} hops, "
            f"{item['round_trip_propagation_ns']:.1f} ns round-trip propagation, "
            f"logged maxRtt={item['logged_max_rtt_ns']:.1f} ns, "
            f"{item['bottleneck_rate_gbps']:g} Gbps bottleneck; "
            f"median absolute baseline error={baseline_error:.2f}%, "
            f"median absolute ns-3 FCT error={fct_error:.2f}%, "
            f"{'PASS' if case_passed else 'FAIL'}."
        )
    lines.extend(
        [
            "",
            "The looser ns-3 FCT tolerance covers packetization and protocol "
            "overhead omitted by the analytical estimate. This calibrates "
            "the configured packet-network path and timing, not optical loss, "
            "wavelength contention, or reconfiguration.",
        ]
    )
    args.analysis.parent.mkdir(parents=True, exist_ok=True)
    args.analysis.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    if not passed:
        raise SystemExit("ns-3 fixed-path calibration exceeded its tolerance.")


if __name__ == "__main__":
    main()
