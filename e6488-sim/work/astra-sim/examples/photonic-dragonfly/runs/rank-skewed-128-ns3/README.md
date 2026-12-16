# Rank-skewed 128-rank ns-3 run

Run inside the `e6488-sim-ns3` container from `/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/rank-skewed-128-ns3/run.sh
```

This synthetic stress workload uses 128 ranks, four 4 MiB all-reduces per
rank, 40 ms of base compute, and one 1.25x-compute straggler per group of
eight. Its scaled Dragonfly has 16 groups; it is not the full 1,024-endpoint
network or a captured ML trace.

The completed run is retained in `results/`. It reported 28,672 flows, with
slowdown versus ASTRA's isolated-path baseline of p50 1.314x, p95 3.175x, and
p99 3.905x. The completion and flow plots are in the same results directory.
