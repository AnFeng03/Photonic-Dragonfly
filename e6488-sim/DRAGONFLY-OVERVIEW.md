# Photonic Dragonfly ASTRA-Sim experiment

This document describes three radix-64 photonic/electrical Dragonfly
configurations, the 8-rank software check, the workloads, and the historical
radix-128 result. It is an experiment overview, not a run guide. For setup and commands, see
[DRAGONFLY.md](./DRAGONFLY.md).

## In one sentence

The experiment replays one synthetic transformer-style trace through
ASTRA-Sim's ns-3 backend on three 1,024-endpoint radix-64 Dragonfly designs:
the original requested `p=4, a=8, h=4, g=32` shape, a multi-router
`p=32, a=2, h=30, g=16` alternative, and a largest-closing-a
`p=32, a=16, h=16, g=2` alternative. Each has a photonic model and an
electrical packet-network counterpart whose rail count is selected to
approximate the modeled photonic power. The 8-rank run checks the simulator
software path and compares ns-3 timing with an analytical reference. The
packet-level cases do not simulate complete
physical or optical behavior.

The optical source model and ASTRA adapters have since been updated to the
18-wavelength, one-comb-per-fiber assumptions described in `new_data`.
Existing plots and CSVs in `work/astra-sim/graphs/` were generated before
that update and are stale until the revised suites are rerun.

## What came from the course repository

