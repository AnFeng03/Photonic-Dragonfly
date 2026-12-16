# Photonic and Electrical Dragonfly Network Evaluation

**Draft status:** Results checked; figure placeholders are intentionally left
for insertion.  
**Simulation:** ASTRA-Sim with the ns-3 packet-network backend.  
**Run status:** All three design suites, calibration, sensitivity cases, and
cross-run report generation completed successfully.

> **Important result:** The `a=2` and `a=16` photonic candidates close the
> modeled optical budget at exactly 0 dB margin, with no engineering reserve.
> The original rate/energy sensitivity matrix found no winner crossover. A
> follow-up rate/delay sweep now brackets a rate crossover for `a=16`, but its
> interpolated threshold is coarse and its power match is not close.

## Abstract

This study compares ASTRA-Sim packet-level models of photonic and electrical
Dragonfly networks using the same 1,024-rank synthetic transformer-style
communication workload. Three radix-64 shapes were evaluated: the original
requested design (`p=4, a=8, h=4, g=32`), a multi-router alternative
(`p=32, a=2, h=30, g=16`), and a largest-closing-a alternative
(`p=32, a=16, h=16, g=2`). The original photonic design fails the modeled
optical loss budget and is retained only as a packet-network comparison. The
two alternatives close at the modeled receiver threshold, but have no
additional optical margin.

The fixed-path ns-3 calibration agrees with an independent round-trip
propagation-plus-serialization estimate: median error is 0.03% and 1.15% for
ASTRA's analytical baseline and 0.83% and 4.24% for ns-3 flow completion time
at 64 KiB and 1 MiB. Four documented ASTRA analytical reference outputs also
reproduce exactly. In the feasible modeled alternatives, the photonic network
has 1.050x (`a=2`) and 1.062x (`a=16`) latest-rank completion speedup over
the electrical model. These gains are conditional on the assumed aggregate
bandwidth and hop latencies; the comparison is not bandwidth matched and
power is estimated rather than measured.

The original two-parameter rate/energy matrix found photonic faster at all
four sampled points. A follow-up rate/delay sweep found an outcome change
between 0.03125x and 0.125x photonic rate at both delay settings. A measured
0.120x point at nominal delay also favors photonic, moving the linear
crossover estimate there to about 0.1154x; the 10x-delay estimate remains
about 0.1201x because that refinement was not run at 10x. Neither threshold
is directly simulated, and the estimated electrical power is 21.67–23.11%
higher than the photonic reference.

## 1. Project overview and scope

The goal is to study how a modeled photonic Dragonfly fabric behaves under a
distributed training-style communication workload, and to compare it with an
electrical Dragonfly baseline. ASTRA-Sim replays Chakra traces; it does not
train a model, load AXLearn/Mixtral weights, or use physical GPUs.

The principal workload has 1,024 simulated ranks and four compute/all-reduce
phases. The per-rank all-reduce buckets are 4, 8, 16, and 32 MiB, with
deterministic rank-time variation and one 1.25x-compute straggler. The
workload is synthetic; it is not a captured AXLearn or Mixtral execution
trace.

The end-to-end metric used in the analysis is the maximum completion cycle
count across ranks (the slowest/latest rank). This captures when the whole
synchronous iteration can finish. Confirm that this is exactly the metric
specified in the course proposal before final submission.

### Network configurations

| Case | Dragonfly shape `(p,a,h,g)` | Switches / physical links | Modeled optical result |
|---|---|---:|---|
| Original | `(4,8,4,32)` | 256 / 2,432 | −1.463 dB; does not close |
| Multi-router | `(32,2,30,16)` | 32 / 1,520 | 0.000 dB; closes at threshold |
| Largest-closing-a | `(32,16,16,2)` | 32 / 1,520 | 0.000 dB; closes at threshold |

