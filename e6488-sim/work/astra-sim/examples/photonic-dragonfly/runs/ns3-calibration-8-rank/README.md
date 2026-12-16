# Eight-rank ASTRA ns-3 calibration

This minimal case checks that the ASTRA ns-3 executable, Chakra ET workload,
topology generator, network configuration, and plotting steps work together.
It reuses ASTRA's bundled 1 MiB all-reduce microbenchmark trace, copying it to
eight rank files.

The network is a two-group Dragonfly: four endpoints in each group, one
switch per group, and one global switch link. It has eight endpoints, two
switches, and nine physical links. The optical model is used to prepare the
small topology and confirm its link budget; this is a software calibration
case, not an optical performance result or validation against measured
hardware.

Run inside the `e6488-sim-ns3` container from `/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/ns3-calibration-8-rank/run.sh
```

The script reports success only if ASTRA logs a completion record. Its ASTRA
log, rank-completion plot, flow data, and flow plot are under this folder's
`results/ns3/`; generated topology and network configuration are under
`results/config/`.
