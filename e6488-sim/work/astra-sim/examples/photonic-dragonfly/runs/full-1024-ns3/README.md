# Legacy radix-128 full 1,024-rank ns-3 run

This preserves the original radix-128 `[64, 16]` configuration. It is not the
current radix-64 photonic/electrical comparison; see the sibling
`synthetic-transformer-1024-radix64-ns3/` and
`electrical-dragonfly-1024-radix64-ns3/` scenarios for that design.

Run inside the `e6488-sim-ns3` container from `/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/full-1024-ns3/run.sh
```

This uses the default synthetic workload: 100 ms of compute and eight 32 MiB
all-reduces per rank. ASTRA simulates 1,024 endpoints on the full `[64, 16]`
Dragonfly. It is not a trace from a real model run.

The runner writes all generated configs, logs, flow data, and plots under this
directory's `results/`. The earlier interrupted full-size attempt is preserved
separately under `runs/partial-1024-ns3/results/`.
