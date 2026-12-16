# Dragonfly Run-Command Book

This is the quick command reference for the Dragonfly experiments. Commands
inside the container assume you have already entered `/work/astra-sim`; for
experiment details and modeling caveats, see [DRAGONFLY.md](./DRAGONFLY.md)
and [DRAGONFLY-OVERVIEW.md](./DRAGONFLY-OVERVIEW.md).

## 1. Build and enter the ns-3 container

Run on your computer from the repository root; the course image `e6488-sim`
must already be available locally (see the [repository setup guide](./README.md)):

```bash
docker buildx build --platform linux/amd64 --load --progress=plain \
  -f Dockerfile.ns3 --build-arg JOBS=1 -t e6488-sim-ns3:latest .
docker run --platform linux/amd64 --rm -it \
  -v "$PWD/work:/work" e6488-sim-ns3:latest
```

Inside the container, go to the ASTRA-Sim workspace:

```bash
cd /work/astra-sim
```

The mounted `work/` directory keeps generated traces, reports, logs, and plots
on your computer after the container exits; rebuild the image only after
changing the ns-3 Docker overlay or backend source.

## 2. Recommended report suites

Run one suite at a time; suites run their cases sequentially and keep outputs
in separate report folders.

| Command | What it runs and optical result |
|---|---|
| `bash examples/photonic-dragonfly/run_report_suite.sh` | Runs the 8-rank smoke test, fixed-path ns-3 and analytical calibrations, the original `p=4,a=8,h=4,g=32` photonic case (**does not close: −1.463 dB**, packet-analysis only), and an electrical case with the closest estimated-power match. |
| `bash examples/photonic-dragonfly/run_multirouter_suite.sh` | Runs the `p=32,a=2,h=30,g=16` photonic/electrical pair; the photonic model closes at **0.000 dB** after sizing a booster to the modeled worst path. |
| `bash examples/photonic-dragonfly/run_a16_suite.sh` | Runs the `p=32,a=16,h=16,g=2` photonic/electrical pair; the photonic model closes at **0.000 dB** after sizing a booster to the modeled worst path. |
| `bash examples/photonic-dragonfly/run_rate_delay_sensitivity_suite.sh` | Optional separate `a=16` crossover search over photonic link-rate and global-delay scales; it does not rerun the three design suites. |

To run all three suites one after another overnight, use:

```bash
bash examples/photonic-dragonfly/run_all_radix64_suites.sh
```

This runs the original suite, then `a=2` and `a=16`. The original suite keeps
the 8-rank ns-3 software smoke test, adds a two-rank fixed-path timing
calibration at 64 KiB and 1 MiB, and separately reproduces four documented
ASTRA analytical starter results. After the three main suites
succeed, it runs four additional 1,024-rank `a=16` sensitivity cases as
photonic/electrical pairs: photonic aggregate link rate is scaled to 0.125x
and 0.25x, and the optical transceiver energy used in estimated-power matching
is set to 259 and 5,000 fJ/bit. This produces a 2x2 matrix with one pair per
cell. Energy changes the power estimate and selected electrical rail count;
it is not a direct optical packet-timing model, and 5,000 fJ/bit is a
high-energy stress assumption rather than a validated device specification.
The suite records status in
`graphs/all_radix64_run_status.txt`; if every case succeeds, it generates the
cross-run and sensitivity graphs, metrics CSVs, and analysis text. The
expanded run therefore takes longer than the earlier three-suite command.

Suite output locations:

| Suite | Results | Graphs and status |
|---|---|---|
| Original | Each case's `results/report-run/` | `graphs/` and `graphs/run_status.txt` |
| `a=2` alternative | Each case's `results/report-p32-a2-h30/` | `graphs/` and `graphs/multirouter_run_status.txt` |
| `a=16` alternative | Each case's `results/report-p32-a16-h16/` | `graphs/` and `graphs/a16_run_status.txt` |

The updated source model uses 18 wavelengths at 32 Gb/s across 16 planes:
**9.216 Tb/s per simulated endpoint**. Electrical runs automatically select
the integer 800-Gb/s rail count that most closely matches estimated network
power (currently 4 rails for the original shape and 2 for each alternative).
This is an approximate estimated-power match, not a bandwidth-matched comparison; the
original photonic topology also fails its optical budget.

The combined command starts the original suite from the beginning, so do not
run it while that suite is already in progress; let the current run finish
first or use only the remaining suite commands.

To explore a possible sensitivity crossover without rerunning the design
suites, run:

```bash
bash examples/photonic-dragonfly/run_rate_delay_sensitivity_suite.sh
```

