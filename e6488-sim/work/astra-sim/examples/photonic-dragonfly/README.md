# Dragonfly ASTRA-Sim workflows

The optical source assumptions and adapters have been revised since the
saved run outputs were generated. Use the current values and requirement
audit in [`DRAGONFLY-RUNBOOK.md`](../../../../DRAGONFLY-RUNBOOK.md); previous
plots are stale until all suites are rerun.

For the complete Docker Desktop, image build, and run sequence, see the
[Dragonfly run commands](../../../../DRAGONFLY.md).

## Run folders

Each runnable scenario has a folder under `runs/` containing its own `run.sh`,
README, and `results/`. Archive-only folders contain a README and preserved
results but no runner. Shared topology, trace-conversion, and plotting helpers
remain at this directory's root.

| Scenario | Run command |
|---|---|
| Original requested-shape radix-64 photonic transformer, 1,024 ranks | `bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-ns3/run.sh` |
| Original requested-shape electrical counterpart, approximate estimated-power match, 1,024 ranks | `bash examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-ns3/run.sh` |
| Multi-router radix-64 photonic alternative, 1,024 ranks | `bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-multirouter-ns3/run.sh` |
| Electrical alternative, approximate estimated-power match, 1,024 ranks | `bash examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-multirouter-ns3/run.sh` |
| Largest-closing-a radix-64 photonic/electrical pair, 1,024 ranks | `bash examples/photonic-dragonfly/run_a16_suite.sh` |
| Full report run: all design suites, analytical and ns-3 calibration, and two-parameter sensitivity | `bash examples/photonic-dragonfly/run_all_radix64_suites.sh` |
| Eight-rank ns-3 calibration | `bash examples/photonic-dragonfly/runs/ns3-calibration-8-rank/run.sh` |
| Fixed-path ns-3 calibration | `bash examples/photonic-dragonfly/run_ns3_link_calibration.sh` |
| Legacy full 1,024-rank, radix-128 ns-3 | `bash examples/photonic-dragonfly/runs/full-1024-ns3/run.sh` |
| Rank-skewed 128-rank ns-3 | `bash examples/photonic-dragonfly/runs/rank-skewed-128-ns3/run.sh` |
| Legacy synthetic transformer, radix-128, 1,024-rank ns-3 | `bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/run.sh` |
| Legacy analytical, radix-128, 1,024-rank | `bash examples/photonic-dragonfly/runs/analytical-1024/run.sh` |

The original top-level `run*.sh` entrypoints remain as compatibility aliases.
The interrupted full-size attempt and older smoke output are archived in
`runs/partial-1024-ns3/` and `runs/legacy-smoke-1024/`.

## Original requested-shape radix-64 comparison

The original comparison uses 1,024 endpoints and the requested radix-64
Dragonfly shape `p=4, a=8, h=4, g=32`, represented in ASTRA by logical
dimensions `[32, 32]`. The physical packet graph has 256 switches, 1,024
endpoint links, 896 local switch links, and 512 global switch links (2,432
links total). Each switch uses 15 of its 64 ports.

This is the original/in-progress design, not the multi-router alternative.
The original run outputs are kept in its existing scenario folders.

### Original photonic case

Run:

```bash
bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-ns3/run.sh
```

The revised optical model predicts a **-1.463 dB** worst-case margin for this
shape, so its link budget does not close. The scenario explicitly allows
ASTRA ns-3 to study packet performance on the graph; that is not evidence
that the photonic implementation is feasible. The model uses 18 wavelengths
at 32 Gb/s and 16 planes, or 9.216 Tb/s per endpoint. Optical attenuation,
wavelength contention, OCS
reconfiguration, and separate plane queues are not simulated.

The workload is the synthetic four-phase transformer-style trace with
4/8/16/32 MiB all-reduces. It is not a captured AXLearn/Mixtral trace. The
case-specific README records outputs and limitations.

### Original electrical counterpart

Run:

```bash
bash examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-ns3/run.sh
```

This uses the same workload and Dragonfly shape. Its rail count is selected
to match the modeled photonic power as closely as possible (four rails for
the current model). The photonic estimate is 74.563 kW and the electrical
estimate is 75.706 kW; both are assumption-based, not measured. The optical
case fails its link budget, so this is a hypothetical power comparison, not
a feasible photonic baseline. The aggregate-link model assumes ideal
striping and does not model independent rail routing, failures, or imbalance.
Its 1,000 ns per-hop latency is also a draft assumption, not a measured value. See
`runs/electrical-dragonfly-1024-radix64-ns3/README.md` and the generated
`electrical_report.json` for details.

### Software calibration

Run:

```bash
bash examples/photonic-dragonfly/runs/ns3-calibration-8-rank/run.sh
```

This uses ASTRA's bundled 1 MiB all-reduce trace on eight ranks in a
two-switch/two-group Dragonfly. It checks topology generation, ASTRA ns-3
execution, completion detection, and plots. Separately, the combined report
suite reproduces four documented course-starter analytical results within 1%
of their saved device-0 cycle counts. The revised optical model reports
0.000 dB margin because the booster is sized to the modeled threshold. This
analytical software calibration is not measured-hardware validation.

