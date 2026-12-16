# Dragonfly ASTRA-Sim run guide

This guide covers environment setup, workload choices, commands, and output
locations for the Dragonfly workflows under `work/astra-sim`. For the
experiment design and the completed synthetic-transformer run's results and
figures, see [DRAGONFLY-OVERVIEW.md](./DRAGONFLY-OVERVIEW.md). For the
requirement-by-requirement report draft with the completed run's results and
figure placeholders, see [DRAGONFLY-PROJECT-REPORT.md](./DRAGONFLY-PROJECT-REPORT.md).

## What this experiment does

ASTRA-Sim replays a workload trace against a simulated network. Each trace
rank acts like one simulated accelerator (ASTRA calls it an NPU). The trace
contains compute operations and communication operations such as all-reduce.
ASTRA schedules those operations using the selected network configuration and
reports simulated completion cycles.

This is **not** a model-training run. It does not execute AXLearn, load model
weights, read a dataset, or use 1,024 physical GPUs. The supplied workloads are
synthetic Chakra ET traces. A run with 1,024 ranks represents 1,024 simulated
endpoints.

There are two different ways to model the network:

- **Analytical backend:** quickly estimates communication using configured
  topology, bandwidth, and latency. It does not simulate individual packets or
  packet queue congestion.
- **ASTRA ns-3 backend:** sends simulated packets through a generated physical
  link graph and models packet transport, routing, queues, and congestion. It
  is more detailed and can take longer.

The same default workload can be run on both backends, but their cycle counts
are not an apples-to-apples measure of real GPU training time. The backends
model different things.

## Where things live

Paths in the commands below are relative to `/work/astra-sim` inside the
container. The container's `/work` is mounted to the repository's `work/`
folder on your computer, so generated traces and results persist after the
container exits.

| Location | Contents |
|---|---|
| `examples/dragonfly-approx/` | The original two-level analytical Dragonfly approximation |
| `examples/photonic-dragonfly/` | Optical-model inputs, topology/configuration generators, shared runners, and plotting tools |
| `examples/photonic-dragonfly/runs/` | A folder per runnable scenario, with its own README and `results/`; also contains clearly labeled archives |
| `workloads/` | Per-rank Chakra `.et` workload traces and trace generators |
| `plot_astra_log.py` | Python plotter for ASTRA per-rank completion cycles |

The course image and setup instructions are in the top-level
[README](./README.md). The photonic example also has a
[technical README](./work/astra-sim/examples/photonic-dragonfly/README.md).

## Workloads

The run scripts generate their default synthetic traces when those traces are
missing. A workload path is a **prefix**: ASTRA reads files such as
`training.0.et`, `training.1.et`, and so on.

| Workload | Trace path under `/work/astra-sim` | What each rank does | Where it is used |
|---|---|---|---|
| Default synthetic training iteration | `workloads/training_1024_32MiB_x8/training.<rank>.et` | 100 ms of placeholder compute split across eight phases; each phase is followed by a 32 MiB all-reduce. That is 256 MiB of all-reduce input per rank. All ranks have the same work. | `dragonfly-approx`, photonic analytical, and full 1,024-rank ns-3 |
| 1 MiB all-reduce smoke test | `workloads/dragonfly_1024_allreduce/all_reduce/1024npus_1MB/all_reduce.<rank>.et` | One small 1 MiB all-reduce per rank, copied from ASTRA's bundled microbenchmark trace. It is useful for checking the basic run path, not for modeling a full training step. | `dragonfly-approx` |
| Rank-skewed 128-rank proxy | `workloads/rank_skewed_128_4MiB_x4/training.<rank>.et` | Four 4 MiB all-reduces and 40 ms base compute. One deterministic rank in each group of eight has 1.25x compute time. | Rank-skewed 128-rank ns-3 |
| Synthetic transformer-style step | `workloads/synthetic_transformer_1024/training.<rank>.et` | Four compute/all-reduce phases: base compute times 8, 12, 10, and 10 ms; all-reduce buckets 4, 8, 16, and 32 MiB. Ranks have deterministic timing variation, plus one 1.25x straggler. | Synthetic transformer 1,024-rank ns-3 |
| Calibration all-reduce | `workloads/dragonfly_calibration_8/all_reduce.<rank>.et` | Eight copies of ASTRA's bundled 1 MiB all-reduce microbenchmark. | Eight-rank ns-3 calibration |
| User-provided Chakra trace | User-selected prefix, for example `workloads/real_training/converted/chakra_trace.<rank>.et` | Whatever operations were recorded in the source training trace. The trace rank count and communicator layout must match the simulation. | Full 1,024-rank ns-3, if the trace has 1,024 ranks |

