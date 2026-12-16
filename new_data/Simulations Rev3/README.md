# Optical Dragonfly simulator

`optical_dragonfly_sim.py` estimates two things for an optical Dragonfly network that connects GPUs and memory elements through silicon photonic optical circuit switches (OCS):

1. **Overall bandwidth**: how much data each endpoint, the whole network, and the network's middle (bisection) can carry.
2. **End-to-end optical loss**: how much light is lost from the light source to the receiver photodiode on every path, whether enough light arrives for the link to work, and how strong the booster amplifier after the comb has to be.

It does not simulate traffic, congestion, timing or training performance. Those belong to ASTRA-sim in the project plan.

- **Switches:** **Benes** silicon photonic switches, with the loss values reported by Torrijos-Morán et al. (J. Lightwave Technol., 2026) [1]. Only the switch sizes that paper analyzed for Benes loss can be used: **16, 32, 64 and 128 ports**.
- **Light source:** a **C-band dual-ring Kerr comb** (Kim et al., Opt. Lett. 2019) [2] followed by an erbium **booster amplifier**.
- **Fiber:** Corning SMF-28 ULL [6], counted as a fixed worst-case loss per fiber stage.

---

## Quick start in VS Code

1. Put `optical_dragonfly_sim.py` (and this README) in a folder and open that folder in VS Code.
2. Make sure a Python interpreter is selected (bottom right of the window, or `Ctrl+Shift+P` → "Python: Select Interpreter").
3. Install numpy once, in the VS Code terminal:
   ```
   pip install numpy
   ```
   (or `pip install -r requirements.txt`)
4. Open `optical_dragonfly_sim.py`, edit the **USER SETTINGS** block at the top, and press the **Run Python File** button (▶ at the top right) or **F5**.

Results appear in the terminal. With `SAVE_CSV = True`, a CSV summary is also written to a `results` folder next to the script.

---

## Settings

All settings are at the top of the script.

| Setting | What it does | Default |
|---|---|---|
| `GPUS` | Number of GPUs | 1024 |
| `MEMORY` | Number of memory elements (0 for none) | 64 |
| `RADIX` | Switch size for a single run: 16, 32, 64 or 128 | 32 |
| `RUN_SWEEP` | `True` compares several switch sizes in one table; `False` gives one detailed report for `RADIX` | True |
| `SWEEP_RADICES` | Switch sizes to compare in a sweep | [16, 32, 64, 128] |
| `SHOW_DETAILS_IN_SWEEP` | Also print the detailed report for each switch size in a sweep | False |
| `LOSS_CASE` | `"worst"` uses the worst path through a switch (paper's Table II); `"median"` uses a typical path (read from the paper's Fig. 4(c)) | "worst" |
| `PLANES` | Fibers per GPU or memory element. The network is copied once per fiber, as in SiPAM | 16 |
| `MEMORY_PLACEMENT` | `"spread"` spreads memory across switches; `"grouped"` packs it onto the last switches | "spread" |
| `DESIGN_OBJECTIVE` | How the Dragonfly shape is chosen: `"loss"` (fewest switches crossed), `"bandwidth"` (most bisection) or `"balanced"` (classic Dragonfly proportions) | "loss" |
| `LINE_RATE_GBPS` | Data rate per wavelength | 32 |
| `FIBERS_PER_COMB` | Transmit fibers fed by one comb and its booster (adds splitting loss) | 8 |
| `USE_BOOSTER` | `True`: booster amplifier after the comb; `False`: comb lines go straight to the Tx chips | True |
| `BOOSTER_MAX_DBM` | Booster output rating, total power over all lines (assumption) | 23.0 |
| `FIBER_LOSS_PER_STAGE_DB` | Loss of one fiber run between two chips (worst case, assumption) | 0.05 |
| `SAVE_CSV` | Write a CSV summary to `./results/` | True |

---

## Reading the output

### Sweep table (`RUN_SWEEP = True`)

```
radix build          p,a,h,g  switches bisect Tb/s  ratio switches dB per  worst  booster  margin fibers  source
                                 total                     crossed switch     dB dBm need      dB  /comb  fJ/bit
   16   yes         5,8,4,28     3,584     1,880.1    38%        4   3.45   27.3     31.3    -8.3      1    3137
   32   yes         8,16,8,9     2,304     2,949.1    59%        4   4.00   29.5     33.5   -10.5      0    5070
   64   yes       14,28,14,3     1,344     3,612.7    72%        4   4.50   31.5     35.5   -12.5      0    7914
  128   yes      109,1,18,10       160       460.8     9%        2   5.00   23.4     27.4    -4.4      2    1401
```
(1,024 GPUs + 64 memory, worst-case switch loss, loss-first design, 8 fibers per comb, 23 dBm booster rating.)

