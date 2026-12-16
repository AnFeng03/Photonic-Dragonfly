# Optical Dragonfly model

This model estimates Dragonfly topology/bandwidth, worst-case optical link
loss, booster requirements, and a source-energy estimate. It is separate from
ASTRA-Sim: it does not simulate packet traffic, congestion, OCS reconfiguration,
or physical training.

## Current source and link assumptions

The current configuration follows the physical-link summary in
`new_data/Current Overview Documents/physical_link_summary.docx`:

- One dual-ring Kerr comb source per fiber; comb power is **not split** among
  fibers. The weakest of 18 modeled wavelengths is 1 mW on chip, with 201.6
  GHz spacing and 32 Gb/s per wavelength.
- Comb-to-fiber coupling is 0.85 dB. The comb pump and heater inputs are
  180 mW, 35% pump wall-plug efficiency, and 102 mW of heaters.
- An erbium booster is sized to the modeled worst path when needed, with a
  23 dBm total-output limit and 10% wall-plug efficiency. In this model the
  worst-path-sized output is applied to every route for conservative power
  estimation; path-specific booster allocation is not simulated.
- Tx/Rx edge couplers are 0.85 dB each; the fixed Tx/Rx PIC terms include a
  single interleaver stage, modulator penalties, off-resonance loss, and
  receiver filter loss.
- Each fiber segment contributes 0.05 dB. Benes switch loss is 3.45, 4.0,
  4.5, or 5.0 dB for radices 16, 32, 64, or 128, respectively.

The 16 planes each carry 18 x 32 Gb/s, so ASTRA's aggregated endpoint rate is
**9.216 Tb/s**. Fiber-propagation delays written to ASTRA remain separate
assumptions (2 m endpoint, 3 m local, 30 m global); the 0.05 dB optical
fiber-stage loss does not specify those network delays.

## Current radix-64 cases

| Shape `(p,a,h,g)` | Worst switch crossings | Booster needed | Modeled margin |
|---|---:|---:|---:|
| `(4,8,4,32)` | 4 | 24.463 dBm | **−1.463 dB; does not close** |
| `(32,2,30,16)` | 2 | 15.363 dBm | **0.000 dB; closes at threshold** |
| `(32,16,16,2)` | 2 | 15.363 dBm | **0.000 dB; closes at threshold** |

The alternatives have no extra optical margin because the booster is sized
to the worst-path threshold. The original topology's required output exceeds
the 23 dBm rating. Its ASTRA packet run is therefore for network-graph
analysis only, not a feasible photonic design.

## Commands

From the ns-3 container at `/work/astra-sim`, run the combined workload suites:

```bash
bash examples/photonic-dragonfly/run_all_radix64_suites.sh
```

The runner executes the 8-rank smoke test, a two-rank fixed-path ns-3 timing
calibration, four documented analytical reference cases, and all six
full-size photonic/electrical cases. It then runs four additional 1,024-rank
`a=16` sensitivity cases varying packet link rate and transceiver energy per
bit. It writes comparison charts, calibration metrics, `graphs/report_metrics.csv`,
and the sensitivity CSV/heatmap. Check `graphs/all_radix64_run_status.txt`
before using outputs; the expanded run is longer than the earlier three-suite
batch.

To run only the optical-model radix sweep (not ASTRA):

```bash
python3 /work/optical-model/optical_dragonfly_sim.py \
  --gpus 1024 --memory 0 --sweep 16,32,64,128
```

To inspect an explicit topology:

```bash
python3 /work/optical-model/optical_dragonfly_sim.py \
  --gpus 1024 --memory 0 --radix 64 --single \
  --p 32 --a 16 --h 16 --json --no-csv
```

The simulation runs use the selected source assumptions explicitly in their
configuration generators; standalone CLI runs use the model's one-comb-per-
fiber defaults.
