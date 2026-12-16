#!/usr/bin/env python3
"""Generate a small, deliberately rank-skewed synthetic training trace."""

import argparse
import random
from pathlib import Path

from generate_training_trace import make_rank_trace


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Generate a synthetic data-parallel trace with one slower rank "
            "per group. The skew is a stress assumption, not a measured profile."
        )
    )
    parser.add_argument("--npus", type=int, default=128)
    parser.add_argument("--ranks-per-group", type=int, default=8)
    parser.add_argument("--stragglers-per-group", type=int, default=1)
    parser.add_argument("--straggler-compute-scale", type=float, default=1.25)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--buckets", type=int, default=4)
    parser.add_argument("--bucket-mib", type=int, default=4)
    parser.add_argument("--compute-ms", type=int, default=40)
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Output directory (default: workloads/rank_skewed_<npus>...)",
    )
    args = parser.parse_args()

    if args.npus < 1 or args.ranks_per_group < 1 or args.buckets < 1:
        parser.error("--npus, --ranks-per-group, and --buckets must be positive")
    if args.npus % args.ranks_per_group:
        parser.error("--npus must be divisible by --ranks-per-group")
    if not 0 <= args.stragglers_per_group <= args.ranks_per_group:
        parser.error("--stragglers-per-group must be between zero and group size")
    if args.straggler_compute_scale < 1:
        parser.error("--straggler-compute-scale must be at least 1")
    if args.bucket_mib < 1 or args.compute_ms < 1:
        parser.error("--bucket-mib and --compute-ms must be positive")

    total_compute_micros = args.compute_ms * 1000
    if total_compute_micros % args.buckets:
        parser.error("--compute-ms must divide evenly across --buckets")

    output_dir = args.output_dir or (
        Path(__file__).resolve().parent
        / f"rank_skewed_{args.npus}_{args.bucket_mib}MiB_x{args.buckets}"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    rng = random.Random(args.seed)
    straggler_ranks: set[int] = set()
    for group_start in range(0, args.npus, args.ranks_per_group):
        group_ranks = list(range(group_start, group_start + args.ranks_per_group))
        straggler_ranks.update(
            rng.sample(group_ranks, args.stragglers_per_group)
        )

    bucket_bytes = args.bucket_mib * 1024 * 1024
    base_compute_micros = total_compute_micros // args.buckets
    for rank in range(args.npus):
        scale = args.straggler_compute_scale if rank in straggler_ranks else 1.0
        rank_compute_micros = round(base_compute_micros * scale)
        trace = make_rank_trace(
            buckets=args.buckets,
            bucket_bytes=bucket_bytes,
            compute_micros_per_bucket=rank_compute_micros,
        )
        (output_dir / f"training.{rank}.et").write_bytes(trace)

    prefix = output_dir / "training"
    print(f"Generated {args.npus} synthetic Chakra traces: {prefix}.<rank>.et")
    print(
        f"Per rank: {args.buckets} x {args.bucket_mib} MiB all-reduce; "
        f"{args.compute_ms} ms base compute"
    )
    print(
        f"Stragglers: {len(straggler_ranks)} ranks at "
        f"{args.straggler_compute_scale:.2f}x compute; seed={args.seed}"
    )


if __name__ == "__main__":
    main()