| Column | Meaning |
|---|---|
| `build` | Whether this switch size can build a Dragonfly for the requested endpoints |
| `p,a,h,g` | Dragonfly shape: endpoints per switch, switches per group, global links per switch, number of groups |
| `switches total` | Switches in all planes together |
| `bisect Tb/s`, `ratio` | Bandwidth across the middle of the network, and as a fraction of full bisection (every endpoint on one half sending to the other half at full rate) |
| `switches crossed` | Most switches any path passes through |
| `dB per switch` | Loss of one pass through a switch, from the paper |
| `worst dB` | Total loss of the worst path, booster output to photodiode |
| `booster dBm need` | Total booster output (all lines) that closes the worst path when it feeds `FIBERS_PER_COMB` fibers |
| `margin dB` | Launch power minus worst-path loss minus receiver sensitivity, with the booster limited to its rating. **Negative means the link does not close** |
| `fibers /comb` | Most transmit fibers one comb + booster (at its rating) can feed and still close the worst path |
| `source fJ/bit` | Comb + booster electrical power per fiber divided by the fiber bandwidth, with the booster sized for the worst path |

### Detailed report (`RUN_SWEEP = False`)

Gives the design, bandwidth, the full loss budget, the booster output needed, the source power, and a breakdown by pair type (GPU–GPU, GPU–memory, memory–memory): how many pairs cross 1, 2, 3 or 4 switches, the minimum, mean and maximum loss, and what share of pairs close.

---

## How the model works

### 1. Choosing the Dragonfly shape

A Dragonfly [3] splits switches into **groups**. Inside a group every switch connects to every other (local links); groups are joined by **global links**. Each switch of radix R uses its ports for:

- `p` endpoints (GPUs or memory),
- `a − 1` local links to the other switches in its group,
- `h` global links to other groups,

with `p + (a − 1) + h ≤ R`. The number of groups is `g = ceil(N / (p·a))` for N endpoints, and every pair of groups must be joined by at least one global link (`a·h ≥ g − 1`).

The script tries every valid `(p, a, h)` and keeps the best one for `DESIGN_OBJECTIVE`:

- `"loss"`: fewest switches on the worst path, then closest to classic proportions (a = 2p = 2h), then fewest switches.
- `"bandwidth"`: highest bisection ratio (capped at 100%), then fewest switches crossed.
- `"balanced"`: closest to a = 2p = 2h.

If no shape fits, the switch size is reported as not buildable, with the largest network that size can build. You can also fix `p`, `a`, `h` yourself from the command line.

### 2. Building the network and finding paths

The script builds every switch and link. Global links are spread over each group's switches and assigned to group pairs in turn. It then finds the **shortest path** (fewest switch-to-switch hops) between every pair of switches. A path with `k` hops passes through `k + 1` switches and `k + 2` fiber stages. On a Dragonfly this is at most 4 switches (local, global, local).

Each fiber gets its own copy of this network (`PLANES` copies), so every endpoint uses one switch port per plane.

### 3. Bandwidth

- **Per fiber** = wavelengths × rate per wavelength = 18 × 32 Gb/s = 576 Gb/s.
- **Per endpoint** = per fiber × `PLANES`.
- **Total injection** = per endpoint × number of endpoints, split into GPU and memory shares.
- **Bisection**: the network is cut into two halves of the groups (or of the switches, for a single group), and the links crossing the cut are counted across all planes. This is the usual Dragonfly bisection measure, not a search for the true minimum cut. If it exceeds what the endpoints can send, the "usable" bisection is capped.

All figures are one direction.

### 4. Light source: Kerr comb and booster amplifier

The comb is the dual-ring silicon nitride Kerr comb of Kim et al. [2]: 18 lines above 1 mW (Fig. 4), 201.6 GHz apart, in the C-band. The model designs to the **weakest** of those 18 lines, 1 mW on chip.

```
booster input per line  = 0 dBm (1 mW) − 2.2 dB comb coupling = −2.2 dBm
launch per line, per fiber = booster output per line − 10·log10(fibers per comb) − 1.8 dB margin
booster total output    = booster output per line + 10·log10(18 lines)
```