The top-level [course repository](https://github.com/ELENE6488-Fall2026/e6488-sim)
is the environment supplied by the TAs. Its Docker image provides a
consistent Linux environment and installs ASTRA-Sim, Chakra, and the
analytical network tools. The class image is published as
`ghcr.io/elene6488-fall2026/e6488-sim:latest` and tagged locally as
`e6488-sim`. The course Dockerfile clones the upstream
[ASTRA-Sim repository](https://github.com/astra-sim/astra-sim.git) at pinned
commit `4ce9ecf` and installs it at `/opt/astra-sim` inside the image. It
installs Chakra from ASTRA's graph-frontend source. The host-side
`work/astra-sim` tree is the mounted workspace used for the Dragonfly examples,
trace generators, and saved results.

The course image includes ASTRA-Sim's analytical backend, but the ordinary
course image does not build the optional ASTRA ns-3 network backend
(`ENABLE_ASTRA_NS3` defaults to `0` in the course Dockerfile). This project
adds `Dockerfile.ns3`, a small image overlay based on the course image. The
overlay initializes ASTRA's ns-3 submodule and builds the `AstraSimNetwork`
simulator executable that ASTRA uses to run its ns-3 network backend. It also
regenerates the installed Chakra protobuf binding with the image's `protoc`;
this avoids a protobuf generated-code/runtime version mismatch. The result is
a separate `e6488-sim-ns3` image, while the original course image remains
available for analytical runs.

The main pieces are:

| Piece | Role |
|---|---|
| Course Docker image | Supplies ASTRA-Sim, Chakra, Python plotting libraries, and the analytical backend |
| `Dockerfile.ns3` overlay | Adds and builds ASTRA-Sim's ns-3 backend on top of the course image |
| `work/astra-sim/examples/photonic-dragonfly/` | Generates optical-model-derived configurations, runs the cases, and plots results |
| `work/optical-model/` | Supplies the optical Dragonfly model used for link-budget checks, rates, delays, and topology construction |
| `work/astra-sim/workloads/` | Holds generated Chakra traces and the scripts that produce synthetic traces |

The installed ASTRA tree in `/opt/astra-sim` is distinct from the mounted
working tree under `/work/astra-sim`. The run scripts use the installed tree
for simulator binaries, ASTRA templates, and remote-memory configuration. They
use the mounted tree for workload traces, experiment configuration, scripts,
plots, and results.

## How a workload passes through the simulator

The flow of data is:

```text
Per-rank Chakra ET traces
          |
          v
ASTRA-Sim reads compute and collective operations
          |
          +---- analytical backend: bandwidth/latency-based timing model
          |
          +---- ns-3 backend: packet transport over a configured link graph
          |
          v
Completion cycles, logs, and (for ns-3) per-flow network records
```

Each `.et` file describes one simulated rank. ASTRA treats that rank as an
NPU endpoint; it does not launch a process on a physical GPU. Trace nodes
describe work such as compute intervals and collectives. For example, an
all-reduce node describes communication and its message size. ASTRA expands
the collective according to the system and topology configuration, then
models its completion using the selected network backend.

The `system.json` files select simulator behavior, including the
halving/doubling collective algorithm used by these cases. The logical
topology describes how ranks are arranged into collective dimensions. The
network configuration supplies the bandwidth, latency, or physical network
settings used by the backend. The examples use a no-memory-expansion
configuration: their focus is network communication, not memory-capacity
modeling.

In practical terms, ASTRA receives a workload prefix plus its system,
network, and remote-memory configuration. The ns-3 workflow also supplies a
logical topology and the generated physical topology. The workload prefix
identifies the rank files; the topology and system settings tell ASTRA how to
expand and route the collectives described in those files.

## The analytical and ns-3 network models

### Analytical backend

The analytical backend estimates communication from a logical topology,
configured bandwidths, and configured latencies. It is useful for quick
comparisons and sanity checks. It does not create packets or model packet
queues, contention, or per-flow completion times.

There are two analytical examples:

- `dragonfly-approx` is the original simplified two-level approximation. Its
  logical dimensions are `[128, 8]`. It is not the physical graph produced by
  the photonic model.
- The photonic analytical case uses optical-model-derived rates and
  fiber-propagation delays with logical dimensions `[64, 16]`; it is a
  historical radix-128 mapping, not packet-level photonic simulation.

### ASTRA ns-3 backend

The ns-3 backend models packets traveling through a static network graph. In
this project it is used to study packet transport, routing, queues, and
contention for the collectives described by the workload traces. ASTRA
provides the workload and collective behavior; ns-3 provides the configured
packet network.

The original requested radix-64 design uses `p=4, a=8, h=4, g=32` and logical dimensions
`[32, 32]`. Its physical graph has 1,024 endpoint links, 896 local switch
links, and 512 global switch links (2,432 links total) across 256 switches.
Each switch uses 15 of its 64 ports. The photonic case aggregates 16 optical
planes into 9,216 Gbps per endpoint (18 wavelengths x 32 Gb/s x 16 planes).
The revised optical model uses one comb per fiber, 0.85 dB comb and PIC edge
coupling, and a 23 dBm maximum booster. It predicts a **-1.463 dB** worst-case
margin; the required booster output is 24.463 dBm, above the assumed rating.
The run deliberately permits ASTRA ns-3 packet analysis despite this result;
packet completion is not proof of optical feasibility.

The electrical case uses the same Dragonfly shape and workload. Its rail
count is automatically chosen to match estimated network power as closely as
possible (four 800-Gb/s rails for the original shape under the current
assumptions). The estimate scales 275 W per 72 switch ports and uses 1.3
pJ/bit with the four-direction factor. The corresponding optical estimate
uses the one-comb-per-fiber source model, 259 fJ/bit for Tx/Rx PICs, and 10
mW per MZI for switch tuning. It conservatively charges every fiber for a
booster sized to the worst route. These are assumptions, not measured power;
the original photonic link does not close, so its packet result remains
packet-only. The electrical model assumes ideal striping and a draft 1,000-ns
per-hop latency; rail imbalance, independent routes, and failures are not
modeled.

The multi-router radix-64 alternative keeps the endpoint count but changes
the Dragonfly shape to `p=32, a=2, h=30, g=16`. It has 32 switches, 1,024
endpoint links, 16 local switch links, and 480 global switch links (1,520
physical links total). Each switch uses 63 of 64 ports: 32 endpoint ports,
one local port, and 30 global ports. Its modeled worst-case path crosses two
switches, and the optical model predicts that the link **closes at 0.000 dB**
with a booster sized exactly to the modeled worst path. The margin is zero
because the model sizes the booster to the threshold; it is not extra design
margin.

Its electrical case uses the same topology and workload and currently
selects two 800-Gb/s rails. The photonic power estimate is **21.798 kW** and
the electrical estimate is **23.920 kW** (about 9.7% higher). Estimates use
different technology assumptions and apply worst-route booster power to all
fibers; they are an approximate power match, not measured power. This
alternative remains in separate run folders.

The largest-closing-a alternative uses `p=32, a=16, h=16, g=2`. It also has
32 switches, 1,024 endpoint links, and 1,520 total physical links, with 240
local and 256 global switch links. Each switch uses 63 of 64 ports. Like the
`a=2` alternative, its modeled worst path crosses two switches and closes at
**0.000 dB** after booster sizing. The ASTRA topology writer accepts this
duplicate-free graph. The `a=16` case is the largest `a` found for the
1,024-endpoint radix-64 design under the current worst-case optical-loss
assumptions; it does not replace the `a=2` case.

The 8-rank software check uses a two-group Dragonfly (`p=4, a=1, h=1, g=2`),
with two switches and nine physical links. It replays ASTRA's bundled 1-MiB
all-reduce microbenchmark and checks that the generator, ASTRA ns-3, completion
detection, and plotting path work. A separate two-rank fixed-path ns-3
calibration runs 64-KiB and 1-MiB all-reduces. It compares the independently
calculated round-trip propagation-plus-serialization time with ASTRA's
reported baseline and ns-3 flow-completion times, and checks the configured
RTT against the `maxRtt` log value. The combined report run also reproduces
the four documented analytical starter examples (ring, switch, fully
connected, and hierarchical) within 1%. This is calibration of the modeled
software path, not validation against measured hardware or optical behavior.

The combined report runner also adds a controlled 2x2 sensitivity matrix on
the 1,024-rank `a=16` case, running photonic/electrical pairs at each point.
It varies aggregate photonic packet-link rate to 0.125x and 0.25x and optical
transceiver energy used for estimated-power matching to 259 and 5,000 fJ/bit.
Energy affects estimated photonic power and electrical rail selection, not
packet timing directly; 5,000 fJ/bit is a high-energy stress assumption, not
a validated device specification. The analysis reports latest-rank completion cycles,
speedup, estimated-power difference, and winner changes. It writes a CSV,
heatmap, and text analysis; all simulation outputs must be regenerated before
citing them.

The earlier radix-128 full-size graph remains under
`runs/full-1024-ns3/`: logical dimensions `[64, 16]`, `p=64, a=1, h=15,
g=16`, 16 switches, and 1,144 links. That configuration and its completed
results are historical and are not either radix-64 design.

The 128-rank case uses the same 16-group structure at a smaller scale: eight
endpoints per group, 16 switches, and 120 inter-group links. It has 248
physical links in total and is not the same network as the 1,024-endpoint
case.

### What “photonic” means here

The optical model checks whether the selected design's worst-case link-loss
budget closes. It also supplies modeled bandwidths and assumed fiber lengths
from which propagation delays are derived. The topology generator writes a
static graph and network configuration for ASTRA ns-3.

Optical attenuation is **not** applied to ns-3 packet timing or packet loss.
The simulation does not model wavelength-level contention, OCS
reconfiguration, or a separately buffered optical switch. The optical
link-budget report and the ns-3 packet results are related inputs and outputs,
but they are different models.

## Workloads and what they represent

All included workloads are traces, not model programs. The synthetic
generators write Chakra ET protobuf files, one trace per rank. They do not
perform matrix multiplication on a GPU or train a neural network. The
1 MiB smoke workload is a bundled simulator microbenchmark rather than a
captured model-training trace.

| Workload | Trace shape | Purpose and caveats |
|---|---|---|
| Default synthetic training iteration | 1,024 ranks; 100 ms of placeholder compute split over eight phases, each followed by a 32 MiB all-reduce; 256 MiB all-reduce input per rank | Shared baseline for `dragonfly-approx`, the photonic analytical case, and the full-size photonic ns-3 case. All ranks have the same work. This is not an AXLearn trace. |
| 1 MiB all-reduce smoke test | 1,024 rank files made from ASTRA's bundled 1 MiB all-reduce template | Checks the basic trace-and-simulator path with a small collective. It is a microbenchmark, not a training iteration. |
| Eight-rank software check | 8 ranks using ASTRA's bundled 1 MiB all-reduce trace | Checks ns-3 preparation and execution on a compact two-switch Dragonfly; separate from the documented analytical reference reproduction. |
| Rank-skewed proxy | 128 ranks; four 4 MiB all-reduces; 40 ms base compute; one rank per group of eight at 1.25x compute | A smaller synthetic stress case with explicit rank imbalance. The straggler selection is deterministic, but the scale factor is an assumption, not a measured profile. |
| Synthetic transformer-style step | 1,024 ranks; four phases with base compute of 8, 12, 10, and 10 ms and all-reduces of 4, 8, 16, and 32 MiB | Shared workload for the radix-64 photonic and electrical Dragonfly comparison; also used by the preserved radix-128 run. It has 60 MiB of all-reduce input per rank, 4% rank jitter, and one 1.25x straggler. It is not an exact Mixtral or AXLearn trace. |
| User-provided Chakra trace | The trace's own rank count and recorded operations | The closest representation of a real workload when collected from an actual training run and matched to the simulated rank count and communicator layout. |

The default 1,024-rank trace is shared so the network model can be changed
while keeping the synthetic work fixed. The 128-rank proxy reduces the number
of endpoints and communication volume, but also changes the topology. The
transformer-style proxy keeps the full endpoint count while reducing
all-reduce volume and adding timing variation. Its “realistic-shaped” label
describes the synthetic structure only; it is not evidence that the timings
match a real training job.

### Workload used in the full-size transformer runs

Each synthetic transformer-style rank trace has four ordered compute/all-reduce
phases:

| Phase | Base compute | All-reduce bucket |
|---|---:|---:|
| 1 | 8 ms | 4 MiB |
| 2 | 12 ms | 8 MiB |
| 3 | 10 ms | 16 MiB |
| 4 | 10 ms | 32 MiB |

The bucket sizes sum to 60 MiB of all-reduce input per rank. Compute timing
varies by rank using deterministic synthetic jitter, and one designated rank
has a 1.25x compute multiplier. The generated manifest identifies rank 21 as
the designated straggler. These values are constructed assumptions, not
measurements from a transformer or an AXLearn/Mixtral training job.

### Real Chakra traces

ASTRA can replay Chakra traces captured from a real distributed training
run. The helper in this project links PyTorch host and device trace files for
each rank and converts them to Chakra ET files. A full-size replay expects
1,024 rank traces and a compatible communicator layout.

The real trace material investigated for this work is not bundled here. The
official Chakra Trace Library's raw files require approved access; public
analysis material is not a substitute for the raw per-rank traces. The helper
uses Chakra's PyTorch converter. AXLearn is based on JAX, so an AXLearn/JAX
trace needs a compatible JAX-to-Chakra export path rather than assuming the
PyTorch converter can read it.

## What the outputs mean

Each runnable scenario has a separate `results/` folder under
`work/astra-sim/examples/photonic-dragonfly/runs/`. Workload traces live under
`work/astra-sim/workloads/`, separately from simulation results.

| Output | What it tells you |
|---|---|
| ASTRA log | Whether the trace completed and the simulator's reported completion cycles |
| Per-rank completion plot | Simulated completion cycles by rank; these are not measured GPU seconds |
| `flow_completion.txt` | Per-flow completion records produced by the ns-3 run |
| Flow completion/slowdown plot | Flow completion behavior and slowdown relative to ASTRA's isolated-path baseline |
| Physical/logical topology files | The generated graph and how its endpoints map to ASTRA collective dimensions |
| Optical report and plots | Modeled loss margin, bandwidth inputs, and radix-sweep results; not packet-level optical effects |

The per-rank graph can be nearly flat when ranks have identical traces and
synchronize at all-reduces. That does not mean the network has no contention.
The flow plot is more informative for ns-3 network contention. Its slowdown
compares simulated flow completion with an isolated-path estimate; it is not
the slowdown of GPU training against a real machine.

Analytical and ns-3 cycle counts should not be treated as a direct performance
comparison. Likewise, the scaled 128-rank topology is not a substitute for
the full-size network when drawing conclusions about endpoint count or
full-scale behavior.

## Historical radix-128 run results

The following results are from the preserved **radix-128** run at
`runs/synthetic-transformer-1024-ns3/`, with the old `[64, 16]` topology.
They do **not** represent the current radix-64 photonic or electrical cases.
ASTRA reported completion for all 1,024 simulated ranks. Completion ranged
from **49,517,083 to 49,590,054 simulated cycles**, with rank 53 finishing
latest. The ns-3 output contained **327,680 flow records**. Flow slowdown
relative to ASTRA's isolated-path baseline was **1.336x at p50, 3.786x at
p95, and 5.500x at p99**.

These are simulator outputs under the stated synthetic workload and model
assumptions. They are not elapsed wall-clock time, measured GPU training time,
or a validated prediction of a physical photonic Dragonfly.

### Figures

**Figure 1. Rank completion.** Each point shows the completion cycle reported
for one simulated rank; the right panel summarizes the latest rank completion.

[![Synthetic transformer rank completion](./work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/results/ns3/synthetic_transformer_1024_completion.png)](./work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/results/ns3/synthetic_transformer_1024_completion.png)

**Figure 2. Flow completion and slowdown.** The left panel shows flow size
against simulated completion time, colored by slowdown; the right panel shows
the slowdown distribution relative to the isolated-path baseline.

[![Synthetic transformer flow completion and slowdown](./work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/results/ns3/synthetic_transformer_1024_flows.png)](./work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/results/ns3/synthetic_transformer_1024_flows.png)

**Figure 3. Optical budget and ASTRA analytical inputs.** This is the optical
model's link-budget calculation and bandwidth mapping; optical attenuation
does not affect the ns-3 packet results.

[![Photonic Dragonfly optical budget](./work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/results/optical_budget.png)](./work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/results/optical_budget.png)

**Figure 4. Radix loss sweep.** This separate sweep compares candidate switch
radices for 1,024 GPUs plus 64 memory endpoints. The simulated topology in this
run has 1,024 GPUs and no memory endpoints, so the sweep is related design
context, not an exact sweep of the run's configuration. Radix 128 has a margin
close to zero and therefore a very small bar.

[![Optical link margin by switch radix](./work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/results/radix_loss_sweep.png)](./work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/results/radix_loss_sweep.png)

The ASTRA log, flow records, and first two figures are in
`work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/results/ns3/`.
The optical report and latter two figures are in that run's `results/`
directory. The generated Chakra traces and provenance manifest are in
`work/astra-sim/workloads/synthetic_transformer_1024/`.

## Preserved historical runs

The per-scenario run folders also keep outputs from earlier experiments:

- `runs/rank-skewed-128-ns3/` contains a completed 128-rank run and its
  generated configs, flow data, log, and plots.
- `runs/partial-1024-ns3/` contains an interrupted 1,024-rank ns-3 attempt.
  ASTRA did not report completion, so its flow data and chart are partial.
- `runs/legacy-smoke-1024/` contains older output whose workload provenance
  is unknown; it should not be treated as a benchmark.

These are archives for reference, not additional network or workload
definitions.