The report suite also runs `run_ns3_link_calibration.sh`: two-rank 64 KiB and
1 MiB all-reduces on a fixed three-link Dragonfly path. It independently
predicts each flow's round-trip propagation plus bottleneck serialization,
checks the derived 340 ns RTT against ASTRA's `maxRtt`, and compares both
ASTRA's analytical baseline and ns-3 flow completion against the prediction.
The output includes per-flow metrics, a calibration plot, and a pass/fail
summary under `runs/ns3-link-calibration/results/report-run/`. This validates
the packet-network path and timing assumptions, not optical loss or OCS
behavior.

## Multi-router radix-64 alternative

The alternative keeps radix 64 and the same 1,024-endpoint workload, but
changes the shape to `p=32, a=2, h=30, g=16` (logical dimensions `[64, 16]`).
It has 32 switches, 1,024 endpoint links, 16 local links, and 480 global
switch links (1,520 links total). Each switch uses 63 of 64 ports: 32
endpoint, one local, and 30 global. This preserves a multi-router group
structure without duplicate switch-pair links. The optical model predicts
**0.000 dB** worst-case margin after sizing the booster to the worst route.
The model leaves no extra link margin.

The approximate estimated-power-match electrical case uses two 800 Gb/s rails. The electrical
estimate is **23.920 kW** versus a modeled photonic reference of **21.798 kW**
(about **9.7% higher**). Both are model estimates, not measured hardware
power. The optical and electrical packet simulations do not model
per-plane/per-rail routing or imbalance.

Run the new photonic/electrical pair sequentially without overwriting the
original requested-shape results:

```bash
bash examples/photonic-dragonfly/run_multirouter_suite.sh
```

Its results are kept under each new scenario's
`results/report-p32-a2-h30/`; copied plots and
`graphs/multirouter_run_status.txt` are separate from the original suite's
`report-run` outputs and `graphs/run_status.txt`.

## Largest-closing-a radix-64 alternative

The `a=16` pair uses `p=32, a=16, h=16, g=2`: 32 switches, 1,024 endpoints,
240 local links, and 256 global links (1,520 physical links total). Every
switch uses 63 of 64 ports. The model closes at **0.000 dB** after sizing the
booster to the worst route; this leaves no extra optical margin.
With the current 1,024-endpoint radix-64 and worst-case-loss assumptions, this
is the largest `a` that closes the modeled link budget and is accepted by the
ASTRA topology writer.

Run the photonic and matched two-rail electrical cases sequentially, without
overwriting the original or `a=2` results:

```bash
bash examples/photonic-dragonfly/run_a16_suite.sh
```

Results go under each case's `results/report-p32-a16-h16/`; copied graphs and
status are under `graphs/` and `graphs/a16_run_status.txt`.

## Legacy radix-128 scenario

The original `runs/full-1024-ns3/` case is preserved unchanged: radix-128 with
`p=64, a=1, h=15, g=16` and logical dimensions `[64, 16]`. It contains the
completed older synthetic-transformer output and is not the current radix-64
comparison.

The course image does not include ASTRA ns-3, but already contains the ASTRA
source and build dependencies. From the repository root on your host, add the
backend in a small overlay image:

```bash
docker build -f Dockerfile.ns3 --build-arg JOBS=1 -t e6488-sim-ns3 .
docker run --rm -it -v "$PWD/work:/work" e6488-sim-ns3
```

The historical case can still be rerun inside the container from
`/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/full-1024-ns3/run.sh
```

The script generates the workload if needed, prepares the physical topology and
ns-3 configuration, and saves:

- `runs/full-1024-ns3/results/config/ns3/dragonfly_1024_topology.txt` —
  generated physical link graph
- `runs/full-1024-ns3/results/config/ns3/network_config.txt` — ns-3 transport,
  queue, and link settings
- `runs/full-1024-ns3/results/config/ns3/logical_topology.json` — ASTRA
  collective dimensions `[64, 16]`
- `runs/full-1024-ns3/results/optical_report.json` — optical loss and bandwidth
  calculations
- `runs/full-1024-ns3/results/ns3/training_ns3.log` — ASTRA run log
- `runs/full-1024-ns3/results/ns3/backend-output/flow_completion.txt` —
  per-flow completion records
- `runs/full-1024-ns3/results/ns3/training_ns3_completion.png` — per-rank
  completion plot
- `runs/full-1024-ns3/results/ns3/training_ns3_flows.png` — flow completion
  times and slowdown relative to the isolated-path baseline
- `runs/full-1024-ns3/results/optical_budget.png` — path-loss budget and ASTRA
  bandwidth inputs
- `runs/full-1024-ns3/results/radix_loss_sweep.png` — loss margins from the
  current model sweep

The flow plot is the most useful view of network contention in this run.
Its baseline is ASTRA ns-3's per-flow estimated completion time without
contention; slowdown above `1x` reflects additional simulated delay from the
network. Neither this plot nor the ASTRA timing models optical attenuation.