The first four workloads are synthetic. In particular, the transformer-style
trace is **not** an exact Mixtral or AXLearn trace. Its four-phase structure
and rank variation are assumptions, not measurements from a real model run.
The generator writes a `manifest.json` documenting the transformer trace's
parameters and provenance.

## Current radix-64 Dragonfly designs

The current photonic and electrical packet runs use the same Dragonfly shape:
`p=4, a=8, h=4, g=32`, radix 64, and 1,024 endpoints. The ASTRA logical
dimensions are `[32, 32]`. Each plane has 256 switches, 1,024
endpoint-to-switch links, 896 local switch links, and 512 global switch links:
2,432 physical links total. Each switch uses 15 of its 64 ports.

The revised optical model uses 18 wavelengths at 32 Gb/s and 16 planes, or
9,216 Gbps per endpoint. It uses one comb per fiber (no splitter penalty), a
0.85 dB comb coupling loss, 0.85 dB PIC edge couplers, and a 23 dBm booster
limit. For this radix-64 shape, the worst route requires 24.463 dBm of booster
output and has a **-1.463 dB margin**; the link budget does not close. The
radix-64 photonic
runner explicitly allows ASTRA ns-3 to model the packet graph despite that
failure. This is a network-performance experiment on the proposed graph, not
evidence that the optical implementation is feasible. Its report records the
negative margin.

The electrical comparison uses the closest integer 800-Gb/s rail count to
the estimated photonic power (four rails for this original shape). The
electrical estimate is 75.706 kW, versus 74.563 kW for the modeled photonic
network; these are assumption-based estimates, not measured power. The optical
estimate charges every fiber for a booster sized to the worst route, which is
conservative. Because the original photonic link budget fails, this power
comparison is hypothetical and the photonic packet run is not physically
feasible. Independent rail routing, imbalance, and failures are not modeled.
Electrical per-hop latency is the draft assumption of 1,000 ns, not a measured
value.

The two alternatives (`p=32,a=2,h=30,g=16` and `p=32,a=16,h=16,g=2`) each
have two worst-case switch crossings. They close at 0.000 dB when the modeled
booster is sized to the worst route; this leaves no additional optical margin.
Each currently selects two electrical rails. The model estimates 21.798 kW
photonic and 23.920 kW electrical power for each, about a 9.7% difference.
Treat this as a nearest-integer estimated-power match, not as measured power.

The eight-rank software check is a small two-group Dragonfly (`p=4, a=1,
h=1, g=2`) with two switches and nine physical links. It replays ASTRA's
bundled 1 MiB all-reduce trace to check the simulator/configuration path. A
separate two-rank fixed-path ns-3 calibration replays 64 KiB and 1 MiB
all-reduces, predicts round-trip propagation plus bottleneck serialization,
checks the derived 340 ns RTT, and compares both ASTRA's analytical baseline
and measured ns-3 flow completion against the prediction. The combined report
run also reproduces four documented analytical starter results (ring, switch,
fully connected, and hierarchical cases), checking device-0 completion
against saved cycle counts within 1%. These are calibrations of the modeled
software path, not validation against measured hardware or optical behavior.

The old full-size scenario under `runs/full-1024-ns3/` remains the radix-128
design (`p=64, a=1, h=15, g=16`) with logical dimensions `[64, 16]`. It is
preserved for historical comparison, not the current radix-64 requirement.

Before a photonic run starts, the optical model checks the worst-case
link-loss budget. It normally stops if the budget does not close; only the
radix-64 packet-analysis scenario explicitly opts in to continuing. For the
ns-3 case it also writes a static topology file, a logical topology file, and
an ns-3 network configuration. Endpoint and inter-switch delays are derived
from assumed fiber lengths. The model aggregates the optical planes; it does
not simulate:

- Optical attenuation as packet loss or packet timing.
- Wavelength-level contention.
- Optical circuit-switch (OCS) reconfiguration.
- A separately buffered optical switch.
- Memory endpoints in this example.