This separate 2x2 experiment pairs photonic link-rate scales 0.03125x and
0.125x with global-delay scales 1x and 10x. It runs four photonic cases and
reuses two electrical references, one per rate, for six ASTRA simulations
total. An additional matched pair at 0.120x rate and 1x delay refines the
nominal-delay bracket; it produces the same latest-rank cycle count as the
0.125x point despite the lower rate. The 10x delay is a stress assumption,
not a measured deployment distance. Outputs are isolated under
`examples/photonic-dragonfly/runs/sensitivity-a16-rate-delay/` and
`graphs/rate_delay_sensitivity_*`; it does not modify the original 2x2
bandwidth/energy sensitivity results. A 1,024-rank workload means each point
still simulates 1,024 ranks; it is not a requirement for 1,024 sweep points.
The recorded 2x2 run found electrical faster at 0.03125x and photonic faster
at 0.125x for both delay settings. Including the 0.120x refinement gives a
linear crossover estimate of about 0.1154x at 1x delay; the 10x estimate
remains about 0.1201x because no 0.120x/10x run was made. Both are
interpolations, not measured thresholds; the equal cycle counts at 0.120x and
0.125x also caution against assuming a linear response.

To regenerate the rate/delay CSV, analysis text, and separate-delay-panel
plot from completed results without rerunning ASTRA, from `/work/astra-sim`:

```bash
python3 examples/photonic-dragonfly/analyze_rate_delay_sensitivity.py \
  --results-root examples/photonic-dragonfly/runs/sensitivity-a16-rate-delay/results \
  --csv graphs/rate_delay_sensitivity_metrics.csv \
  --plot graphs/rate_delay_sensitivity.png \
  --analysis graphs/rate_delay_sensitivity_analysis.txt \
  --include-refinement
```

### Automatically generated graphs

On successful completion, the suites copy these plots to `/work/astra-sim/graphs/`:

- Original suite: 8-rank calibration rank/flow plots, fixed-path calibration
  plot and metrics, analytical-reference plot and metrics; photonic and
  electrical rank-completion and flow plots; photonic optical-budget and
  electrical power-estimate plots.
- `a=2` suite: photonic and electrical rank-completion and flow plots;
  photonic optical-budget and electrical power-estimate plots.
- `a=16` suite: photonic and electrical rank-completion and flow plots;
  photonic optical-budget and electrical power-estimate plots.

Each main suite also writes its own status file (`run_status.txt`,
`multirouter_run_status.txt`, or `a16_run_status.txt`); the fixed-path and
analytical calibration metrics and sensitivity artifacts are saved under
`graphs/`.
The four sensitivity pairs are saved under
`examples/photonic-dragonfly/runs/sensitivity-a16-bandwidth-energy/results/`.
Check all status files before using plots, since partial results from a failed
run are not final.

The combined runner additionally writes `report_iteration_comparison.png`,
`report_flow_slowdown_comparison.png`, `report_optical_margin_comparison.png`,
`report_e2e_advantage.png`, `report_metrics.csv`, and
`report_performance_analysis.txt` to `graphs/`. The fixed-path ns-3 calibration is saved as `ns3_link_calibration.png`,
`ns3_link_calibration_metrics.csv`, and `ns3_link_calibration_analysis.txt`.
The known-result analytical calibration is saved as
`known_analytical_calibration.png` and `analytical_calibration_metrics.csv`;
sensitivity is saved as
`dragonfly_sensitivity_matrix.png`, `dragonfly_sensitivity_metrics.csv`, and
`dragonfly_sensitivity_analysis.txt`. To regenerate the cross-run comparison
plots from completed suite results without rerunning ASTRA, use:

```bash
python3 examples/photonic-dragonfly/generate_report_graphs.py
```

## 3. Individual ASTRA-Sim scenarios

These commands run a single case instead of its batch suite; by default they
write under that case folder's `results/`, so set `OUT` to a new directory if
you want to preserve an earlier individual run, for example:

```bash
OUT="$PWD/examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-a16-ns3/results/my-run" \
  bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-a16-ns3/run.sh
```

| Command | Configuration and one-sentence description |
|---|---|
| `bash examples/photonic-dragonfly/runs/ns3-calibration-8-rank/run.sh` | An 8-rank, 1-MiB all-reduce checks the ns-3 software path on `p=4,a=1,h=1,g=2`; its booster is sized to the modeled worst path. |
| `bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-ns3/run.sh` | The requested 1,024-rank `p=4,a=8,h=4,g=32` photonic case has **−1.463 dB** margin and deliberately runs ASTRA only for packet-network analysis. |
| `bash examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-ns3/run.sh` | The same requested radix-64 shape runs electrically using the rail count selected for the closest estimated-power match; its photonic reference does not close. |
| `bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-multirouter-ns3/run.sh` | The `p=32,a=2,h=30,g=16` photonic alternative uses 63/64 ports and closes with a booster sized exactly to the modeled worst path. |
| `bash examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-multirouter-ns3/run.sh` | The `a=2` electrical graph uses the rail count selected for the closest estimated-power match. |
| `bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-a16-ns3/run.sh` | The `p=32,a=16,h=16,g=2` photonic alternative uses 63/64 ports and closes with a booster sized exactly to the modeled worst path. |
| `bash examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-a16-ns3/run.sh` | The `a=16` electrical graph uses the rail count selected for the closest estimated-power match. |
| `bash examples/photonic-dragonfly/runs/rank-skewed-128-ns3/run.sh` | A 128-rank radix-32 synthetic skew workload uses `p=8,a=1,h=15,g=16`; the revised model sizes its booster against the worst route. |

