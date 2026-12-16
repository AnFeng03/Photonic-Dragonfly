#!/usr/bin/env python3
"""Generate an ASTRA ns-3 physical Dragonfly from the optical model."""

import argparse
import json
import math
import os
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
WORK_ROOT = HERE.parents[2]
OPTICAL_MODEL_DIR = WORK_ROOT / "optical-model"
sys.path.insert(0, str(OPTICAL_MODEL_DIR))

import optical_dragonfly_sim as optical


# ASTRA propagation delays stay separate from the optical model's 0.05 dB stage.
ASTRA_FIBER_LENGTHS_M = {
    "endpoint": 2.0,
    "local": 3.0,
    "global": 30.0,
}


def apply_sensitivity_overrides(
    link_rate_gbps: int,
    global_delay_ms: float,
    link_rate_scale: float,
    global_delay_scale: float,
) -> tuple[int, float]:
    scales = (link_rate_scale, global_delay_scale)
    if not all(math.isfinite(scale) and scale > 0 for scale in scales):
        raise ValueError("Sensitivity scales must be finite and greater than zero.")
    scaled_rate = int(round(link_rate_gbps * link_rate_scale))
    if scaled_rate <= 0:
        raise ValueError("Scaled link rate must be at least 1 Gbps.")
    return scaled_rate, global_delay_ms * global_delay_scale


def write_topology(
    path: Path,
    gpus: int,
    design: optical.DragonflyDesign,
    link_rate_gbps: int,
    endpoint_delay_ms: float,
    local_delay_ms: float,
    global_delay_ms: float,
) -> dict[str, int]:
    local_links, global_links = optical.build_topology(design)
    switch_count = design.switches
    switch_base = gpus
    links: list[tuple[int, int, float]] = []

    for rank in range(gpus):
        group = rank // (design.p * design.a)
        within_group = rank % (design.p * design.a)
        switch = group * design.a + within_group // design.p
        links.append((rank, switch_base + switch, endpoint_delay_ms))

    links.extend(
        (switch_base + src, switch_base + dst, local_delay_ms)
        for src, dst in local_links
    )
    links.extend(
        (switch_base + src, switch_base + dst, global_delay_ms)
        for src, dst in global_links
    )

    if len({(min(src, dst), max(src, dst)) for src, dst, _ in links}) != len(links):
        raise ValueError(
            "The generated physical topology contains parallel switch links, "
            "which the ASTRA ns-3 topology file cannot encode as separate edges."
        )

    expected_hosts = gpus
    expected_switches = switch_count
    expected_links = gpus + len(local_links) + len(global_links)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as topology:
        topology.write(f"{expected_hosts + expected_switches} {switch_count} {expected_links}\n")
        topology.write(" ".join(str(switch_base + i) for i in range(switch_count)) + "\n")
        for src, dst, delay_ms in links:
            topology.write(
                f"{src} {dst} {link_rate_gbps}Gbps {delay_ms:.8f}ms 0\n"
            )

    return {
        "gpu_endpoints": expected_hosts,
        "switches": expected_switches,
        "physical_links": expected_links,
        "local_switch_links": len(local_links),
        "global_switch_links": len(global_links),
    }