Consequently, ns-3 results describe packet behavior on the configured static
graph, not a complete physical photonic fabric.

The optical loss model uses 0.05 dB per fiber stage. ASTRA packet delays remain
separate assumptions (2 m endpoint, 3 m local, and 30 m global fiber runs);
the new physical summary does not supply independent measured link lengths.
Existing graph files under `work/astra-sim/graphs/` predate the revised model
and must be regenerated before they are used in a report.

## Prepare Docker

Docker Desktop must be running. The course image `e6488-sim` must be available
locally; see the top-level [README](./README.md) for installing Docker and
getting the course image.

### Analytical workflows

On your computer, from the repository root, start the course container:

```bash
docker run --platform linux/amd64 --rm -it \
  -v "$PWD/work:/work" e6488-sim
```

Inside the container:

```bash
cd /work/astra-sim
```

The course image includes ASTRA's analytical backend. You do not need the ns-3
overlay for the analytical workflows.

### Packet-level ns-3 workflows

Build the separate ns-3 overlay once, on your computer from the repository
root. The build reuses the course image, initializes ASTRA's ns-3 submodule,
builds the ASTRA ns-3 backend, and aligns Chakra's generated protobuf binding
with the installed `protoc`.

```bash
docker buildx build --platform linux/amd64 --load --progress=plain \
  -f Dockerfile.ns3 --build-arg JOBS=1 -t e6488-sim-ns3:latest .
```

`JOBS=1` limits build parallelism to reduce memory use. `--load` makes the
image available to the local Docker engine. Rebuild it if the Dockerfile or
the ASTRA ns-3 source changes.

Start the ns-3 container on your computer:

```bash
docker run --platform linux/amd64 --rm -it \
  -v "$PWD/work:/work" e6488-sim-ns3:latest
```

Then, inside the container:

```bash
cd /work/astra-sim
```

The overlay sets `ASTRA_SIM` and `ASTRA_NS3_BIN`, which the photonic ns-3
scripts use to locate ASTRA and its built network simulator.

## Run each workflow

Run one command at a time from `/work/astra-sim` inside the matching
container. A fresh run normally replaces files with the same names in that
workflow's results folder. Set `OUT` to a new directory if you want to keep
multiple runs.

There are three radix-64 configurations for the same synthetic
transformer-style trace and 1,024 simulated endpoints: the original requested
shape `p=4, a=8, h=4, g=32`, the `a=2` alternative `p=32, a=2, h=30, g=16`,
and the largest-closing-a alternative `p=32, a=16, h=16, g=2`. The original
in-progress run is retained separately and is not overwritten by either
alternative. These cases do not execute a transformer model or use physical
GPUs. The older radix-128 run is also preserved.

### Run the original three report cases sequentially

From `/work/astra-sim` in the ns-3 container:

```bash
bash examples/photonic-dragonfly/run_report_suite.sh
```

This runs the 8-rank ns-3 check, the two-rank fixed-path timing calibration,
and the analytical-reference comparison, then the original requested-shape
(`p=4, a=8, h=4`) radix-64 photonic case and its same-shape electrical
counterpart, one at a time. It keeps existing
`results/` outputs intact by writing this batch under each scenario's
`results/report-run/` directory. Successful completion plots are copied to
`/work/astra-sim/graphs/` with short names. The electrical power figure is an
estimate, not an ASTRA result. A status file is written to
`/work/astra-sim/graphs/run_status.txt`; failed/incomplete runs are reported
there and their partial outputs are not presented as completed simulations.

### Run the multi-router radix-64 alternative separately

After the original run has finished, use this command to run the separate
`p=32, a=2, h=30, g=16` photonic and matched electrical cases:

```bash
bash examples/photonic-dragonfly/run_multirouter_suite.sh
```

This runner does not rerun calibration or replace the original
`results/report-run/` outputs. Its results go to
`results/report-p32-a2-h30/` within each new scenario folder. This alternative
has two switches per group, uses 63 of 64 switch ports, and closes at 0.000 dB
after booster sizing, with no additional optical margin.

### Run the largest-closing-a radix-64 alternative

After the original run has finished, run the matched `a=16` photonic and
electrical cases:

```bash
bash examples/photonic-dragonfly/run_a16_suite.sh
```

