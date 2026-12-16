# Multi-router radix-64 photonic Dragonfly packet analysis

This is the alternative 1,024-endpoint radix-64 design with multiple switches
per group: `p=32, a=2, h=30, g=16`. It retains 64-port switches and has two
switches per group. The original requested-shape run
(`p=4, a=8, h=4, g=32`) remains separate and is not overwritten.

The generated graph has 32 switches, 1,024 endpoint links, 16 local switch
links, and 480 global switch links (1,520 physical links total). Each switch
uses 63 of its 64 ports: 32 endpoint ports, one local port, and 30 global
ports. Every switch in a group has one global link to each switch in every
other group, avoiding parallel switch-pair links in the ASTRA topology file.
The revised optical model predicts two worst-case switch crossings and
**0.000 dB margin** after sizing the booster exactly to the worst route.

This keeps a multi-router-per-group Dragonfly and closes the modeled optical
budget with no additional margin. The original requested shape has a
**-1.463 dB** margin. The shared
synthetic transformer-style trace is not a captured AXLearn/Mixtral trace.
Existing outputs in `results/` predate the revised source model and must be
regenerated.

Run inside the `e6488-sim-ns3` container from `/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-multirouter-ns3/run.sh
```

By default, generated files go under this folder's `results/`. The batch
runner uses `results/report-p32-a2-h30/` to keep its outputs separate.
