# Legacy radix-128 synthetic transformer-style 1,024-rank ns-3 run

This preserves the earlier radix-128 `[64, 16]` result. It is historical, not
the current radix-64 comparison. See the sibling
`synthetic-transformer-1024-radix64-ns3/` and
`electrical-dragonfly-1024-radix64-ns3/` scenarios for the current designs.

Run inside the `e6488-sim-ns3` container from `/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/run.sh
```

This uses the full 1,024-endpoint `[64, 16]` Dragonfly with a synthetic
transformer-style data-parallel step: four compute phases, four global
all-reduces with 4, 8, 16, and 32 MiB buckets, rank timing variation, and one
1.25x straggler. It is not a captured Mixtral/AXLearn trace.

The generated Chakra traces and provenance manifest live in
`workloads/synthetic_transformer_1024/`. ASTRA configs, logs, flow data, and
plots from this run go under this directory's `results/`.
