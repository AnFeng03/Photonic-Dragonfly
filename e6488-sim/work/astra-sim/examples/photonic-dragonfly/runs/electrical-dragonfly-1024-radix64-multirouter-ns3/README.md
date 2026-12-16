# Matched electrical multi-router radix-64 Dragonfly

This electrical case uses the same 1,024-endpoint graph and synthetic
workload as the multi-router photonic case:
`p=32, a=2, h=30, g=16`, with 64-port switches. It has two switches per
group, one local link per group, and 30 global ports per switch.

The electrical design currently selects two 800 Gb/s rails per link,
represented as 1.6 Tb/s aggregate ASTRA links. The estimated electrical power
is **23.920 kW**, about **9.7% above** the revised optical estimate of
**21.798 kW**. These are model estimates, not measured hardware power. The
photonic model uses one comb per fiber and sizes the booster to the worst
route; it closes at **0.000 dB**, with no extra margin.

The saved results in `results/` predate the revised source model; rerun before
using their logs or plots.

ASTRA ns-3 represents the two rails as one aggregate-rate link. It does not
model independent rail routing, rail imbalance, or rail failures. The
electrical per-hop latency remains a draft 1,000 ns assumption, not a
measured switch/cable value.

Run inside the `e6488-sim-ns3` container from `/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-multirouter-ns3/run.sh
```

By default, generated files go under this folder's `results/`.