- **Comb coupling (2.2 dB):** Wang et al.'s measured Kerr-comb-to-fiber loss [4]. The fiber between the comb and the Tx chips is neglected, but this coupling loss is kept.
- **Booster sizing:** the booster output is set to exactly close the worst path, including the 1.8 dB splitting margin. If that is above `BOOSTER_MAX_DBM`, the booster is limited to its rating and the margin goes negative.
- **Without a booster** (`USE_BOOSTER = False`), the launch is −2.2 dBm minus the splitting loss. That is too little even for one fiber through one switch, so all margins go negative.

**Source power (for the `source fJ/bit` column):**
- **Comb:** 180 mW pump in the bus waveguide [2] × 2.2 dB coupling ÷ 35% pump-laser efficiency [4], plus 102 mW of ring heaters [2], gives **0.96 W**.
- **Booster:** total optical output ÷ 10% wall-plug efficiency (assumption).
- **Per fiber:** both are shared across `FIBERS_PER_COMB` fibers, then divided by the fiber rate to give energy per bit.

### 5. Optical loss, booster output to photodiode

```
path loss = fixed link loss + (switches crossed × loss per switch) + (fiber stages × 0.05 dB)
margin    = launch power per line − path loss − receiver sensitivity
```

**Fixed link loss (13.23 dB)** covers the Tx and Rx chips, following the link budget of Wang et al. [4]. The comb's 201.6 GHz lines need one interleaver stage to reach ~400 GHz per waveguide, the same spacing as Wang's design (2 waveguides, 9 channels each):

| Part | dB |
|---|---|
| Transmitter edge coupler in, out; receiver edge coupler in | 3 × 0.92 |
| De-interleaver, interleaver (Tx), de-interleaver (Rx), 1 stage each | 3 × 0.35 |
| Off-resonance rings passed (8 per waveguide, Tx and Rx) | 2 × 0.80 |
| Modulator penalties (insertion, extinction, on-off keying) | 7.29 |
| Transmitter propagation | 0.33 |
| Receiver filter drop | 0.20 |

**Loss per switch** comes from the OCS paper (next section).

**Fiber loss:** each fiber run between two chips (Tx → switch, switch → switch, switch → Rx) is one **fiber stage** at **0.05 dB**, a worst-case team assumption. A path through `k` switches has `k + 1` fiber stages: Tx → OCS → Rx is 2 stages (0.10 dB). SMF-28 ULL attenuation is at most 0.17 dB/km at 1550 nm [6], so 0.05 dB covers about 200 m of fiber.

**Receiver sensitivity** is −19.36 dBm at 32 Gb/s [4].

**Check against the spreadsheets:** a single switch (for example `--gpus 16 --memory 0 --single --radix 32`) gives 17.33 dB, a 21.4 dBm booster for 8 fibers, 11 fibers per comb at the 23 dBm rating, and 504 fJ/bit. These match `device_summary.xlsx` and `transceiver_parameters.xlsx`.

---

## Switch loss data (Benes, from the OCS paper)

| Radix | Worst-case loss (dB) | Median loss (dB) | MZI cells | Die (mm²) | Source |
|---|---|---|---|---|---|
| 16 | 3.45 | 3.40 | 56 | not given | Fig. 4(c), read from the plot |
| 32 | 4.0 | 3.85 | 144 | 5 | Table II (worst), Fig. 4(c) (median) |
| 64 | 4.5 | 4.30 | 352 | 10 | Table II (worst), Fig. 4(c) (median) |
| 128 | 5.0 | 4.85 | 832 | 25 | Table II (worst), Fig. 4(c) (median) |

Notes:
- **Worst-case values:** Table II gives them as upper bounds ("< 4 dB", "< 4.5 dB", "< 5 dB"). The 16-port switch is not in Table II, so its value is read from the box plot in Fig. 4(c), as are all median values (about ±0.05 dB).
- **What the loss covers:** the whole switch chip, including edge couplers, polarization parts and waveguides.
- **Band:** the paper works in the **O-band**. The link now runs in the C-band, and the same switch loss is **assumed** there.
- **Cells and die area:** MZI cells follow (N/2)(2·log₂N − 1). Die areas come from Table II.

### What a Benes switch implies that the script does not model

- **Blocking.** A Benes switch is rearrangeably non-blocking: any set of connections can be made if they are all set up together, but adding connections one at a time can fail [1].
- **Crosstalk.** Table II gives a worst-case signal-to-noise ratio above 20 dB. Crosstalk is not in the loss budget here.

---

## Assumptions and limits