The updated source model uses one comb per fiber, 18 wavelengths at 32 Gb/s,
and 16 planes, for 9.216 Tb/s per photonic endpoint. The loss assumptions
include the updated coupling, PIC edge-coupler, switch, and per-fiber-stage
terms. For radix 64, the modeled Benes switch loss is 4.5 dB per switch
crossing and each fiber stage contributes 0.05 dB. The booster is capped at
23 dBm.

For `a=2` and `a=16`, the model sizes booster output to the minimum needed for
the worst route to meet receiver sensitivity. A reported 0 dB margin is
therefore a threshold result, not a practical safety reserve. The original
shape needs 24.463 dBm against the 23 dBm cap and fails by 1.463 dB.

The electrical model uses 800-Gb/s rails, selected to be the nearest
estimated-power match. It assumes ideal aggregate striping across rails and
uses a draft 1,000 ns per-hop latency; neither is a measured hardware result.
For the feasible alternatives it selects two rails (1.6 Tb/s aggregate).
The photonic ASTRA packet model uses 9.216 Tb/s and configured propagation
delays of 10 ns endpoint, 15 ns local, and 150 ns global. These bandwidth and
latency differences are important when interpreting the results.

> **FIGURE 1 PLACEHOLDER — Network designs and model assumptions**  
> Insert a topology diagram for the original, `a=2`, and `a=16` designs.
> Suggested supporting files: `work/astra-sim/graphs/photonic_multirouter_optical_budget.png`
> and `work/astra-sim/graphs/photonic_a16_optical_budget.png`.

## 2. Requirement 1 — Calibration

Two software calibrations were run.

### 2.1 Fixed-path ns-3 calibration

A two-rank all-reduce was run at 64 KiB and 1 MiB over a fixed three-link
Dragonfly path. The independent per-flow prediction is:

`predicted FCT = 2 × sum(one-way path propagation delays) + flow bytes × 8 / bottleneck rate`

The configured one-way path delay is 170 ns, giving 340 ns round-trip
propagation. ASTRA logged `maxRtt=340 ns`. Calibration criteria were a median
absolute error of at most 5% for ASTRA's reported analytical baseline and at
most 25% for ns-3 FCT; both sizes passed.

| All-reduce size | Flows | Derived / logged RTT | Baseline median error | ns-3 FCT median error | Result |
|---:|---:|---:|---:|---:|---|
| 64 KiB | 16 | 340 / 340 ns | 0.03% | 0.83% | Pass |
| 1 MiB | 16 | 340 / 340 ns | 1.15% | 4.24% | Pass |

The wider ns-3 tolerance allows for packetization and protocol overhead
omitted by the simple analytical estimate. This calibrates the configured
packet-network path and timing; it does not validate optical loss,
wavelength-level contention, OCS reconfiguration, or physical hardware.

### 2.2 Documented ASTRA analytical references

Four documented starter examples reproduced their reference cycle counts
exactly:

| ASTRA starter example | Reference cycles | Observed cycles | Error |
|---|---:|---:|---:|
| Ring, 8 NPUs | 64,440 | 64,440 | 0.00% |
| Switch, 8 NPUs | 59,168 | 59,168 | 0.00% |
| Fully connected, 8 NPUs | 9,240 | 9,240 | 0.00% |
| Ring-4 / switch-4, 16 NPUs | 42,510 | 42,510 | 0.00% |

These are analytical software references from the ASTRA starter material,
not measured results from the proposed photonic network.

> **FIGURE 2 PLACEHOLDER — Calibration evidence**  
> Insert `work/astra-sim/graphs/ns3_link_calibration.png` and, if useful,
> `work/astra-sim/graphs/known_analytical_calibration.png`.

**Assessment:** Calibration is demonstrated for the analytical references
and for the modeled ns-3 fixed path. It is not hardware or optical-device
validation.

## 3. Requirement 2 — Photonic/electrical baseline comparison

Each row below compares the same 1,024-rank workload and Dragonfly shape.
The electrical rail count is selected to minimize the difference from the
modeled photonic network power; this is a nearest-integer estimated-power
match, not equal measured power or a bandwidth-matched comparison.

