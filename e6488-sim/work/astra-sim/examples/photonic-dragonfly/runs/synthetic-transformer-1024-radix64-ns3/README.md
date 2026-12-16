# Original requested-shape radix-64 photonic Dragonfly

This is the original requested-shape case. It uses the synthetic
transformer-style workload on 1,024 ASTRA endpoints with radix 64 and
Dragonfly shape `p=4, a=8, h=4, g=32`.
The generated logical dimensions are `[32, 32]`; the packet graph has 256
Dragonfly switches and 2,432 links. The revised optical model aggregates 18
wavelengths at 32 Gb/s across 16 planes into 9,216 Gbps per endpoint.

The topology is structurally buildable, but the current worst-case loss
assumptions predict approximately **-1.463 dB margin** for this shape; the
required booster output is 24.463 dBm, above the 23 dBm limit. This run
explicitly allows ASTRA ns-3 to
simulate the packet topology despite that failed optical link budget. It is
therefore a network-performance experiment on the proposed graph, not a claim
that the optical implementation is feasible. The separate
`synthetic-transformer-1024-radix64-multirouter-ns3/` case changes the
Dragonfly shape while keeping radix 64 and multiple switches per group.
review the generated
`results/optical_report.json` and the physical report at
`results/config/ns3/physical_report.json` alongside the ASTRA results.

The workload is synthetic, not a captured AXLearn/Mixtral trace. It contains
four compute/all-reduce phases with 4, 8, 16, and 32 MiB buckets, deterministic
rank variation, and one 1.25x compute straggler. Its generated traces and
manifest are shared with the existing transformer-style run under
`workloads/synthetic_transformer_1024/`.

Existing outputs in `results/` predate the revised model and must be regenerated.
The radix sweep plot is intentionally omitted: the currently checked-in sweep
uses 64 memory endpoints and does not match this 1,024-GPU, zero-memory
configuration.

Run inside the `e6488-sim-ns3` container from `/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-ns3/run.sh
```

ASTRA logs, flow data, and completion/flow plots go under `results/ns3/`.
Generated logical/physical configs and optical reports go under `results/`.
