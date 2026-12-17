# Photonic Dragonfly for distributed training

**ELEN E6488 · Andy Feng Chen**  
Project partners: Martin Trpceski and Roland Yin

**[Read the research paper (PDF, 8 pages)](paper/REPORT_Photonic_Dragonfly.pdf)**

We studied whether optical circuit switches could connect 1,024 GPUs in a Dragonfly network while delivering enough light to each receiver. My contribution was the packet-level evaluation. I used ASTRA-Sim and ns-3 to replay the same synthetic training iteration on photonic and electrical networks, then examined the transfer logs to explain how network performance affected training time.

The [results table](e6488-sim/work/astra-sim/graphs/report_metrics.csv) contains the measurements behind the main comparison. The [runbook](e6488-sim/DRAGONFLY-RUNBOOK.md) gives the commands for reproducing each experiment.

## Submission checklist

| Required item | Where to find it |
|---|---|
| Research paper | [PDF](paper/REPORT_Photonic_Dragonfly.pdf) · [Word document](paper/REPORT_Photonic_Dragonfly.docx) |
| Simulation configurations | [ASTRA-Sim settings](e6488-sim/work/astra-sim/examples/photonic-dragonfly/system.json), [1,024 rank traces](e6488-sim/work/astra-sim/workloads/synthetic_transformer_1024), and the network and topology files for each run below |
| Simulation scripts | [Prepare photonic cases](e6488-sim/work/astra-sim/examples/photonic-dragonfly/prepare_ns3_case.py), [prepare electrical cases](e6488-sim/work/astra-sim/examples/photonic-dragonfly/prepare_electrical_case.py), [run A](e6488-sim/work/astra-sim/examples/photonic-dragonfly/run_multirouter_suite.sh), [run B](e6488-sim/work/astra-sim/examples/photonic-dragonfly/run_a16_suite.sh) and [full runbook](e6488-sim/DRAGONFLY-RUNBOOK.md) |
| Analysis scripts | [Check the paper’s timing and traffic calculations](work/paper/analyze_dragonfly.py) and [generate report graphs](e6488-sim/work/astra-sim/examples/photonic-dragonfly/generate_report_graphs.py) |
| Raw results | The table below links directly to each run’s GPU completion log and 327,680 individual flow records. The [complete archive](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs) also contains the original design, calibration and sensitivity runs. |

### Inputs and raw results by run

| Run | Network input | Connectivity | GPU completion times | Flow completion times |
|---|---|---|---|---|
| A · photonic | [Config](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-multirouter-ns3/results/report-p32-a2-h30/config/ns3/network_config.txt) | [Topology](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-multirouter-ns3/results/report-p32-a2-h30/config/ns3/dragonfly_1024_topology.txt) | [Rank log](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-multirouter-ns3/results/report-p32-a2-h30/ns3/photonic_radix64_multirouter.log) | [Flow records](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-multirouter-ns3/results/report-p32-a2-h30/ns3/backend-output/flow_completion.txt) |
| A · electrical | [Config](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-multirouter-ns3/results/report-p32-a2-h30/config/ns3/network_config.txt) | [Topology](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-multirouter-ns3/results/report-p32-a2-h30/config/ns3/dragonfly_electrical_1024_topology.txt) | [Rank log](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-multirouter-ns3/results/report-p32-a2-h30/ns3/electrical_radix64_multirouter.log) | [Flow records](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-multirouter-ns3/results/report-p32-a2-h30/ns3/backend-output/flow_completion.txt) |
| B · photonic | [Config](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-a16-ns3/results/report-p32-a16-h16/config/ns3/network_config.txt) | [Topology](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-a16-ns3/results/report-p32-a16-h16/config/ns3/dragonfly_1024_topology.txt) | [Rank log](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-a16-ns3/results/report-p32-a16-h16/ns3/photonic_radix64_a16.log) | [Flow records](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/synthetic-transformer-1024-radix64-a16-ns3/results/report-p32-a16-h16/ns3/backend-output/flow_completion.txt) |
| B · electrical | [Config](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-a16-ns3/results/report-p32-a16-h16/config/ns3/network_config.txt) | [Topology](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-a16-ns3/results/report-p32-a16-h16/config/ns3/dragonfly_electrical_1024_topology.txt) | [Rank log](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-a16-ns3/results/report-p32-a16-h16/ns3/electrical_radix64_a16.log) | [Flow records](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs/electrical-dragonfly-1024-radix64-a16-ns3/results/report-p32-a16-h16/ns3/backend-output/flow_completion.txt) |

If GitHub cannot display a large file, download it or use the local check below.

## Main results

The original design fell 1.46 dB short of the receiver threshold. Connecting 32 GPUs to each 64-port switch reduced the longest path from four switch traversals to two. Both revised layouts reached the modeled threshold with **0 dB of reserve**. They use the same physical connections but group the 32 switches differently.