| Shape | Photonic margin | Photonic E2E cycles | Electrical E2E cycles | Photonic speedup | Photonic E2E time change | Estimated power: photonic / electrical |
|---|---:|---:|---:|---:|---:|---:|
| Original `a=8` | −1.463 dB | 49,593,381 | 51,422,708 | 1.037x | −3.56% | 74.563 / 75.706 kW (+1.53%) |
| `a=2` | 0.000 dB | 49,590,058 | 52,071,381 | 1.050x | −4.77% | 21.798 / 23.920 kW (+9.73%) |
| `a=16` | 0.000 dB | 49,608,233 | 52,686,240 | 1.062x | −5.84% | 21.798 / 23.920 kW (+9.73%) |

The original `a=8` case is not a feasible photonic baseline because its
modeled link budget fails. Its result is included only as packet-network
analysis. The primary feasible modeled candidates are `a=2` and `a=16`.
Both close at exactly 0 dB and have no modeled link-budget reserve.

For the feasible alternatives, the photonic aggregate endpoint rate is
9.216 Tb/s, while the two-rail electrical rate is 1.6 Tb/s. The electrical
power estimate is 9.73% higher than the photonic reference estimate. Thus,
the comparison uses the stated nearest-power-matching rule, but the power
match is approximate and the bandwidths and hop latencies differ
substantially. All power figures depend on assumptions and are not measured
power.

> **FIGURE 3 PLACEHOLDER — End-to-end baseline comparison**  
> Insert `work/astra-sim/graphs/report_iteration_comparison.png` and
> `work/astra-sim/graphs/report_e2e_advantage.png`.

> **FIGURE 4 PLACEHOLDER — Optical feasibility and power**  
> Insert `work/astra-sim/graphs/report_optical_margin_comparison.png` and
> the relevant per-topology optical-budget / power plots.

**Assessment:** The same-workload, same-scale comparisons are complete.
Whether the approximate estimated-power match satisfies the proposal's
resource constraint should be confirmed; the original `a=8` photonic case
must not be presented as a feasible photonic implementation.

## 4. Requirement 3 — Sensitivity study

The `a=16` design was evaluated in a 2×2 sweep over photonic aggregate link
rate and the transceiver energy used in the estimated-power match. Energy
changes the photonic power estimate and can change the selected electrical
rail count; it does not directly change photonic packet timing. The 5,000
fJ/bit value is a high-energy stress assumption, not a validated device
specification.

| Photonic rate scale | Energy (fJ/bit) | Photonic / electrical E2E cycles | Electrical rails | Photonic speedup | Faster |
|---:|---:|---:|---:|---:|---|
| 0.125× (1,152 Gb/s) | 259 | 52,257,147 / 52,686,240 | 2 | 1.008x | Photonic |
| 0.25× (2,304 Gb/s) | 259 | 50,919,052 / 52,686,240 | 2 | 1.035x | Photonic |
| 0.125× (1,152 Gb/s) | 5,000 | 52,257,147 / 52,686,240 | 2 | 1.008x | Photonic |
| 0.25× (2,304 Gb/s) | 5,000 | 50,919,052 / 51,837,954 | 3 | 1.018x | Photonic |

Photonic is faster at all four sampled points in this original rate/energy
matrix. **This matrix alone found no winner crossover.** The 5,000 fJ/bit
point is a stress assumption, not a validated device specification.

> **FIGURE 5 PLACEHOLDER — Sensitivity matrix**  
> Insert `work/astra-sim/graphs/dragonfly_sensitivity_matrix.png`. Keep the
> no-crossover result for this rate/energy matrix visible in the caption.

### Follow-up: link rate and global-link delay

A separate `a=16` 2×2 sweep varies photonic rate and global-link propagation
delay. Transceiver energy stays at 259 fJ/bit. Each electrical reference is
run once per rate and reused at both delay settings.

