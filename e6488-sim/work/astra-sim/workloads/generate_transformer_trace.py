#!/usr/bin/env python3
"""Generate a synthetic, rank-varying transformer data-parallel training step."""

import argparse
import json
import random
from pathlib import Path

from generate_training_trace import (
    bool_attribute,
    field_bytes,
    int64_attribute,
    length_delimited,
    node,
)


def make_rank_trace(
    compute_micros: list[int],
    bucket_bytes: list[int],
) -> bytes:
    trace = bytearray(length_delimited(field_bytes(1, b"0.0.4")))
    previous_collective_id: int | None = None

    for phase, (duration, bucket_size) in enumerate(
        zip(compute_micros, bucket_bytes)
    ):
        compute_id = phase * 2
        collective_id = compute_id + 1
        dependencies = (
            () if previous_collective_id is None else (previous_collective_id,)
        )
        trace += length_delimited(
            node(
                compute_id,
                f"transformer_backward_phase_{phase}",
                4,
                duration_micros=duration,
                data_dependencies=dependencies,
                attributes=(bool_attribute("is_cpu_op", False),),
            )
        )
        trace += length_delimited(
            node(
                collective_id,
                f"gradient_allreduce_bucket_{phase}",
                7,
                data_dependencies=(compute_id,),
                attributes=(
                    bool_attribute("is_cpu_op", False),
                    int64_attribute("comm_type", 0),
                    int64_attribute("comm_size", bucket_size),
                ),
            )
        )
        previous_collective_id = collective_id

    return bytes(trace)


def bounded_gaussian(
    rng: random.Random,
    mean: float,
    standard_deviation: float,
    lower: float,
    upper: float,
) -> float:
    return min(upper, max(lower, rng.gauss(mean, standard_deviation)))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Generate a synthetic transformer-style data-parallel step with "
            "rank-specific compute durations and global gradient all-reduces."
        )
    )
    parser.add_argument("--npus", type=int, default=1024)
    parser.add_argument(
        "--bucket-mib",
        type=int,
        nargs="+",
        default=[4, 8, 16, 32],
        help="Gradient all-reduce bucket sizes in MiB, one per compute phase",
    )
    parser.add_argument(
        "--phase-compute-ms",
        type=float,
        nargs="+",
        default=[8, 12, 10, 10],
        help="Base compute time in each phase, in milliseconds",
    )
    parser.add_argument("--rank-jitter", type=float, default=0.04)
    parser.add_argument("--straggler-compute-scale", type=float, default=1.25)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Output directory (default: workloads/synthetic_transformer_1024)",
    )
    args = parser.parse_args()

    if args.npus < 1:
        parser.error("--npus must be positive")
    if not args.bucket_mib or any(size < 1 for size in args.bucket_mib):
        parser.error("--bucket-mib values must be positive")
    if len(args.bucket_mib) != len(args.phase_compute_ms):
        parser.error("--bucket-mib and --phase-compute-ms must have equal lengths")
    if any(duration <= 0 for duration in args.phase_compute_ms):
        parser.error("--phase-compute-ms values must be positive")
    if not 0 <= args.rank_jitter < 0.5:
        parser.error("--rank-jitter must be in [0, 0.5)")
    if args.straggler_compute_scale < 1:
        parser.error("--straggler-compute-scale must be at least 1")

    output_dir = args.output_dir or (
        Path(__file__).resolve().parent / f"synthetic_transformer_{args.npus}"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    rng = random.Random(args.seed)
    rank_scales = [
        bounded_gaussian(
            rng,
            1,
            args.rank_jitter,
            1 - 2 * args.rank_jitter,
            1 + 2 * args.rank_jitter,
        )
        for _ in range(args.npus)
    ]
    straggler_rank = rng.randrange(args.npus)
    rank_scales[straggler_rank] *= args.straggler_compute_scale

    bucket_bytes = [size * 1024 * 1024 for size in args.bucket_mib]
    rank_compute_micros: list[list[int]] = []
    for rank, rank_scale in enumerate(rank_scales):
        phase_durations = [
            round(
                duration_ms
                * 1000
                * rank_scale
                * bounded_gaussian(rng, 1, args.rank_jitter / 2, 0.9, 1.1)
            )
            for duration_ms in args.phase_compute_ms
        ]
        rank_compute_micros.append(phase_durations)
        (output_dir / f"training.{rank}.et").write_bytes(
            make_rank_trace(phase_durations, bucket_bytes)
        )

    manifest = {
        "provenance": "synthetic; not a captured Chakra trace",
        "workload": "transformer-style data-parallel training step",
        "trace_format": "Chakra ET protobuf 0.0.4",
        "ranks": args.npus,
        "phases": len(bucket_bytes),
        "base_compute_ms_per_phase": args.phase_compute_ms,
        "allreduce_bucket_mib": args.bucket_mib,
        "allreduce_scope": "all ranks",
        "rank_jitter": args.rank_jitter,
        "straggler_rank": straggler_rank,
        "straggler_compute_scale": args.straggler_compute_scale,
        "seed": args.seed,
        "rank_compute_micros": rank_compute_micros,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    print(
        f"Generated {args.npus} synthetic Chakra traces: "
        f"{output_dir / 'training.<rank>.et'}"
    )
    print(
        f"Per rank: {len(bucket_bytes)} compute/all-reduce phases; "
        f"{sum(args.bucket_mib)} MiB total all-reduce input"
    )
    print(
        f"Rank {straggler_rank} has the explicit "
        f"{args.straggler_compute_scale:.2f}x compute slowdown; "
        f"seed={args.seed}"
    )


if __name__ == "__main__":
    main()
