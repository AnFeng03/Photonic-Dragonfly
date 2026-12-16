#!/usr/bin/env python3
"""Generate a power-estimated electrical Dragonfly ASTRA ns-3 case."""

import argparse
import json
import math
import os
from pathlib import Path
from typing import Union

from prepare_ns3_case import optical, replace_config_values, write_topology


HERE = Path(__file__).resolve().parent
PORT_RATE_GBPS = 800
SWITCH_POWER_W_PER_72_PORTS = 275.0
ELECTRICAL_ENERGY_J_PER_BIT = 1.3e-12
OPTICAL_TRANSCEIVER_ENERGY_J_PER_BIT = 259e-15
OPTICAL_MZI_TUNING_POWER_W = 0.010
ELECTRICAL_HOP_LATENCY_NS = 1000.0


def estimate_photonic_power_kw(
    model: dict,
    gpus: int,
    planes: int,
    link_rate_scale: float = 1.0,
    transceiver_energy_fj_per_bit: float = OPTICAL_TRANSCEIVER_ENERGY_J_PER_BIT
    * 1e15,
) -> dict[str, float]:
    if not math.isfinite(link_rate_scale) or link_rate_scale <= 0:
        raise ValueError("Photonic link-rate scale must be finite and positive.")
    if (
        not math.isfinite(transceiver_energy_fj_per_bit)
        or transceiver_energy_fj_per_bit <= 0
    ):
        raise ValueError("Transceiver energy must be finite and positive.")
    optical = model["optical"]
    bandwidth = model["bandwidth"]
    transceiver_kw = (
        gpus
        * bandwidth["per_endpoint_gbps"]
        * link_rate_scale
        * 1e9
        * transceiver_energy_fj_per_bit
        * 1e-15
        / 1000.0
    )
    source_kw = (
        optical["source_power_per_fiber_mw"] * gpus * planes / 1e6
    )
    switch_kw = (
        model["design"]["benes_cells_total"]
        * OPTICAL_MZI_TUNING_POWER_W
        / 1000.0
    )
    return {
        "source_power_kw": source_kw,
        "transceiver_power_kw": transceiver_kw,
        "switch_tuning_power_kw": switch_kw,
        "total_power_kw": source_kw + transceiver_kw + switch_kw,
    }


def estimate_electrical_power_kw(
    gpus: int, switch_ports_per_rail: int, rails: int
) -> dict[str, float]:
    switch_power_kw = (
        switch_ports_per_rail
        * rails
        * SWITCH_POWER_W_PER_72_PORTS
        / 72.0
        / 1000.0
    )
    link_power_kw = (
        gpus
        * PORT_RATE_GBPS
        * 1e9
        * 4
        * ELECTRICAL_ENERGY_J_PER_BIT
        * rails
        / 1000.0
    )
    return {
        "switch_power_kw": switch_power_kw,
        "link_power_kw": link_power_kw,
        "total_power_kw": switch_power_kw + link_power_kw,
    }


def select_power_matched_rails(
    target_power_kw: float, gpus: int, switch_ports_per_rail: int
) -> int:
    return min(
        range(1, 33),
        key=lambda rails: abs(
            estimate_electrical_power_kw(
                gpus, switch_ports_per_rail, rails
            )["total_power_kw"]
            - target_power_kw
        ),
    )