| Photonic rate scale | Global delay | Photonic / electrical E2E cycles | Electrical rails | Photonic speedup | Faster | Electrical power delta |
|---:|---:|---:|---:|---:|---|---:|
| 0.03125× (288 Gb/s) | 1× (150 ns) | 62,078,786 / 52,686,240 | 2 | 0.849× | Electrical | +23.11% |
| 0.120× (1,106 Gb/s) | 1× (150 ns) | 52,257,147 / 52,686,240 | 2 | 1.008× | Photonic | +21.75% |
| 0.125× (1,152 Gb/s) | 1× (150 ns) | 52,257,147 / 52,686,240 | 2 | 1.008× | Photonic | +21.67% |
| 0.03125× (288 Gb/s) | 10× (1,500 ns) | 62,066,722 / 52,686,240 | 2 | 0.849× | Electrical | +23.11% |
| 0.125× (1,152 Gb/s) | 10× (1,500 ns) | 52,253,583 / 52,686,240 | 2 | 1.008× | Photonic | +21.67% |

The winner changes with link rate at both sampled delays: electrical is faster
at 0.03125× and photonic is faster at 0.125×. Linear interpolation estimates
equal E2E time near 0.1154× at 1× delay (about 1.064 Tb/s), using the
0.03125× and 0.120× samples. At 10× delay, the available 0.03125× and
0.125× samples still give a coarse estimate near 0.1201× (about 1.107 Tb/s);
the 0.120× refinement was not run at that delay. Both thresholds are
interpolated, not directly simulated. Notably, the 0.120× and 0.125×
nominal-delay samples have exactly the same latest-rank cycle count despite
their different rates. Treat the interpolation as a bracket estimate, not a
validated linear response curve; this near-plateau makes further direct
sampling preferable if the precise threshold matters.

Changing global delay from 150 ns to 1,500 ns changed the photonic completion
by less than 0.02% and did not change the winner. The slightly lower cycle
count at 10× delay should not be interpreted as a benefit; this workload and
model show little measurable sensitivity to that delay change.

The electrical estimate is 21.67–23.11% higher than the photonic reference at
these points, despite automatic rail selection. Thus, the crossover is
observed under the modeled comparison, but it is not a tightly power-matched
result. The low-rate case is also a packet-rate sensitivity point; the optical
loss budget is not recomputed from that scaled ASTRA rate.

> **FIGURE 5B PLACEHOLDER — Rate/delay crossover**  
> Insert `work/astra-sim/graphs/rate_delay_sensitivity.png`. Show the
> electrical/photonic winner boundary, keep the 1× and 10× delay panels
> separate, and label the 10× delay as a stress case.

**Assessment:** A winner change is now bracketed and an approximate rate
threshold is reported. Requirement 3 has crossover evidence, but the precise
threshold and practical relevance remain qualified. If greater precision is
required, directly sample near 0.115× at 1× delay and near 0.120× at 10× delay.

## 5. Requirement 4 — Performance evaluation and analysis

The E2E results favor the modeled photonic network in all three pairs, but
the original photonic case is optically infeasible. For `a=2` and `a=16`,
photonic completes the iteration about 4.77% and 5.84% sooner, respectively.
The model gives photonic a much higher aggregate endpoint rate (9.216 versus
1.6 Tb/s) and much lower configured per-hop propagation delay than the
electrical baseline's 1,000 ns assumption. These assumptions can explain
much of the E2E difference. The result should not be attributed to an
isolated optical-medium advantage: rate, latency, and resulting queueing
behavior differ together.

Flow-level results show the same distinction between absolute completion
time and slowdown relative to each network's baseline:

| Shape / fabric | Flow FCT p50 | Flow FCT p95 | Flow FCT p99 | Slowdown p95 |
|---|---:|---:|---:|---:|
| `a=2` photonic | 0.373 µs | 3.186 µs | 6.192 µs | 3.126x |
| `a=2` electrical | 6.300 µs | 22.357 µs | 37.875 µs | 1.771x |
| `a=16` photonic | 0.303 µs | 3.099 µs | 5.795 µs | 3.094x |
| `a=16` electrical | 6.259 µs | 22.361 µs | 35.699 µs | 1.727x |