This uses `p=32, a=16, h=16, g=2`, retains 1,024 endpoints, and uses 63 of 64
ports per switch. Its modeled worst-case optical margin is 0.000 dB after
booster sizing. The
topology-writer check succeeds with 32 switches, 240 local links, 256 global
links, and 1,520 physical links. The suite does not rerun calibration or
overwrite either prior scenario; it writes to `results/report-p32-a16-h16/`
and records status/plots separately under `graphs/`.

### Run the complete report and requirement suites

After confirming no earlier suite is still running, use:

```bash
bash examples/photonic-dragonfly/run_all_radix64_suites.sh
```

In addition to the three photonic/electrical design suites, this runs the
fixed-path ns-3 calibration, reproduces the four documented analytical
results, and runs four extra 1,024-rank `a=16` sensitivity cases as
photonic/electrical pairs. The matrix varies photonic
aggregate packet-link rate to 0.125x and 0.25x and optical transceiver energy
used for estimated-power matching to 259 and 5,000 fJ/bit. Energy affects
estimated power and electrical rail selection, not packet timing directly.
The 5,000 fJ/bit point is a high-energy stress assumption, not a validated
device specification.
The analysis reports latest-rank completion cycles, speedup, estimated-power
difference, and winner changes; it writes calibration metrics and comparison
plots plus `dragonfly_sensitivity_matrix.png`,
`dragonfly_sensitivity_metrics.csv`, and
`dragonfly_sensitivity_analysis.txt` under `graphs`. Calibration outputs
include `ns3_link_calibration.png`, `ns3_link_calibration_metrics.csv`, and
`ns3_link_calibration_analysis.txt`. The proposal's exact
end-to-end metric still needs confirmation; these artifacts provisionally use
latest-rank completion cycles. The extra simulations make this run longer
than the previous three-suite command; check
`graphs/all_radix64_run_status.txt` before using its output.

### 1. Original analytical Dragonfly approximation

```bash
bash examples/dragonfly-approx/run.sh
```

This is a congestion-unaware analytical approximation with 1,024 ranks and the
default synthetic training workload. Its logical topology is `[128, 8]`. It is
the quick baseline, not the physical topology generated from the photonic
model.

Output: `examples/dragonfly-approx/results/`. The default log is
`training_256MiB.log` and the rank-completion plot is
`training_256MiB_completion.png`.

### 2. Photonic topology with the analytical backend

```bash
bash examples/photonic-dragonfly/runs/analytical-1024/run.sh
```

This uses the default 1,024-rank workload and optical-model-derived analytical
bandwidth and latency on the preserved radix-128 `[64, 16]` mapping. It does
not simulate packet queues or contention and is not the current radix-64
comparison.

Output: `examples/photonic-dragonfly/runs/analytical-1024/results/`. It
contains the generated `config/network.yml`, optical report and plots, ASTRA
log, and rank-completion plot.

### 3. Original requested-shape radix-64 photonic Dragonfly with ns-3

```bash
bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-ns3/run.sh
```

This runs the four-phase synthetic transformer-style workload on the
requested `p=4, a=8, h=4, g=32` `[32, 32]` Dragonfly. The script explicitly
permits ASTRA to run despite the optical model's -1.463 dB margin. Do not
interpret ASTRA completion as proof that this optical link budget is feasible.

Output: `examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-ns3/results/`.

- `config/ns3/` contains the topology, logical topology, packet-network
  configuration, and physical report.
- `optical_report.json` records the loss budget; the radix sweep is omitted
  because the checked-in sweep uses a different memory-endpoint configuration.
- `ns3/` contains the ASTRA log, flow records, and completion/flow plots.

### 4. Original requested-shape electrical Dragonfly comparison

```bash
bash examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-ns3/run.sh
```

This replays the same transformer trace on the same requested `p=4, a=8, h=4`
shape, using an automatically selected integer rail count to approximate the
photonic estimate's network power. See
`results/ns3/electrical_report.json` for the power assumptions, estimate, and
rail-aggregation limitation. The topology and network config are under
`results/config/ns3/`; ASTRA logs, flows, and plots are under `results/ns3/`.

### 5. Eight-rank ns-3 calibration

```bash
bash examples/photonic-dragonfly/runs/ns3-calibration-8-rank/run.sh
```

This runs ASTRA's bundled 1 MiB all-reduce on eight ranks and a two-switch
Dragonfly, then compares its ns-3 output against the analytical backend using
the same trace and logical dimensions. The comparison is a model-to-model
calibration reference, not validation against measured hardware.