def select_rails_and_link_rate(
    rails: Union[int, str],
    target_power_kw: float,
    gpus: int,
    switch_ports_per_rail: int,
) -> tuple[int, int]:
    selected_rails = (
        select_power_matched_rails(
            target_power_kw,
            gpus,
            switch_ports_per_rail,
        )
        if rails == "auto"
        else rails
    )
    if not isinstance(selected_rails, int) or selected_rails <= 0:
        raise ValueError("Electrical rail count must be a positive integer.")
    return selected_rails, PORT_RATE_GBPS * selected_rails


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build an electrical Dragonfly ASTRA ns-3 case."
    )
    parser.add_argument("--config-dir", type=Path, required=True)
    parser.add_argument("--results-dir", type=Path, required=True)
    parser.add_argument("--gpus", type=int, default=1024)
    parser.add_argument("--radix", type=int, default=64)
    parser.add_argument("--p", type=int, default=4)
    parser.add_argument("--a", type=int, default=8)
    parser.add_argument("--h", type=int, default=4)
    parser.add_argument("--planes", type=int, default=16)
    parser.add_argument(
        "--rails",
        default="auto",
        help="800-Gb/s electrical rails; auto selects the closest estimated-power match",
    )
    parser.add_argument(
        "--photonic-link-rate-scale",
        type=float,
        default=1.0,
        help="Scale photonic reference bandwidth when estimating matched power",
    )
    parser.add_argument(
        "--optical-transceiver-energy-fj-per-bit",
        type=float,
        default=OPTICAL_TRANSCEIVER_ENERGY_J_PER_BIT * 1e15,
        help="Optical transceiver energy used in the photonic power estimate",
    )
    args = parser.parse_args()

    astra_sim = Path(os.environ["ASTRA_SIM"])
    template_path = (
        astra_sim / "extern/network_backend/ns-3/scratch/config/config.txt"
    )
    if not template_path.is_file():
        raise SystemExit(
            f"ASTRA ns-3 config template not found: {template_path}. "
            "Build or rebuild e6488-sim-ns3 with Dockerfile.ns3."
        )

    if min(args.gpus, args.radix, args.p, args.a, args.h, args.planes) <= 0:
        parser.error("GPU count, radix, and Dragonfly dimensions must be positive")
    if args.rails != "auto":
        try:
            args.rails = int(args.rails)
        except ValueError:
            parser.error("--rails must be a positive integer or 'auto'")
        if args.rails <= 0:
            parser.error("--rails must be a positive integer or 'auto'")
    if args.radix != 64:
        parser.error("The electrical comparison uses 64-port switches")
    group_size = args.p * args.a
    if args.gpus % group_size:
        parser.error("--gpus must be divisible by p*a")
    groups = args.gpus // group_size
    if groups < 2:
        parser.error("--gpus and p*a must describe at least two Dragonfly groups")

    optical_model = optical.simulate(
        optical.NetworkConfig(
            gpus=args.gpus,
            memory=0,
            radix=args.radix,
            planes=args.planes,
            loss_case="worst",
            p=args.p,
            a=args.a,
            h=args.h,
            source=optical.CombSource(fibers_per_comb=1, split_margin_db=0.0),
        )
    )
    if not optical_model.get("feasible_topology"):
        raise SystemExit(
            optical_model.get("reason", "Optical model rejected this topology.")
        )

    design = optical.DragonflyDesign(
        p=args.p,
        a=args.a,
        h=args.h,
        g=groups,
    )
    requested_shape = (args.p, args.a, args.h, groups)
    modeled_shape = tuple(
        optical_model["design"][key] for key in ("p", "a", "h", "g")
    )
    if requested_shape != modeled_shape:
        raise SystemExit(
            f"Optical model returned Dragonfly shape {modeled_shape}; "
            f"requested {requested_shape}."
        )
    if not optical_model["optical"]["link_closes_for_all_pairs"]:
        margin = optical_model["optical"]["worst_case_margin_db"]
        print(
            "WARNING: optical reference link budget does not close "
            f"({margin:.3f} dB); electrical case is still a packet-model run."
        )

    local_links, global_links = optical.build_topology(design)
    switch_ports_per_rail = args.gpus + 2 * (
        len(local_links) + len(global_links)
    )
    try:
        photonic_power = estimate_photonic_power_kw(
            optical_model,
            args.gpus,
            args.planes,
            link_rate_scale=args.photonic_link_rate_scale,
            transceiver_energy_fj_per_bit=(
                args.optical_transceiver_energy_fj_per_bit
            ),
        )
    except ValueError as error:
        parser.error(str(error))
    try:
        args.rails, link_rate_gbps = select_rails_and_link_rate(
            args.rails,
            photonic_power["total_power_kw"],
            args.gpus,
            switch_ports_per_rail,
        )
    except ValueError as error:
        parser.error(str(error))
    electrical_power = estimate_electrical_power_kw(
        args.gpus, switch_ports_per_rail, args.rails
    )
    photonic_reference_power_kw = photonic_power["total_power_kw"]
    total_power_kw = electrical_power["total_power_kw"]

    config_dir = args.config_dir.resolve()
    results_dir = args.results_dir.resolve()
    output_dir = results_dir / "backend-output"
    config_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    topology_path = config_dir / f"dragonfly_electrical_{args.gpus}_topology.txt"
    logical_path = config_dir / "logical_topology.json"
    counts = write_topology(
        topology_path,
        gpus=args.gpus,
        design=design,
        link_rate_gbps=link_rate_gbps,
        endpoint_delay_ms=ELECTRICAL_HOP_LATENCY_NS / 1e6,
        local_delay_ms=ELECTRICAL_HOP_LATENCY_NS / 1e6,
        global_delay_ms=ELECTRICAL_HOP_LATENCY_NS / 1e6,
    )
    logical_path.write_text(
        json.dumps({"logical-dims": [str(group_size), str(groups)]}, indent=2)
        + "\n",
        encoding="utf-8",
    )

    empty_flow = results_dir / "empty_flow.txt"
    empty_trace = results_dir / "empty_trace_nodes.txt"
    empty_flow.write_text("0\n", encoding="utf-8")
    empty_trace.write_text("0\n", encoding="utf-8")
    config_values = {
        "TOPOLOGY_FILE": str(topology_path),
        "FLOW_FILE": str(empty_flow),
        "TRACE_FILE": str(empty_trace),
        "TRACE_OUTPUT_FILE": str(output_dir / "packet_trace.txt"),
        "FCT_OUTPUT_FILE": str(output_dir / "flow_completion.txt"),
        "PFC_OUTPUT_FILE": str(output_dir / "pfc_events.txt"),
        "QLEN_MON_FILE": str(output_dir / "queue_lengths.txt"),
        "QLEN_MON_START": "1000000000000",
        "QLEN_MON_END": "1000000000000",
        "SIMULATOR_STOP_TIME": "60.0",
        "ENABLE_TRACE": "0",
    }
    config_path = config_dir / "network_config.txt"
    config_path.write_text(
        replace_config_values(
            template_path.read_text(encoding="utf-8"),
            config_values,
        )
        + f"KMAX_MAP 1 {link_rate_gbps * 1_000_000_000} 3200\n"
        + f"KMIN_MAP 1 {link_rate_gbps * 1_000_000_000} 800\n"
        + f"PMAX_MAP 1 {link_rate_gbps * 1_000_000_000} 0.2\n",
        encoding="utf-8",
    )

    report = {
        "fabric": "electrical Dragonfly",
        "design": {
            "radix": args.radix,
            "p": args.p,
            "a": args.a,
            "h": args.h,
            "g": groups,
        },
        "rails": args.rails,
        "port_rate_gbps": PORT_RATE_GBPS,
        "aggregated_link_rate_gbps": link_rate_gbps,
        "planes_in_photonic_reference": args.planes,
        "photonic_power_sensitivity": {
            "link_rate_scale": args.photonic_link_rate_scale,
            "optical_transceiver_energy_fj_per_bit": (
                args.optical_transceiver_energy_fj_per_bit
            ),
        },
        "latency_ns_per_hop": ELECTRICAL_HOP_LATENCY_NS,
        "latency_assumption": (
            "Draft electrical ASTRA baseline assumption; not a measured switch "
            "or cable latency."
        ),
        "power_estimate": {
            **electrical_power,
            "total_power_kw": total_power_kw,
            "photonic_reference_power_kw": photonic_reference_power_kw,
            "difference_from_photonic_percent": (
                total_power_kw / photonic_reference_power_kw - 1
            )
            * 100,
            "photonic_reference_basis": (
                "Model estimate using one Kerr comb per fiber, a booster sized "
                "for the modeled worst path on every fiber, 259 fJ/bit for Tx/Rx "
                "PICs, and 10 mW per modeled MZI for switch tuning. Applying "
                "worst-path booster power to every fiber is conservative; this "
                "is not measured power."
            ),
            "photonic_power_components_kw": photonic_power,
            "power_match_method": (
                "Auto mode selects the integer number of 800-Gb/s rails whose "
                "estimated electrical power is closest to the photonic model "
                "estimate; explicit --rails overrides this selection."
            ),
            "power_match_scope": (
                "Estimated network power only; switching and source values are "
                "assumptions, and the original photonic topology does not close."
            ),
            "switch_power_method": (
                f"Used switch ports ({switch_ports_per_rail} per rail) scaled "
                "at 275 W per 72 ports."
            ),
            "link_power_method": (
                "800 Gb/s per GPU per rail, 1.3 pJ/bit, four direction factor, "
                f"multiplied by {args.rails} rails."
            ),
        },
        "logical_dimensions": [group_size, groups],
        "topology_counts_per_rail": counts,
        "physical_hardware_estimate": {
            "switches": design.switches * args.rails,
            "switch_ports": switch_ports_per_rail * args.rails,
            "links": counts["physical_links"] * args.rails,
        },
        "astra_aggregation": (
            "ASTRA ns-3 uses the same Dragonfly switch graph with each link "
            f"represented as one {link_rate_gbps / 1000:.1f} Tb/s aggregate "
            f"bundle. This assumes ideal striping over {args.rails} "
            "800 Gb/s rails; independent rail routing, imbalance, and failures "
            "are not modeled."
        ),
    }
    report_path = results_dir / "electrical_report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"Electrical power estimate: {total_power_kw:.3f} kW "
        f"({(total_power_kw / photonic_reference_power_kw - 1) * 100:+.1f}% "
        "versus photonic reference)"
    )
    print(f"Physical topology: {topology_path}")
    print(f"ASTRA ns-3 config: {config_path}")
    print(f"Power/topology report: {report_path}")


if __name__ == "__main__":
    main()