The analytical run is available as
`bash examples/photonic-dragonfly/runs/analytical-1024/run.sh`; it does not
model contention and should not be compared numerically with the ns-3 run as if
both used the same network backend. The power and energy estimates in
`work/optical-model/part2_v2.py` are not used by ASTRA's network simulator.

## Shorter rank-skewed ns-3 run

For a quicker network run, use:

```bash
bash examples/photonic-dragonfly/runs/rank-skewed-128-ns3/run.sh
```

This is a **synthetic stress proxy, not a captured ML trace**. It simulates 128
ranks across 16 Dragonfly groups (8 GPUs per group), with 4 x 4 MiB
all-reduces. One deterministic rank per group has 1.25x the base compute time.
All ranks keep the same collective sequence and sizes; only compute durations
vary. The straggler factor is an explicit assumption, not a measured profile.

The smaller design uses radix-32 switches with `p=8`, `a=1`, and `h=15`. It
retains 16 groups and global links, but it is not the same 1,024-endpoint
network. The workload has 2 GiB of aggregate all-reduce input across ranks,
versus 256 GiB for the 1,024-rank, 8 x 32 MiB baseline, so it should create
fewer simulation events; wall-clock speedup has not been measured. Results are
written separately to
`examples/photonic-dragonfly/runs/rank-skewed-128-ns3/results/`.

## Legacy radix-128 synthetic transformer run

To keep the 1,024-endpoint photonic topology while using a shorter workload, run:

```bash
bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/run.sh
```

This generates 1,024 per-rank Chakra traces and runs them on the full
`[64, 16]` Dragonfly. Each synthetic step has four compute/backward phases
(8, 12, 10, and 10 ms base durations), each followed by a global gradient
all-reduce with a 4, 8, 16, or 32 MiB bucket. Rank compute times vary
deterministically, with one rank slowed by 1.25x. The traces have 60 MiB of
all-reduce input per rank, versus 256 MiB in the default workload; runtime
speedup has not been measured.

This is a **synthetic transformer-style proxy, not a captured or exact
Mixtral/AXLearn trace**. The choice to include rank variation is inspired by
public Chakra workload reports; the bucket pattern and timings here are
synthetic, and no raw trace data is copied.
It intentionally uses only global all-reduces to exercise the full Dragonfly;
it does not reproduce Mixtral's tensor/expert-parallel groups, all-to-alls, or
measured timings. The 4% rank jitter and 1.25x straggler are explicit synthetic
assumptions.
The [official Chakra Trace Library](https://github.com/mlcommons/chakra/wiki/Chakra-Trace-Library)
stores raw real-system traces in a Google Drive folder that requires approved
Working Group access. A public
[Mixtral-8x7B analysis](https://github.com/harshanavkis/loom-motivation-experiments/blob/main/m3-sm-share/chakra/README.md)
reports an 8-rank training step and rank skew, but does not publish the raw
rank traces.

## Use a trace from a real ML run

ASTRA replays Chakra traces; it does not execute the model code, load weights,
or run a dataset. Capture one host/device trace per rank from an actual
distributed training run, link the host and device records, and convert each
rank's trace to Chakra protobuf format. For a supported PyTorch trace, Chakra's
documented tools are:

```bash
chakra_trace_link \
  --chakra-host-trace /path/to/host_trace \
  --chakra-device-trace /path/to/device_trace \
  --rank RANK \
  --output-file /path/to/linked_trace.json

chakra_converter PyTorch \
  --input /path/to/linked_trace.json \
  --output /path/to/chakra_trace
```

The [Chakra multi-rank example](https://github.com/mlcommons/chakra/blob/main/trace_collection/post_execution/simple_multirank.py)
shows how to capture host and device traces with PyTorch's execution-trace
observer. It writes one `host.<rank>.json` and `device.<rank>.json` per rank.
After collecting 1,024 ranks, use the helper in the ns-3-enabled container:

```bash
bash examples/photonic-dragonfly/convert_chakra_traces.sh \
  /work/astra-sim/workloads/real_training/raw \
  /work/astra-sim/workloads/real_training/converted

WORKLOAD=/work/astra-sim/workloads/real_training/converted/chakra_trace \
  bash examples/photonic-dragonfly/runs/full-1024-ns3/run.sh
```

The helper links and converts each rank to
`chakra_trace.0.et` through `chakra_trace.1023.et`. Use traces captured from the
actual distributed model run; ASTRA replays the traces but does not execute
training code or reproduce the dataset/model state.

The bundled Chakra Python tools previously had a protobuf gencode/runtime
mismatch. The Docker build regenerates the installed Python binding after
installing Chakra, using the image's matching `protoc`, and checks that it
imports successfully.
If the framework is AXLearn/JAX, the documented Chakra converter's PyTorch
frontend will not directly convert it; an AXLearn/JAX-to-Chakra exporter is
needed. A real trace must match the rank count and communicator layout you
intend to simulate.