Output: `examples/photonic-dragonfly/runs/ns3-calibration-8-rank/results/`.

The report suite also invokes `examples/photonic-dragonfly/run_ns3_link_calibration.sh`.
It saves the fixed-path runs, per-flow CSV, plot, and pass/fail analysis under
`examples/photonic-dragonfly/runs/ns3-link-calibration/results/report-run/`.

### 6. Legacy radix-128 photonic Dragonfly

```bash
bash examples/photonic-dragonfly/runs/full-1024-ns3/run.sh
```

This preserves the original 1,024-rank, `[64,16]`, radix-128 configuration
and default synthetic workload. It is historical context, not the requested
radix-64 photonic case. Its output remains under
`examples/photonic-dragonfly/runs/full-1024-ns3/results/`.

### 7. Smaller rank-skewed 128-rank ns-3 run

```bash
bash examples/photonic-dragonfly/runs/rank-skewed-128-ns3/run.sh
```

This is a smaller synthetic stress case for quicker iteration. It simulates
128 ranks on a scaled 16-group Dragonfly, with four 4 MiB all-reduces, 40 ms
base compute, and one 1.25x-compute straggler in each group of eight. It has
fewer communication events than the full-size default, but it does not
represent the full topology and does not guarantee a particular wall-clock
speedup.

Output: `examples/photonic-dragonfly/runs/rank-skewed-128-ns3/results/`.
The log and two plots are in the results root; generated network files are
under `config/`, and simulator flow data is under `backend-output/`.

### 8. Legacy radix-128 synthetic transformer-style ns-3 run

```bash
bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/run.sh
```

This keeps the old radix-128 1,024-endpoint topology but uses four compute phases and
four global all-reduces with 4, 8, 16, and 32 MiB buckets. It has 60 MiB of
all-reduce input per rank, deterministic rank timing variation, and one
1.25x-compute straggler. It is synthetic, not captured from a transformer
training job.

Output: `examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/results/`.
The generated Chakra traces and `manifest.json` are separate from the run
results, under `workloads/synthetic_transformer_1024/`.