def replace_config_values(template: str, values: dict[str, str]) -> str:
    found: set[str] = set()
    output = []
    for line in template.splitlines():
        parts = line.split()
        if parts and parts[0] in values:
            key = parts[0]
            output.append(f"{key} {values[key]}")
            found.add(key)
        else:
            output.append(line)
    missing = set(values) - found
    if missing:
        raise ValueError(
            "The ASTRA ns-3 config template is missing expected keys: "
            + ", ".join(sorted(missing))
        )
    return "\n".join(output) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a physical Dragonfly topology for ASTRA's ns-3 backend."
    )
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=HERE / "runs/full-1024-ns3/results/config/ns3",
        help="Output directory for generated topology and ns-3 settings",
    )
    parser.add_argument("--results-dir", type=Path, required=True)
    parser.add_argument("--gpus", type=int, default=1024)
    parser.add_argument("--planes", type=int, default=16)
    parser.add_argument("--radix", type=int, default=128)
    parser.add_argument("--p", type=int, default=64)
    parser.add_argument("--a", type=int, default=1)
    parser.add_argument("--h", type=int, default=15)
    parser.add_argument(
        "--link-rate-scale",
        type=float,
        default=1.0,
        help="Scale all ASTRA packet-link rates without changing the optical budget",
    )
    parser.add_argument(
        "--global-delay-scale",
        type=float,
        default=1.0,
        help="Scale ASTRA global-link propagation delay without changing optical loss",
    )
    parser.add_argument(
        "--allow-optical-budget-failure",
        action="store_true",
        help="Generate the packet network even if the optical loss budget does not close",
    )
    args = parser.parse_args()

    astra_sim = Path(os.environ["ASTRA_SIM"])
    ns3_root = astra_sim / "extern/network_backend/ns-3"
    template_path = ns3_root / "scratch/config/config.txt"
    if not template_path.is_file():
        raise SystemExit(
            f"ASTRA ns-3 config template not found: {template_path}. "
            "Build or rebuild e6488-sim-ns3 with Dockerfile.ns3."
        )

    gpus, planes, radix = args.gpus, args.planes, args.radix
    p, a, h = args.p, args.a, args.h
    group_size = p * a
    if min(gpus, planes, radix, p, a, h) <= 0:
        parser.error("GPU, plane, radix, and Dragonfly dimensions must be positive")
    if gpus % group_size:
        parser.error(f"--gpus must be divisible by p*a ({group_size})")
    groups = gpus // group_size
    if groups < 2:
        parser.error("--gpus and p*a must describe at least two Dragonfly groups")

    cfg = optical.NetworkConfig(
        gpus=gpus,
        memory=0,
        radix=radix,
        planes=planes,
        loss_case="worst",
        p=p,
        a=a,
        h=h,
        source=optical.CombSource(fibers_per_comb=1, split_margin_db=0.0),
    )
    model = optical.simulate(cfg)
    if not model.get("feasible_topology"):
        raise SystemExit(model.get("reason", "Optical model rejected this topology."))
    if (
        not model["optical"]["link_closes_for_all_pairs"]
        and not args.allow_optical_budget_failure
    ):
        margin = model["optical"]["worst_case_margin_db"]
        raise SystemExit(
            f"Optical link budget does not close (worst margin {margin:.3f} dB); "
            "not generating the ns-3 case. Use "
            "--allow-optical-budget-failure only for a clearly labeled "
            "network-performance experiment."
        )
    if not model["optical"]["link_closes_for_all_pairs"]:
        print(
            "WARNING: optical link budget does not close "
            f"(worst margin {model['optical']['worst_case_margin_db']:.3f} dB); "
            "generating the packet topology for network analysis only."
        )

    design = optical.DragonflyDesign(p=p, a=a, h=h, g=groups)
    per_plane_gbps = cfg.source.fiber_bandwidth_gbps()
    link_rate_gbps = int(round(per_plane_gbps * planes))
    meters_per_ns = 0.2
    endpoint_delay_ms = (
        ASTRA_FIBER_LENGTHS_M["endpoint"] / meters_per_ns / 1_000_000
    )
    local_delay_ms = (
        ASTRA_FIBER_LENGTHS_M["local"] / meters_per_ns / 1_000_000
    )
    global_delay_ms = (
        ASTRA_FIBER_LENGTHS_M["global"] / meters_per_ns / 1_000_000
    )
    nominal_link_rate_gbps = link_rate_gbps
    try:
        link_rate_gbps, global_delay_ms = apply_sensitivity_overrides(
            link_rate_gbps,
            global_delay_ms,
            args.link_rate_scale,
            args.global_delay_scale,
        )
    except ValueError as error:
        parser.error(str(error))

    ns3_dir = args.config_dir.resolve()
    topology_path = ns3_dir / f"dragonfly_{gpus}_topology.txt"
    logical_path = ns3_dir / "logical_topology.json"
    report_path = ns3_dir / "physical_report.json"
    results_dir = args.results_dir.resolve()
    output_dir = results_dir / "backend-output"
    output_dir.mkdir(parents=True, exist_ok=True)

    counts = write_topology(
        topology_path,
        gpus=gpus,
        design=design,
        link_rate_gbps=link_rate_gbps,
        endpoint_delay_ms=endpoint_delay_ms,
        local_delay_ms=local_delay_ms,
        global_delay_ms=global_delay_ms,
    )
    logical_path.write_text(
        json.dumps({"logical-dims": [str(group_size), str(groups)]}, indent=2) + "\n",
        encoding="utf-8",
    )

    empty_flow = results_dir / "empty_flow.txt"
    empty_trace = results_dir / "empty_trace_nodes.txt"
    empty_flow.write_text("0\n", encoding="utf-8")
    empty_trace.write_text("0\n", encoding="utf-8")
    config_values = {
        "TOPOLOGY_FILE": str(topology_path.resolve()),
        "FLOW_FILE": str(empty_flow),
        "TRACE_FILE": str(empty_trace),
        "TRACE_OUTPUT_FILE": str((output_dir / "packet_trace.txt").resolve()),
        "FCT_OUTPUT_FILE": str((output_dir / "flow_completion.txt").resolve()),
        "PFC_OUTPUT_FILE": str((output_dir / "pfc_events.txt").resolve()),
        "QLEN_MON_FILE": str((output_dir / "queue_lengths.txt").resolve()),
        "QLEN_MON_START": "1000000000000",
        "QLEN_MON_END": "1000000000000",
        "SIMULATOR_STOP_TIME": "60.0",
        "ENABLE_TRACE": "0",
    }
    config_path = ns3_dir / "network_config.txt"
    config_path.write_text(
        replace_config_values(template_path.read_text(encoding="utf-8"), config_values)
        + f"KMAX_MAP 1 {link_rate_gbps * 1_000_000_000} 3200\n"
        + f"KMIN_MAP 1 {link_rate_gbps * 1_000_000_000} 800\n"
        + f"PMAX_MAP 1 {link_rate_gbps * 1_000_000_000} 0.2\n",
        encoding="utf-8",
    )

    report = {
        "design": {"radix": radix, "p": p, "a": a, "h": h, "g": design.g},
        "link_rate_gbps": link_rate_gbps,
        "nominal_link_rate_gbps": nominal_link_rate_gbps,
        "sensitivity_scales": {
            "link_rate": args.link_rate_scale,
            "global_delay": args.global_delay_scale,
        },
        "link_rate_assumption": (
            f"{cfg.source.lines} wavelengths x "
            f"{cfg.source.line_rate_gbps:g} Gb/s x {planes} planes; "
            f"base rate {nominal_link_rate_gbps} Gbps before sensitivity scaling"
        ),
        "link_delays_ms": {
            "endpoint_to_switch": endpoint_delay_ms,
            "within_group_switch": local_delay_ms,
            "between_group_switch": global_delay_ms,
        },
        "optical_worst_loss_db": model["optical"]["worst_case_loss_db"],
        "optical_worst_margin_db": model["optical"]["worst_case_margin_db"],
        "logical_dimensions": [group_size, groups],
        "topology_counts": counts,
        "astra_fiber_length_assumptions_m": ASTRA_FIBER_LENGTHS_M,
        "model_scope": (
            f"Static Dragonfly graph with aggregated {planes}-plane link rates. "
            "ASTRA ns-3 models packet transport and queueing; it does not model "
            "optical attenuation or OCS reconfiguration. A failed optical "
            "link budget does not prevent packet-model execution when explicitly "
            "allowed."
        ),
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        "Optical worst-case margin: "
        f"{model['optical']['worst_case_margin_db']:.3f} dB"
    )
    print(f"Physical topology: {topology_path}")
    print(f"ASTRA ns-3 config: {config_path}")
    print(f"Topology: {counts}")
    print(f"Aggregated link rate: {link_rate_gbps} Gbps")


if __name__ == "__main__":
    main()
