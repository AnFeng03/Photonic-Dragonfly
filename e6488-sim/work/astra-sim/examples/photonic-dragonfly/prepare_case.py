#!/usr/bin/env python3
"""Use the optical Dragonfly model to prepare a link-checked ASTRA case."""

import argparse
import json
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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate the analytical Dragonfly config and optical report."
    )
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=HERE / "runs/full-1024-ns3/results/config",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=HERE / "runs/full-1024-ns3/results",
    )
    parser.add_argument("--gpus", type=int, default=1024)
    parser.add_argument("--planes", type=int, default=16)
    parser.add_argument("--radix", type=int, default=128)
    parser.add_argument("--p", type=int, default=64)
    parser.add_argument("--a", type=int, default=1)
    parser.add_argument("--h", type=int, default=15)
    parser.add_argument(
        "--allow-optical-budget-failure",
        action="store_true",
        help="Generate the network config even if the optical loss budget does not close",
    )
    args = parser.parse_args()

    gpus, planes, radix = args.gpus, args.planes, args.radix
    p, a, h = args.p, args.a, args.h
    if min(gpus, planes, radix, p, a, h) <= 0:
        parser.error("GPU, plane, radix, and Dragonfly dimensions must be positive")
    if gpus % (p * a):
        parser.error("--gpus must be divisible by p*a")
    groups = gpus // (p * a)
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
    design = model["design"]
    expected_design = (p, a, h, groups)
    actual_design = (
        design["p"],
        design["a"],
        design["h"],
        design["g"],
    )
    if actual_design != expected_design:
        raise SystemExit(
            f"Optical model returned Dragonfly shape {actual_design}; "
            f"requested {expected_design}."
        )
    if (
        not model["optical"]["link_closes_for_all_pairs"]
        and not args.allow_optical_budget_failure
    ):
        margin = model["optical"]["worst_case_margin_db"]
        raise SystemExit(
            f"Optical link budget does not close (worst margin {margin:.3f} dB); "
            "not generating the ASTRA case. Use "
            "--allow-optical-budget-failure only for a clearly labeled "
            "network-performance experiment."
        )

    if not model["optical"]["link_closes_for_all_pairs"]:
        print(
            "WARNING: optical link budget does not close "
            f"(worst margin {model['optical']['worst_case_margin_db']:.3f} dB); "
            "generating network configuration for packet-model analysis only."
        )

    bw = model["bandwidth"]
    local_gbs = bw["per_endpoint_gbps"] / 8.0
    global_gbs = bw["bisection_tbps"] * 1000.0 / 8.0 / (gpus / 2.0)
    meters_per_ns = 0.2
    local_latency_ns = (
        2 * ASTRA_FIBER_LENGTHS_M["endpoint"] / meters_per_ns
    )
    global_latency_ns = (
        2 * ASTRA_FIBER_LENGTHS_M["endpoint"]
        + ASTRA_FIBER_LENGTHS_M["global"]
    ) / meters_per_ns

    budget_note = (
        "The modeled worst-case optical link budget closes."
        if model["optical"]["link_closes_for_all_pairs"]
        else (
            "The modeled worst-case optical link budget does NOT close "
            f"(margin {model['optical']['worst_case_margin_db']:.3f} dB); "
            "packet results do not establish optical feasibility."
        )
    )
    config_dir = args.config_dir
    results_dir = args.results_dir
    config_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    network_path = config_dir / "network.yml"
    network_path.write_text(
        "# Generated from optical_dragonfly_sim.py; ASTRA approximation.\n"
        f"# {budget_note}\n"
        "topology: [ FullyConnected, FullyConnected ]\n"
        f"npus_count: [ {p * a}, {groups} ]\n"
        f"bandwidth: [ {local_gbs:.3f}, {global_gbs:.3f} ]  # GB/s per NPU\n"
        f"latency: [ {local_latency_ns:.1f}, {global_latency_ns:.1f} ]"
        "  # ns, fiber propagation only\n",
        encoding="utf-8",
    )

    report = {
        "model": model,
        "astra_mapping": {
            "topology": ["FullyConnected", "FullyConnected"],
            "npus_count": [p * a, groups],
            "local_bandwidth_gbs_per_npu": local_gbs,
            "global_bandwidth_gbs_per_npu": global_gbs,
            "local_latency_ns": local_latency_ns,
            "global_latency_ns": global_latency_ns,
            "latency_note": "Fiber propagation only; switch and OCS reconfiguration delays are omitted.",
        },
    }
    report_path = results_dir / "optical_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Optical worst-case margin: {model['optical']['worst_case_margin_db']:.3f} dB")
    print(f"ASTRA network config: {network_path}")
    print(f"Optical report: {report_path}")


if __name__ == "__main__":
    main()
