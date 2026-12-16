#!/usr/bin/env python3
"""Generate a dependency-linked synthetic data-parallel training iteration."""

import argparse
from pathlib import Path


def varint(value: int) -> bytes:
    if value < 0:
        raise ValueError("Only non-negative protobuf varints are supported")
    encoded = bytearray()
    while value > 0x7F:
        encoded.append((value & 0x7F) | 0x80)
        value >>= 7
    encoded.append(value)
    return bytes(encoded)


def field_varint(number: int, value: int) -> bytes:
    return varint(number << 3) + varint(value)


def field_bytes(number: int, value: bytes) -> bytes:
    return varint((number << 3) | 2) + varint(len(value)) + value


def length_delimited(message: bytes) -> bytes:
    return varint(len(message)) + message


def bool_attribute(name: str, value: bool) -> bytes:
    name_field = field_bytes(1, name.encode("utf-8"))
    value_field = field_varint(27, int(value))
    return name_field + value_field


def int64_attribute(name: str, value: int) -> bytes:
    return field_bytes(1, name.encode("utf-8")) + field_varint(9, value)


def node(
    node_id: int,
    name: str,
    node_type: int,
    *,
    duration_micros: int = 0,
    data_dependencies: tuple[int, ...] = (),
    attributes: tuple[bytes, ...] = (),
) -> bytes:
    encoded = bytearray()
    if node_id:
        encoded += field_varint(1, node_id)
    encoded += field_bytes(2, name.encode("utf-8"))
    encoded += field_varint(3, node_type)
    if duration_micros:
        encoded += field_varint(7, duration_micros)
    if data_dependencies:
        packed_dependencies = b"".join(varint(dep) for dep in data_dependencies)
        encoded += field_bytes(5, packed_dependencies)
    for attribute in attributes:
        encoded += field_bytes(10, attribute)
    return bytes(encoded)


def make_rank_trace(
    buckets: int,
    bucket_bytes: int,
    compute_micros_per_bucket: int,
) -> bytes:
    metadata = field_bytes(1, b"0.0.4")
    trace = bytearray(length_delimited(metadata))

    previous_collective_id: int | None = None
    for bucket in range(buckets):
        compute_id = bucket * 2
        collective_id = compute_id + 1
        compute_dependencies = (
            () if previous_collective_id is None else (previous_collective_id,)
        )
        compute = node(
            compute_id,
            f"forward_backward_bucket_{bucket}",
            4,
            duration_micros=compute_micros_per_bucket,
            data_dependencies=compute_dependencies,
            attributes=(bool_attribute("is_cpu_op", False),),
        )
        collective = node(
            collective_id,
            f"gradient_allreduce_bucket_{bucket}",
            7,
            data_dependencies=(compute_id,),
            attributes=(
                bool_attribute("is_cpu_op", False),
                int64_attribute("comm_type", 0),
                int64_attribute("comm_size", bucket_bytes),
            ),
        )
        trace += length_delimited(compute)
        trace += length_delimited(collective)
        previous_collective_id = collective_id
    return bytes(trace)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Write one synthetic Chakra training iteration per NPU."
    )
    parser.add_argument("--npus", type=int, default=1024)
    parser.add_argument("--buckets", type=int, default=8)
    parser.add_argument("--bucket-mib", type=int, default=32)
    parser.add_argument("--compute-ms", type=int, default=100)
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Output directory (default: workloads/training_1024_32MiB_x8)",
    )
    args = parser.parse_args()

    if args.npus < 1 or args.buckets < 1:
        parser.error("--npus and --buckets must be positive")
    if args.bucket_mib < 1 or args.compute_ms < 1:
        parser.error("--bucket-mib and --compute-ms must be positive")

    total_compute_micros = args.compute_ms * 1000
    if total_compute_micros % args.buckets:
        parser.error("--compute-ms must divide evenly across --buckets")

    output_dir = args.output_dir or (
        Path(__file__).resolve().parent / "training_1024_32MiB_x8"
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    trace = make_rank_trace(
        buckets=args.buckets,
        bucket_bytes=args.bucket_mib * 1024 * 1024,
        compute_micros_per_bucket=total_compute_micros // args.buckets,
    )
    for rank in range(args.npus):
        (output_dir / f"training.{rank}.et").write_bytes(trace)

    prefix = output_dir / "training"
    print(f"Generated {args.npus} Chakra traces: {prefix}.<rank>.et")
    print(
        f"Per iteration: {args.buckets} x {args.bucket_mib} MiB all-reduce "
        f"({args.buckets * args.bucket_mib} MiB per NPU), "
        f"{args.compute_ms} ms compute"
    )


if __name__ == "__main__":
    main()