- **Copying the network per fiber (planes)** follows SiPAM's approach. It is a modeling choice, not a checked design.
- **Shortest paths.** Loss uses the shortest path. Real routing may take longer paths, which would add switches and loss.
- **Worst switch loss everywhere.** With `LOSS_CASE = "worst"`, every switch on a path uses its worst-case loss, which is pessimistic. `"median"` is the typical case.
- **Comb line power** is designed to the weakest of Kim's 18 strongest lines (1 mW); stronger lines are assumed flattened to that level.
- **Booster rating (23 dBm), efficiency (10%)** and the **1.8 dB splitting margin** are team assumptions.
- **Fiber stage loss (0.05 dB)** is a worst-case team assumption; connectors and patch panels are not counted. Fiber from the comb to the Tx chips is neglected.
- **The fixed link budget** uses Wang et al.'s C-band Tx/Rx values [4]; the Benes switch loss is from an O-band analysis [1] and is assumed to hold in the C-band.
- **Circuits only.** Each optical circuit switch only connects ports; it does not forward packets.
- **Not modeled:** traffic, congestion, contention for switch ports, timing, switch tuning power, Tx/Rx chip power and reconfiguration time.

---

## Command line (optional)

The same script also runs from a terminal. Options override the settings block.

```
python optical_dragonfly_sim.py                                   # use the settings block
python optical_dragonfly_sim.py --gpus 1024 --memory 64 --single --radix 32
python optical_dragonfly_sim.py --gpus 1024 --memory 64 --sweep 16,32,64,128
python optical_dragonfly_sim.py --sweep 16,32,64,128 --loss-case median
python optical_dragonfly_sim.py --sweep 32,128 --fibers-per-comb 2 --booster-max 27
python optical_dragonfly_sim.py --sweep 32,128 --no-booster
python optical_dragonfly_sim.py --single --radix 32 --p 8 --a 16 --h 8
python optical_dragonfly_sim.py --single --radix 32 --json
python optical_dragonfly_sim.py --help
```

| Option | Meaning |
|---|---|
| `--gpus`, `--memory` | Endpoint counts |
| `--radix` | Switch size for a single run |
| `--sweep 16,32,64,128` | Compare these switch sizes |
| `--single` | Force a single run even if `RUN_SWEEP` is True |
| `--loss-case worst/median` | Switch loss case |
| `--planes` | Fibers per endpoint |
| `--p`, `--a`, `--h` | Fix the Dragonfly shape yourself |
| `--memory-placement spread/grouped` | Where memory attaches |
| `--objective loss/bandwidth/balanced` | How the shape is chosen |
| `--line-rate` | Gb/s per wavelength |
| `--fibers-per-comb` | Transmit fibers fed by one comb + booster |
| `--no-booster` | No amplifier after the comb |
| `--booster-max` | Booster rating, total dBm |
| `--fiber-stage-db` | Loss per fiber stage, dB |
| `--details` | Detailed report for every size in a sweep |
| `--json` | Print all results as JSON |
| `--no-csv` | Skip the CSV file |

## Using it from your own Python code

```python
from optical_dragonfly_sim import NetworkConfig, CombSource, simulate

r = simulate(NetworkConfig(gpus=1024, memory=64, radix=32, loss_case="worst",
                           source=CombSource(fibers_per_comb=4)))
print(r["optical"]["worst_case_loss_db"], r["optical"]["booster_total_needed_dbm"],
      r["bandwidth"]["bisection_tbps"])
```

`simulate` returns a dictionary with `inputs`, `design`, `bandwidth` and `optical` sections; `--json` prints the same structure.

---

## References

[1] L. Torrijos-Morán, Z. Xie, C. Bixquert-Marrades, I. Belio-Apaolaza, D. Pérez-López, "Scalability Analysis of Silicon Photonics Optical Circuit Switch Architectures," J. Lightwave Technol., vol. 44, no. 16, pp. 7228–7238, 2026.
[2] B. Y. Kim, Y. Okawachi, J. K. Jang, M. Yu, X. Ji, Y. Zhao, C. Joshi, M. Lipson, A. L. Gaeta, "Turn-key, high-efficiency Kerr comb source," Opt. Lett., vol. 44, no. 18, pp. 4475–4478, 2019.
[3] J. Kim, W. J. Dally, S. Scott, D. Abts, "Technology-Driven, Highly-Scalable Dragonfly Topology," ISCA 2008.
[4] Y. Wang et al., "Co-designed silicon photonics chip I/O for energy-efficient petascale connectivity," IEEE TCPMT, 2025.
[5] Z. Wu, Y. Wang, K. Bergman, "SiPAM: Silicon Photonic Accelerated Memory Pooling Architecture," IEEE Micro, 2026.
[6] Corning, "SMF-28 ULL Optical Fiber Portfolio," product information PI1470, Feb. 2025.