The electrical runners model aggregate link rates, not independently routed
rails; an optical-margin value shown for an electrical case describes its
matched photonic reference, not the electrical fabric.

## Research-requirement check

The course project calls for calibration, a photonic/electrical baseline
comparison at matched resources or power, a sensitivity study over at least
two design parameters, and performance analysis. The current artifacts cover
these unevenly:

| Requirement | Evidence and remaining gap |
|---|---|
| Calibration | The combined run quantitatively checks a two-rank ns-3 fixed path against round-trip propagation plus bottleneck serialization at 64 KiB and 1 MiB; it also checks the configured 340 ns RTT, ASTRA's analytical baseline (within 5%), and ns-3 FCT (within 25%). Four documented course-starter analytical outputs are separately reproduced within 1%, and the 8-rank ns-3 run remains a software smoke test. This validates the modeled simulator/configuration path, not measured hardware or optical behavior. |
| Baseline comparison | The full-size pairs use the same 1,024-rank trace and Dragonfly shape within each topology. Electrical rails are selected for the nearest estimated-power match. Estimates are assumption-driven; the original photonic case does not close, so only `a=2` and `a=16` are feasible modeled photonic candidates. The comparison uses latest-rank completion cycles provisionally; the proposal's exact end-to-end metric still needs confirmation. |
| Sensitivity | The combined run executes four matched photonic/electrical `a=16` cases, sweeping aggregate photonic packet-link rate (0.125x/0.25x) and optical transceiver energy (259/5,000 fJ/bit), which affects estimated power and electrical rail selection. It reports E2E cycles, speedup, estimated-power difference, and winner/crossover analysis. If no winner changes within the tested range, the analysis says so rather than claiming a crossover. |
| Performance evaluation and analysis | Rank-completion, flow-completion/slowdown, optical-budget, estimated-power, documented-reference calibration, paired E2E advantage, and sensitivity plots/metrics are generated. The report analysis identifies the modeled endpoint-rate and power differences while noting that ASTRA does not simulate optical attenuation, wavelength contention, or OCS reconfiguration. |

After changing the optical model, previous graphs and CSVs remain historical
until regenerated. Check each suite status before using any output.

## 4. Legacy and analytical scenarios

| Command | One-sentence description |
|---|---|
| `bash examples/photonic-dragonfly/runs/full-1024-ns3/run.sh` | The historical 1,024-rank radix-128 `p=64,a=1,h=15,g=16` photonic topology is checked using the revised source model; rerun before relying on archived plots. |
| `bash examples/photonic-dragonfly/runs/synthetic-transformer-1024-ns3/run.sh` | This legacy radix-128 case uses the synthetic transformer-style trace; its saved results predate the revised source model. |
| `bash examples/photonic-dragonfly/runs/analytical-1024/run.sh` | The congestion-unaware analytical backend uses the legacy radix-128 mapping and does not simulate packets or queues. |
| `bash examples/dragonfly-approx/run.sh` | The simplified analytical `[128,8]` Dragonfly runs the default 1,024-rank synthetic workload without an optical-loss model. |

For the analytical 1-MiB smoke test, run:

```bash
bash examples/dragonfly-approx/generate_trace.sh
WORKLOAD=/work/astra-sim/workloads/dragonfly_1024_allreduce/all_reduce/1024npus_1MB/all_reduce \
  bash examples/dragonfly-approx/run.sh
```

The archived `runs/partial-1024-ns3/` and `runs/legacy-smoke-1024/` folders
preserve old outputs but do not have standalone run scripts.

## 5. Optical-model-only commands

Run an automatic radix sweep (this does not launch ASTRA-Sim):

```bash
python3 /work/optical-model/optical_dragonfly_sim.py \
  --gpus 1024 --memory 0 --sweep 16,32,64,128
```

Check one explicit topology, such as the `a=16` design, without writing a CSV:

```bash
python3 /work/optical-model/optical_dragonfly_sim.py \
  --gpus 1024 --memory 0 --radix 64 --single \
  --p 32 --a 16 --h 16 --json --no-csv
```

`margin >= 0 dB` means the optical model closes for all endpoint pairs;
negative margin means it does not. A model result alone does not prove that a
topology is ASTRA-writer-compatible or that a full ASTRA workload completes.