| Paper design | Run directory label | Groups × routers per group | Photonic | Electrical | Iteration time saved |
|---|---|---:|---:|---:|---:|
| A | `multirouter` | 16 × 2 | 49.590 ms | 52.071 ms | 4.77% |
| B | `a16` | 2 × 16 | 49.608 ms | 52.686 ms | 5.84% |

Each time is the completion time of the last GPU. We selected the electrical reference for each layout using estimated network power. B saved more time because its electrical reference was slower. The two photonic runs finished only 18 µs apart. Rank 21 alone required 49.236 ms of computation, leaving little room for faster transfers to shorten either iteration.

The optical model estimates received power. The packet simulations assume established circuits and keep them fixed throughout the iteration. Testing switching interruptions, receiver recovery and reliable operation requires optical hardware.

## Verify the archived results without Docker

From the top of this repository, run the following with Python 3.9 or later. The script uses only the standard library and reads the archived files without changing them.

```bash
python3 work/paper/analyze_dragonfly.py e6488-sim
```

Compare the output with [expected.txt](work/paper/expected.txt). The script checks the topology of all four runs, sums the compute times in the [workload manifest](e6488-sim/work/astra-sim/workloads/synthetic_transformer_1024/manifest.json), and reads the rank and flow logs for Tables IV, V and VII.

- **Timing.** The longest compute chain is 49,236,000 cycles. Subtract it from the last completion time (`T`) to obtain the maximum time a faster network could save (`H`). For photonic A, this gives 354,058 cycles.
- **Traffic.** Each run contains 327,680 flows. A sent 1,800 MiB between groups and B sent 120 MiB. These counts classify transfers by endpoint group. They do not identify the exact route taken by each packet.

## Supporting materials

| Resource | What to look for |
|---|---|
| [Design overview](e6488-sim/DRAGONFLY-OVERVIEW.md) and [technical notes](e6488-sim/DRAGONFLY.md) | Topology parameters, model assumptions and earlier experiments |
| [Physical link summary](new_data/Current%20Overview%20Documents/physical_link_summary.docx) and [Rev3 model](new_data/Simulations%20Rev3/README.md) | Optical design inputs and loss calculations |
| [Optical model in the simulation workspace](e6488-sim/work/optical-model/README.md) | Optical budget calculations used alongside the network experiments |
| [Experiment scripts](e6488-sim/work/astra-sim/examples/photonic-dragonfly) and [run archive](e6488-sim/work/astra-sim/examples/photonic-dragonfly/runs) | Case generation, suite launchers, calibration, original layout and revised designs |
| [Graphs and metrics](e6488-sim/work/astra-sim/graphs) | [Link calibration](e6488-sim/work/astra-sim/graphs/ns3_link_calibration_metrics.csv), [bandwidth and energy sweep](e6488-sim/work/astra-sim/graphs/dragonfly_sensitivity_metrics.csv), and [rate and delay sweep](e6488-sim/work/astra-sim/graphs/rate_delay_sensitivity_metrics.csv) |
| [Project report](e6488-sim/DRAGONFLY-PROJECT-REPORT.md) | Additional experiment notes. Table numbers above refer to the individual IEEE paper. |

## Rerun the simulations with Docker

Use a fresh working copy if you want to preserve the archived outputs. The container writes results back to the mounted workspace.

1. On the host, run `cd e6488-sim` from the top of this repository. **This is the repository root referenced by the runbook.**
2. Follow the [course setup guide](e6488-sim/README.md) to obtain the base image tagged `e6488-sim`. Pulling it from the course registry requires access.
3. Follow [runbook §1](e6488-sim/DRAGONFLY-RUNBOOK.md#1-build-and-enter-the-ns-3-container) to build and enter the ns-3 container. Inside the container, run `cd /work/astra-sim`.
4. Choose a suite below. Run one at a time. [Runbook §2](e6488-sim/DRAGONFLY-RUNBOOK.md#2-recommended-report-suites) describes the outputs and the combined run.

| Experiment | Command inside the container |
|---|---|
| Calibration and original layout | `bash examples/photonic-dragonfly/run_report_suite.sh` |
| Design A, both networks | `bash examples/photonic-dragonfly/run_multirouter_suite.sh` |
| Design B, both networks | `bash examples/photonic-dragonfly/run_a16_suite.sh` |
| Bandwidth and energy sensitivity | `bash examples/photonic-dragonfly/run_sensitivity_suite.sh` |
| Rate and delay sensitivity | `bash examples/photonic-dragonfly/run_rate_delay_sensitivity_suite.sh` |

For individual scenarios, analytical checks and optical-only calculations, see sections 3–5 of the [runbook](e6488-sim/DRAGONFLY-RUNBOOK.md). After a rerun, return to the top of the repository on the host to repeat the Python check.
