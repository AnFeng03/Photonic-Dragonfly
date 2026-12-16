#!/usr/bin/env python3
"""Write two-rank Chakra all-reduces for fixed-path ns-3 calibration."""

import argparse
from pathlib import Path

from generate_training_trace import make_rank_trace


MESSAGE_SIZES_BYTES = (64 * 1024, 1024 * 1024)
RANKS = 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    for message_size in MESSAGE_SIZES_BYTES:
        case_dir = args.output_dir / f"bytes_{message_size}"
        case_dir.mkdir(parents=True, exist_ok=True)
        prefix = case_dir / "allreduce"
        trace = make_rank_trace(
            buckets=1,
            bucket_bytes=message_size,
            compute_micros_per_bucket=1,
        )
        for rank in range(RANKS):
            Path(f"{prefix}.{rank}.et").write_bytes(trace)
        print(f"{message_size} bytes: {prefix}.<rank>.et")


if __name__ == "__main__":
    main()
