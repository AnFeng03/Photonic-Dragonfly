# Photonic radix-64 Dragonfly with a=16

This 1,024-endpoint case uses `p=32, a=16, h=16, g=2`. It has 32 switches,
1,024 endpoint links, 240 local switch links, and 256 global switch links
(1,520 physical links total). Each switch uses 63 of 64 ports.

The revised optical model predicts two worst-case switch crossings and
**0.000 dB margin** after sizing the booster to the worst route; no additional
margin remains. This is the largest `a` found for the 1,024-endpoint radix-64
design under the current worst-case loss assumptions that both closes the
modeled link budget and is accepted by the ASTRA topology writer. ASTRA ns-3
models packet transport on this graph; it does not simulate optical loss,
OCS reconfiguration, or separate optical planes.

Existing outputs in `results/` predate the revised source model and must be
regenerated.

The run uses the shared synthetic transformer-style trace, not a captured
AXLearn/Mixtral trace. Run inside the `e6488-sim-ns3` container from
`/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-a16-ns3/run.sh
```

By default, output goes under this folder's `results/`. The batch runner uses
`results/report-p32-a16-h16/` to keep these results separate.