The completed reference run reported 1,024 ranks, from 49,517,083 to
49,590,054 cycles, and 327,680 flows. Flow slowdown versus ASTRA's
isolated-path baseline was p50 1.336x, p95 3.786x, and p99 5.500x. These
results are from this synthetic trace and simulation configuration, not
measured transformer training performance. See
[the experiment overview](./DRAGONFLY-OVERVIEW.md#historical-radix-128-run-results).

### 9. One-megabyte all-reduce smoke test

This smaller test uses ASTRA's bundled 1 MiB all-reduce template. Run it in
the course container:

```bash
bash examples/dragonfly-approx/generate_trace.sh

WORKLOAD=/work/astra-sim/workloads/dragonfly_1024_allreduce/all_reduce/1024npus_1MB/all_reduce \
OUT=/work/astra-sim/examples/dragonfly-approx/results/1mb-smoke \
  bash examples/dragonfly-approx/run.sh
```

The separate `OUT` path prevents this test from replacing the default
analytical run's log and plot. The runner uses fixed filenames inside `OUT`,
so the log is still called `training_256MiB.log` even though this input is the
1 MiB smoke-test trace.

### 10. Replay a user-provided real Chakra trace

ASTRA replays traces; it does not capture traces from a running model. The
converter helper expects 1,024 pairs of PyTorch host and device trace files:
`host.0.json` through `host.1023.json` and `device.0.json` through
`device.1023.json`. Run this in the ns-3 container:

```bash
bash examples/photonic-dragonfly/convert_chakra_traces.sh \
  /work/astra-sim/workloads/real_training/raw \
  /work/astra-sim/workloads/real_training/converted

WORKLOAD=/work/astra-sim/workloads/real_training/converted/chakra_trace \
  bash examples/photonic-dragonfly/runs/full-1024-ns3/run.sh
```

The helper links each host/device pair and converts it to a Chakra ET file.
The resulting trace prefix is `.../converted/chakra_trace`, so the files must
be named `chakra_trace.0.et` through `chakra_trace.1023.et`. The current helper
uses Chakra's PyTorch converter; AXLearn/JAX traces need a JAX-to-Chakra export
step instead. The rank count and communicator layout must fit the network
being simulated.

The official Chakra Trace Library's raw data is access-controlled. No raw
Mixtral or AXLearn trace is included here.

## What happens during an ns-3 run

The full-size runner performs these steps:

1. **Check the workload.** It checks for all rank traces. If the default
   synthetic trace is missing, it generates it. If a custom `WORKLOAD` is
   missing or incomplete, it stops with an error.
2. **Prepare the selected fabric.** Photonic runs evaluate the optical design
   under its worst-case link-loss assumptions and stop if the budget fails,
   unless that scenario explicitly opts in to packet-only analysis. Electrical
   runs generate the same Dragonfly graph with a documented power estimate
   and select the integer rail count closest to that estimate.
3. **Create ASTRA configurations.** Photonic cases write an optical report and
   a static topology; the electrical case writes its power/topology report and
   static topology. Both create ns-3 settings from the ASTRA template.
4. **Run the simulator.** ASTRA reads the Chakra rank traces, system settings,
   no-memory-expansion configuration, physical topology, logical topology,
   and network configuration. ns-3 models traffic over the static graph.
5. **Check and plot the result.** The runner looks for ASTRA's completion
   record. If it is absent, the runner reports failure and does not create
   success plots. If present, it plots per-rank completion and per-flow
   completion/slowdown.

The 128-rank runner follows the same network preparation and plotting process
with 128 endpoints and its scaled topology. The transformer runner first
generates its own 1,024 per-rank traces, then invokes the shared `run.sh`
workflow with the selected photonic or electrical configuration.

The ASTRA `system.json` selects the collective algorithms and other simulator
behavior. The logical topology determines how ranks participate in the
collective; the ns-3 configuration determines physical links, link rate,
delays, queues, and output files. The full-size commands use
`halvingDoubling` for the collective dimensions and an empty communication
group configuration.

## Read the outputs

### Per-rank completion plot

`plot_astra_log.py` reads ASTRA log lines such as
`sys[0] finished, ... cycles` and plots the simulated completion cycles for
each rank. These are simulator cycles, not measured GPU seconds. In an
all-reduce workload, ranks synchronize at collectives; identical workloads
can therefore finish at nearly the same time even when the network is busy.

### Per-flow completion/slowdown plot

`plot_flow_completion.py` reads `flow_completion.txt` and plots flow size
against completion time. Its slowdown is:

```text
simulated flow completion time / ASTRA isolated-path baseline
```

This is a useful indication of additional network delay from contention in
the simulated graph. It is **not** GPU training slowdown, optical loss, or a
comparison against a real GPU run.

### Optical plots and reports

`optical_report.json` and `optical_budget.png` report the modeled optical
loss budget and the bandwidth/latency values passed to ASTRA. The radix sweep
plot compares modeled optical margin across switch radices. These are
link-budget calculations; ASTRA ns-3 does not use optical attenuation to drop
packets or change packet timing.

### Manual plotting

The runners create their plots automatically. To regenerate a plot, pass the
log or flow file and an output path:

```bash
python3 plot_astra_log.py \
  examples/photonic-dragonfly/runs/rank-skewed-128-ns3/results/rank_skewed_128.log \
  --output examples/photonic-dragonfly/runs/rank-skewed-128-ns3/results/rank_skewed_128_completion.png

python3 examples/photonic-dragonfly/plot_flow_completion.py \
  examples/photonic-dragonfly/runs/rank-skewed-128-ns3/results/backend-output/flow_completion.txt \
  --output examples/photonic-dragonfly/runs/rank-skewed-128-ns3/results/rank_skewed_128_flows.png
```

## Keep separate results for repeated runs

By default each workflow reuses its own `results/` folder and filenames.
Rerunning a workflow can replace that workflow's previous files. Set `OUT` to
another path to keep a separate result set:

```bash
OUT=/work/astra-sim/examples/photonic-dragonfly/runs/full-1024-ns3/results/my-run \
  bash examples/photonic-dragonfly/runs/full-1024-ns3/run.sh
```

The completed 128-rank result is preserved in its run folder. The interrupted
full-size run is archived under `runs/partial-1024-ns3/`; it did not report
completion, so treat its flow data and plot as partial. The older
`runs/legacy-smoke-1024/` folder contains an output whose workload provenance
is unknown. Neither archive folder has a runner.
