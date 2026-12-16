# Matched electrical radix-64 Dragonfly with a=16

This electrical case uses the same 1,024-endpoint graph and workload as the
photonic `a=16` case: `p=32, a=16, h=16, g=2`, with 64-port switches. It has
15 local links and 16 global links per switch.

The runner currently selects two 800 Gb/s electrical rails, represented as
1.6 Tb/s aggregate ASTRA links, to approximate the photonic network-power
estimate. This is not measured hardware power. The photonic model uses one
comb per fiber and closes at **0.000 dB** after sizing the booster to the
worst route; it has no additional margin. ASTRA ns-3 models the aggregate
packet link, not independent rail routing, imbalance, or failures.

The saved results in `results/` predate the revised source model; rerun before
using their logs or plots.

Run inside the `e6488-sim-ns3` container from `/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-a16-ns3/run.sh
```

By default, output goes under this folder's `results/`. The batch runner uses
`results/report-p32-a16-h16/` to keep these results separate.
