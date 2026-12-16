# Original requested-shape electrical Dragonfly comparison

This case uses the same 1,024-rank synthetic transformer-style trace and
requested radix-64 Dragonfly shape as the original photonic case:
`p=4, a=8, h=4, g=32`, with 64-port switches. Each electrical rail is
800 Gb/s. The revised runner selects the integer rail count that most
closely matches estimated photonic network power; it currently selects four
rails. ASTRA ns-3 represents these as a 3.2 Tb/s aggregate rate on each edge
of the same Dragonfly graph, assuming ideal striping across rails.

The electrical estimate scales 275 W per 72 switch ports by the Dragonfly's
used switch ports and uses 1.3 pJ/bit with the proposal's four-direction
factor. The revised estimates are **75.706 kW** electrical and **74.563 kW**
photonic (about **1.5% higher**). The photonic estimate uses one comb per
fiber and conservatively sizes all boosters for the worst route. These are
not measured device results; the optical topology does not close, so this is
a hypothetical power match. The estimate and assumptions are saved in
`results/ns3/electrical_report.json`.

The packet model does not route over six independent networks; aggregate link
rates assume balanced rail use and do not capture per-rail imbalance, failures,
or separate routing. The electrical per-hop latency is set to the draft
assumption of 1,000 ns, not a measured switch/cable latency. These caveats are
necessary when interpreting this approximate power-matched comparison.

Existing results in `results/` predate the revised model. Rerun the suite
before using their logs or plots.

This preserves an electrical simulation of the originally requested graph;
the optical budget failure does not invalidate this packet-network model.
The multi-router alternative uses the same workload with
`p=32, a=2, h=30, g=16`; its rail count is also selected automatically. It is in the sibling
`electrical-dragonfly-1024-radix64-multirouter-ns3/` folder.

The workload is synthetic, not a captured AXLearn/Mixtral trace. Run inside
the `e6488-sim-ns3` container from `/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-ns3/run.sh
```

ASTRA logs, flow data, and plots are written under `results/ns3/`. The
generated electrical topology and network config are under `results/config/ns3/`.