Photonic has lower absolute FCTs in these modeled runs, while its p95
slowdown relative to its own baseline is higher. This indicates a larger
relative tail penalty in the photonic packet runs, even though their
absolute flow completion and E2E times are lower. The flow plots should be
used to discuss congestion and queueing; the current model cannot attribute
such effects to wavelength contention or OCS reconfiguration because those
mechanisms are not simulated.

The electrical model also aggregates rails into a single ideal link bundle:
it does not model independent rail routes, imbalance, or failures. The
photonic source and optical loss model are evaluated separately from ASTRA's
packet simulation. Neither side is a measured implementation.

> **FIGURE 6 PLACEHOLDER — Flow-level performance**  
> Insert `work/astra-sim/graphs/report_flow_slowdown_comparison.png` and
> `work/astra-sim/graphs/report_metrics.csv`-derived flow-tail plots if
> additional detail is needed.

**Assessment:** The runs and generated analysis support a mechanism-based
discussion of the modeled gains and losses. The conclusions must remain
limited to the model assumptions above.

## 6. Requirement status and remaining work

| Requirement | Status from completed run |
|---|---|
| 1. Calibration | **Demonstrated for the software model:** fixed-path ns-3 checks pass at both sizes, and four ASTRA starter analytical references match exactly. Not physical-hardware validation. |
| 2. Baseline comparison | **Data complete, qualified:** same workload and scale; primary candidates are `a=2` and `a=16`. Power is estimated and matched approximately (+9.73% electrical); bandwidth and hop latency differ. Confirm the chosen E2E metric and resource rule against the proposal. |
| 3. Sensitivity | **Crossover bracket found, refined at 1× delay:** the winner changes between 0.03125× and 0.120× at 1× delay and between 0.03125× and 0.125× at 10× delay. Linear estimates are 0.1154× and 0.1201×, respectively; neither is directly simulated. The estimated-power match is 21.67–23.11% off. |
| 4. Performance analysis | **Analysis present with model limits:** E2E and flow metrics are interpreted in terms of rate, configured latency, and queueing. Optical attenuation, wavelength contention, and OCS reconfiguration are outside ASTRA's packet model. |

Before submission:

1. Insert the figure placeholders above.
2. Verify that latest-rank completion cycles and nearest estimated-power
   matching agree with the exact proposal wording.
3. If a more precise sensitivity threshold is required, directly sample near
   0.115× at 1× delay and near 0.120× at 10× delay; retain the measured
   plateau between the 0.120× and 0.125× nominal-delay points as a caveat.
4. Keep the zero-margin feasibility and synthetic-workload limitations
   prominent.

## 7. Generated result files

- Suite status: `work/astra-sim/graphs/all_radix64_run_status.txt`
- Baseline metrics: `work/astra-sim/graphs/report_metrics.csv`
- Performance interpretation: `work/astra-sim/graphs/report_performance_analysis.txt`
- Sensitivity metrics and analysis:
  `work/astra-sim/graphs/dragonfly_sensitivity_metrics.csv` and
  `work/astra-sim/graphs/dragonfly_sensitivity_analysis.txt`
- Follow-up rate/delay sensitivity:
  `work/astra-sim/graphs/rate_delay_sensitivity_metrics.csv` and
  `work/astra-sim/graphs/rate_delay_sensitivity_analysis.txt`
- Calibration analysis:
  `work/astra-sim/graphs/ns3_link_calibration_analysis.txt` and
  `work/astra-sim/graphs/analytical_calibration_metrics.csv`
- Figure assets: `work/astra-sim/graphs/`

The model assumptions are documented in the
[Dragonfly run guide](./DRAGONFLY.md), [optical model README](./work/optical-model/README.md),
and the updated [physical-link summary](<./new_data/Current Overview Documents/physical_link_summary.docx>).
