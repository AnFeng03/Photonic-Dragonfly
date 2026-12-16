#!/usr/bin/env python3
"""
optical_dragonfly_sim.py
========================

Bandwidth and end-to-end optical loss of an optical Dragonfly network that
connects GPUs and memory elements through silicon photonic optical circuit
switches (OCS) with a Benes architecture. The light source is a C-band
dual-ring Kerr comb (Kim et al. 2019) with a booster amplifier; each fiber
run between two chips adds a fixed worst-case fiber loss.

HOW TO RUN IN VS CODE
---------------------
1. Edit the USER SETTINGS block just below.
2. Press the "Run Python File" button (the triangle at the top right),
   or press F5.
Results are printed in the terminal. If SAVE_CSV is True, a CSV file is
also written to a "results" folder next to this script.

You can also run it from a terminal with command-line options, which
override the settings below, for example:
    python optical_dragonfly_sim.py --gpus 1024 --memory 64 --radix 32
    python optical_dragonfly_sim.py --gpus 1024 --memory 64 --sweep 16,32,64,128
Run  python optical_dragonfly_sim.py --help  for the full list.

See README.md for what the model does and where every number comes from.
"""

# =============================================================================
# USER SETTINGS  -  edit these, then press Run
# =============================================================================

GPUS = 1024                 # number of GPUs
MEMORY = 64                 # number of memory elements (0 for none)

RADIX = 32                  # switch radix for a single run: 16, 32, 64 or 128
RUN_SWEEP = True            # True: compare several radices; False: one detailed report
SWEEP_RADICES = [16, 32, 64, 128]   # radices to compare when RUN_SWEEP is True
SHOW_DETAILS_IN_SWEEP = False       # also print the detailed report for every radix

LOSS_CASE = "worst"         # "worst": worst path through a switch (Table II)
                            # "median": typical path (read from Fig. 4(c))

PLANES = 16                 # fibers per GPU or memory element (one network copy per fiber)
MEMORY_PLACEMENT = "spread" # "spread": memory spread across switches
                            # "grouped": memory packed onto the last switches
DESIGN_OBJECTIVE = "loss"   # how the Dragonfly shape is chosen:
                            # "loss" (fewest switch crossings), "bandwidth", "balanced"

LINE_RATE_GBPS = 32.0       # data rate per wavelength (16 to 32)

FIBERS_PER_COMB = 1         # each network fiber has its own comb source
USE_BOOSTER = True          # True: C-band booster amplifier after the comb
                            # False: comb lines go straight to the Tx chips
BOOSTER_MAX_DBM = 23.0      # ASSUMPTION: booster rating, total output power
FIBER_LOSS_PER_STAGE_DB = 0.05   # ASSUMPTION (worst case): loss of one fiber run
                                 # between two chips (Tx->switch, switch->switch, switch->Rx)

SAVE_CSV = True             # write a summary CSV to ./results/

# =============================================================================
# End of user settings. Nothing below needs to change for normal use.
# =============================================================================

import argparse
import csv
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import numpy as np
except ImportError:
    sys.exit("This script needs numpy. Install it with:  pip install numpy")


# -----------------------------------------------------------------------------
# Switch data: Benes silicon photonic OCS
# Source: L. Torrijos-Moran et al., "Scalability Analysis of Silicon Photonics
# Optical Circuit Switch Architectures," J. Lightwave Technol. 44(16), 7228,
# 2026 (the "OCS paper").
#   * "worst":  Table II, worst-case path and wavelength (upper bounds
#               "< 4 dB", "< 4.5 dB", "< 5 dB"). N = 16 is not in Table II, so
#               its value is read from the top whisker of Fig. 4(c).
#   * "median": read from the box plots in Fig. 4(c), about +/- 0.05 dB.
# Loss is the whole switch chip (PIC loss): MZI cells, crossings, edge
# couplers, polarization parts and waveguides, per the paper's Table I.
# Only radices whose Benes loss the paper reports are allowed.
# -----------------------------------------------------------------------------
BENES_SWITCHES: Dict[int, dict] = {
    16:  {"worst_db": 3.45, "median_db": 3.40, "cells": 56,  "crossings": None, "die_mm2": None,
          "source": "Fig. 4(c), read from plot"},
    32:  {"worst_db": 4.00, "median_db": 3.85, "cells": 144, "crossings": 416,  "die_mm2": 5,
          "source": "Table II (worst), Fig. 4(c) (median)"},
    64:  {"worst_db": 4.50, "median_db": 4.30, "cells": 352, "crossings": 1824, "die_mm2": 10,
          "source": "Table II (worst), Fig. 4(c) (median)"},
    128: {"worst_db": 5.00, "median_db": 4.85, "cells": 832, "crossings": 7680, "die_mm2": 25,
          "source": "Table II (worst), Fig. 4(c) (median)"},
}
ALLOWED_RADICES = sorted(BENES_SWITCHES)


def switch_loss_db(radix: int, case: str = "worst") -> float:
    if radix not in BENES_SWITCHES:
        raise ValueError(f"Radix {radix} is not available. The OCS paper reports Benes loss "
                         f"only for radix {ALLOWED_RADICES}.")
    if case not in ("worst", "median"):
        raise ValueError('LOSS_CASE must be "worst" or "median".')
    return BENES_SWITCHES[radix][f"{case}_db"]


# -----------------------------------------------------------------------------
# Light source and link budget
# -----------------------------------------------------------------------------
@dataclass
class CombSource:
    """C-band Kerr comb and booster amplifier.

    Comb: dual-ring Si3N4 normal-dispersion Kerr comb, B. Y. Kim et al.,
    "Turn-key, high-efficiency Kerr comb source," Opt. Lett. 44, 4475 (2019):
    18 lines above 1 mW (Fig. 4), 201.6 GHz spacing, 180 mW pump in the bus
    waveguide, 40.6% conversion, ring heaters 20 + 82 mW (Fig. 2).
    Pump laser efficiency (35%) is from Wang et al., IEEE TCPMT 2025
    (Sec. VI). The 0.85 dB comb coupling is from Liang et al. (2022).
    Booster: C-band erbium amplifier. Its rating and efficiency are ASSUMPTIONS.
    """
    lines: int = 18                     # wavelengths per fiber (lines above 1 mW)
    spacing_ghz: float = 201.6
    power_per_line_mw: float = 1.0      # weakest of the 18 lines, on chip (design floor)
    comb_to_fiber_db: float = 0.85      # Liang et al.; comb-to-Tx fiber is neglected
    pump_mw: float = 180.0              # pump power in the bus waveguide (Kim)
    pump_wpe: float = 0.35              # pump laser wall-plug efficiency (Wang Sec. VI)
    heater_mw: float = 102.0            # main 20 mW + auxiliary 82 mW (Kim Fig. 2)
    line_rate_gbps: float = 32.0        # data rate per wavelength
    fibers_per_comb: int = 1            # one comb source per network fiber
    split_margin_db: float = 0.0        # no splitting loss when each fiber has its own comb
    use_booster: bool = True
    booster_max_dbm: float = 23.0       # ASSUMPTION: total output rating
    booster_wpe: float = 0.10           # ASSUMPTION: optical out / electrical in
    rx_sensitivity_dbm: float = -19.36  # 32 Gb/s, BER 1e-12 (Wang et al. 2025, Table I)

    def comb_out_dbm_per_line(self) -> float:
        """Weakest line after the comb chip's coupling loss (booster input)."""
        return 10 * math.log10(self.power_per_line_mw) - self.comb_to_fiber_db

    def share_db(self) -> float:
        """Loss of sharing one source across the fibers it feeds."""
        return 10 * math.log10(self.fibers_per_comb) + self.split_margin_db

    def comb_electrical_w(self) -> float:
        pump_out_mw = self.pump_mw * 10 ** (self.comb_to_fiber_db / 10)
        return pump_out_mw / self.pump_wpe / 1000 + self.heater_mw / 1000

    def booster_total_dbm(self, per_line_dbm: float) -> float:
        return per_line_dbm + 10 * math.log10(self.lines)

    def booster_electrical_w(self, total_dbm: float) -> float:
        return 10 ** (total_dbm / 10) / 1000 / self.booster_wpe

    def fiber_bandwidth_gbps(self) -> float:
        return self.lines * self.line_rate_gbps


@dataclass
class LinkBudget:
    """Fixed loss from the booster output (or comb output, without a booster) to
    the receiver photodiode, excluding the switches and fiber. Values follow
    Wang et al., IEEE TCPMT 2025, Table I, with one interleaver stage: the
    201.6 GHz comb on 2 waveguides at ~400 GHz, as in Wang's design."""
    edge_coupler_db: float = 0.85        # per Tx/Rx PIC edge coupler (Liang et al.)
    interleaver_stage_db: float = 0.35
    interleaver_stages: int = 1
    off_resonance_db: float = 0.10       # per resonator passed on a waveguide
    modulator_penalty_db: float = 7.29   # modulator IL + extinction + OOK penalties
    tx_propagation_db: float = 0.33
    filter_drop_db: float = 0.20

    def fixed_db(self, lines: int) -> Tuple[float, Dict[str, float]]:
        per_wg = math.ceil(lines / 2 ** self.interleaver_stages)
        off_res = max(per_wg - 1, 0) * self.off_resonance_db
        il = self.interleaver_stages * self.interleaver_stage_db
        parts = {
            "Tx edge coupler in": self.edge_coupler_db,
            "Tx de-interleaver": il,
            "Tx modulators off-resonance": off_res,
            "Tx modulator penalties": self.modulator_penalty_db,
            "Tx interleaver": il,
            "Tx propagation": self.tx_propagation_db,
            "Tx edge coupler out": self.edge_coupler_db,
            "Rx edge coupler in": self.edge_coupler_db,
            "Rx de-interleaver": il,
            "Rx filters off-resonance": off_res,
            "Rx filter drop": self.filter_drop_db,
        }
        return sum(parts.values()), parts


# -----------------------------------------------------------------------------
# Network configuration
# -----------------------------------------------------------------------------
@dataclass
class NetworkConfig:
    gpus: int = 1024
    memory: int = 0
    radix: int = 32
    planes: int = 16
    loss_case: str = "worst"
    p: Optional[int] = None              # endpoints per switch (chosen automatically if None)
    a: Optional[int] = None              # switches per group
    h: Optional[int] = None              # global links per switch
    memory_placement: str = "spread"
    objective: str = "loss"
    fiber_stage_db: float = 0.05         # ASSUMPTION (worst case): one fiber run between two chips
    source: CombSource = field(default_factory=CombSource)
    link: LinkBudget = field(default_factory=LinkBudget)


@dataclass
class DragonflyDesign:
    p: int
    a: int
    h: int
    g: int

    @property
    def switches(self) -> int:
        return self.a * self.g

    @property
    def ports_used(self) -> int:
        return self.p + (self.a - 1) + self.h


# -----------------------------------------------------------------------------
# Dragonfly design and topology
# -----------------------------------------------------------------------------
def max_endpoints(radix: int) -> Tuple[int, Optional[Tuple[int, int, int]]]:
    """Largest Dragonfly that radix-R switches can build (one plane)."""
    best, arg = 0, None
    for p in range(1, radix + 1):
        for a in range(1, radix - p + 2):
            h = radix - p - (a - 1)
            if h >= 0 and p * a * (a * h + 1) > best:
                best, arg = p * a * (a * h + 1), (p, a, h)
    return best, arg


def design_dragonfly(n: int, radix: int, p=None, a=None, h=None,
                     objective: str = "loss") -> Optional[DragonflyDesign]:
    """Choose p (endpoints per switch), a (switches per group), h (global links
    per switch) and g (groups) so that n endpoints fit and every pair of groups
    is joined, subject to p + (a - 1) + h <= radix (Kim et al., ISCA 2008)."""
    best, best_key = None, None
    for pp in ([p] if p else range(1, radix + 1)):
        for aa in ([a] if a else range(1, radix - pp + 2)):
            hmax = radix - pp - (aa - 1)
            if hmax < 0:
                continue
            for hh in ([h] if h is not None else range(0, hmax + 1)):
                if hh > hmax:
                    continue
                g = math.ceil(n / (pp * aa))
                if g == 1 and hh > 0 and h is None:
                    continue                        # global ports would be unused
                if g > 1 and aa * hh < g - 1:
                    continue                        # some group pair has no link
                worst = (1 if aa == 1 else 2) if g == 1 else (2 if aa == 1 else 4)
                imbalance = 0 if (g == 1 or aa == 1) else abs(aa - 2 * pp) + abs(aa - 2 * hh)
                if g > 1:
                    cut = (aa * hh) // (g - 1) * (g // 2) * (g - g // 2)
                elif aa > 1:
                    cut = (aa // 2) * (aa - aa // 2)
                else:
                    cut = n // 2
                ratio = min(cut / max(n / 2, 1), 1.0)
                if objective == "bandwidth":
                    key = (-round(ratio, 6), worst, aa * g)
                elif objective == "balanced":
                    key = (imbalance, worst, aa * g, -ratio)
                else:
                    key = (worst, imbalance, aa * g, -ratio)
                if best_key is None or key < best_key:
                    best_key, best = key, DragonflyDesign(pp, aa, hh, g)
    return best


def build_topology(d: DragonflyDesign) -> Tuple[List[Tuple[int, int]], List[Tuple[int, int]]]:
    """Switch-to-switch links. Switch s is in group s // a. Each group is a full
    mesh (local links). Global ports are spread over group pairs without
    creating parallel switch-pair links."""
    a, g, h = d.a, d.g, d.h
    local = [(grp * a + i, grp * a + j)
             for grp in range(g) for i in range(a) for j in range(i + 1, a)]
    glob: List[Tuple[int, int]] = []
    if g > 1 and h > 0:
        if h == a * (g - 1):
            glob = [
                (i * a + si, j * a + sj)
                for i in range(g)
                for j in range(i + 1, g)
                for si in range(a)
                for sj in range(a)
            ]
        else:
            free = {
                grp: [grp * a + s for _ in range(h) for s in range(a)]
                for grp in range(g)
            }
            pairs = [(i, j) for i in range(g) for j in range(i + 1, g)]
            progress = True
            while progress:
                progress = False
                for i, j in pairs:
                    if free[i] and free[j]:
                        glob.append((free[i].pop(0), free[j].pop(0)))
                        progress = True
    return local, glob


def hop_distances(n_switches: int, edges: List[Tuple[int, int]]) -> np.ndarray:
    """Shortest switch-to-switch hop counts (breadth-first search done with
    matrix products). Returns -1 for unreachable pairs."""
    if n_switches > 8000:
        raise ValueError(f"{n_switches} switches is too many for this simple model; "
                         "use a larger radix or fewer endpoints.")
    adj = np.zeros((n_switches, n_switches), dtype=np.int32)
    for u, v in edges:
        adj[u, v] = adj[v, u] = 1.0
    dist = np.full((n_switches, n_switches), -1, dtype=np.int32)
    np.fill_diagonal(dist, 0)
    reached = np.eye(n_switches, dtype=bool)
    frontier = np.eye(n_switches, dtype=np.int32)
    k = 0
    while True:
        k += 1
        new = ((frontier @ adj) > 0) & ~reached
        if not new.any():
            break
        dist[new] = k
        reached |= new
        frontier = new.astype(np.int32)
    return dist


# -----------------------------------------------------------------------------
# Simulation
# -----------------------------------------------------------------------------
def simulate(cfg: NetworkConfig) -> dict:
    """Build the network and return its bandwidth and optical loss."""
    n = cfg.gpus + cfg.memory
    sw = BENES_SWITCHES.get(cfg.radix)
    res: dict = {"inputs": {
        "gpus": cfg.gpus, "memory": cfg.memory, "radix": cfg.radix, "planes": cfg.planes,
        "loss_case": cfg.loss_case, "memory_placement": cfg.memory_placement,
        "objective": cfg.objective, "lines": cfg.source.lines,
        "line_rate_gbps": cfg.source.line_rate_gbps,
        "fibers_per_comb": cfg.source.fibers_per_comb,
        "use_booster": cfg.source.use_booster}}
    if sw is None:
        res["feasible_topology"] = False
        res["reason"] = (f"Radix {cfg.radix} is not in the OCS paper; choose one of {ALLOWED_RADICES}.")
        return res
    if n < 2:
        res["feasible_topology"] = False
        res["reason"] = "Need at least two endpoints."
        return res

    d = design_dragonfly(n, cfg.radix, cfg.p, cfg.a, cfg.h, cfg.objective)
    if d is None:
        cap, arg = max_endpoints(cfg.radix)
        res["feasible_topology"] = False
        res["reason"] = (f"Radix-{cfg.radix} switches cannot build a Dragonfly for {n} endpoints "
                         f"with these settings (largest possible is about {cap:,}).")
        return res

    local, glob = build_topology(d)
    S = d.switches
    hops = hop_distances(S, local + glob)
    if (hops < 0).any():
        res["feasible_topology"] = False
        res["reason"] = "The built topology is disconnected (check the p, a, h overrides)."
        return res
    res["feasible_topology"] = True
    res["design"] = {
        "p": d.p, "a": d.a, "h": d.h, "g": d.g,
        "ports_used_per_switch": d.ports_used,
        "switches_per_plane": S,
        "switches_total": S * cfg.planes,
        "endpoint_slots": d.p * S,
        "benes_cells_per_switch": sw["cells"],
        "benes_cells_total": sw["cells"] * S * cfg.planes,
        "benes_stages_per_switch": 2 * int(math.log2(cfg.radix)) - 1,
        "die_mm2_per_switch": sw["die_mm2"],
    }

    # endpoints -> switches
    group = np.arange(S) // d.a
    same_group = group[:, None] == group[None, :]
    slot = np.repeat(np.arange(S), d.p)[:n]
    is_mem = np.zeros(n, dtype=bool)
    if cfg.memory > 0:
        if cfg.memory_placement == "grouped":
            is_mem[n - cfg.memory:] = True
        else:
            is_mem[np.unique(np.round(np.linspace(0, n - 1, cfg.memory)).astype(int))] = True
    n_gpu = np.bincount(slot[~is_mem], minlength=S).astype(float)
    n_mem = np.bincount(slot[is_mem], minlength=S).astype(float)

    # loss for every switch pair (from the booster output, or comb output without one)
    src = cfg.source
    fixed_db, fixed_parts = cfg.link.fixed_db(src.lines)
    per_switch_db = switch_loss_db(cfg.radix, cfg.loss_case)
    crossings = hops + 1                                   # switches passed through
    fiber_stages = crossings + 1                           # Tx->sw, sw->sw ..., sw->Rx
    loss = fixed_db + crossings * per_switch_db + fiber_stages * cfg.fiber_stage_db
    sens = src.rx_sensitivity_dbm
    worst_path_loss = float(loss.max())                    # refined per pair class below

    # launch power per line, per fiber
    if src.use_booster:
        lines_db = 10 * math.log10(src.lines)
        comb_total_dbm = src.comb_out_dbm_per_line() + lines_db

        def launch_for(worst: float) -> Tuple[float, float, float]:
            need_total = sens + worst + src.share_db() + lines_db     # booster total output needed
            if need_total <= comb_total_dbm:
                return (
                    src.comb_out_dbm_per_line() - src.share_db(),
                    float("nan"),
                    float("nan"),
                )
            used_total = min(need_total, src.booster_max_dbm)
            return used_total - lines_db - src.share_db(), need_total, used_total
    else:
        def launch_for(worst: float) -> Tuple[float, float, float]:
            return src.comb_out_dbm_per_line() - src.share_db(), float("nan"), float("nan")
    launch, _, _ = launch_for(worst_path_loss)

    def pair_stats(nx, ny, same_class):
        w = np.outer(nx, ny)
        if same_class:
            w = w - np.diag(nx)                            # an endpoint does not talk to itself
        total = w.sum()
        if total <= 0:
            return None
        m = w > 0
        return {
            "pairs": int(round(total)),
            "crossings_histogram": {int(c): int(round(w[crossings == c].sum()))
                                    for c in np.unique(crossings[m])},
            "worst_crossings": int(crossings[m].max()),
            "mean_crossings": float((w * crossings).sum() / total),
            "loss_db_min": float(loss[m].min()),
            "loss_db_mean": float((w * loss).sum() / total),
            "loss_db_max": float(loss[m].max()),
            "margin_db_worst": float(launch - loss[m].max() - sens),
            "fraction_pairs_closing": float(w[(launch - loss - sens >= 0) & m].sum() / total),
        }

    classes = {"GPU-GPU": pair_stats(n_gpu, n_gpu, True)}
    if cfg.memory > 0:
        classes["GPU-memory"] = pair_stats(n_gpu, n_mem, False)
        classes["memory-memory"] = pair_stats(n_mem, n_mem, True)
    classes = {k: v for k, v in classes.items() if v}
    worst_loss = max(v["loss_db_max"] for v in classes.values())
    worst_cross = max(v["worst_crossings"] for v in classes.values())

    # size the booster for the worst path that endpoints actually use
    launch, need_total, used_total = launch_for(worst_loss)
    if launch != launch_for(worst_path_loss)[0]:
        # pair statistics were computed with the provisional launch; redo them
        classes = {"GPU-GPU": pair_stats(n_gpu, n_gpu, True)}
        if cfg.memory > 0:
            classes["GPU-memory"] = pair_stats(n_gpu, n_mem, False)
            classes["memory-memory"] = pair_stats(n_mem, n_mem, True)
        classes = {k: v for k, v in classes.items() if v}

    # most fibers one comb (+ booster at its rating) can feed on the worst path
    if src.use_booster:
        per_line_avail = src.booster_max_dbm - 10 * math.log10(src.lines)
    else:
        per_line_avail = src.comb_out_dbm_per_line()
    max_fibers = 0
    while per_line_avail - 10 * math.log10(max_fibers + 1) - src.split_margin_db - worst_loss - sens >= 0:
        max_fibers += 1
        if max_fibers > 4096:
            break
    launch_at_rating = per_line_avail - src.share_db()
    worst_fiber_db = (worst_cross + 1) * cfg.fiber_stage_db
    budget_for_switches = launch_at_rating - sens - fixed_db - worst_fiber_db

    comb_w = src.comb_electrical_w()
    # cost the booster at the output the worst path needs (a larger booster if above the rating)
    booster_w = (
        src.booster_electrical_w(need_total)
        if src.use_booster and math.isfinite(need_total)
        else 0.0
    )
    per_fiber_mw = (comb_w + booster_w) * 1000 / src.fibers_per_comb
    res["optical"] = {
        "fixed_link_loss_db": fixed_db,
        "fixed_link_loss_parts_db": fixed_parts,
        "comb_coupling_db": src.comb_to_fiber_db,
        "comb_out_dbm_per_line": src.comb_out_dbm_per_line(),
        "switch_loss_db": per_switch_db,
        "switch_loss_source": sw["source"],
        "fiber_loss_per_stage_db": cfg.fiber_stage_db,
        "worst_case_fiber_stages": worst_cross + 1,
        "launch_dbm_per_line": launch,
        "rx_sensitivity_dbm": sens,
        "worst_case_crossings": worst_cross,
        "worst_case_loss_db": worst_loss,
        "worst_case_margin_db": launch - worst_loss - sens,
        "link_closes_for_all_pairs": bool(launch - worst_loss - sens >= -1e-9),
        "booster_total_needed_dbm": need_total,
        "booster_total_used_dbm": used_total,
        "booster_max_dbm": src.booster_max_dbm if src.use_booster else float("nan"),
        "booster_within_rating": bool(
            src.use_booster
            and (
                not math.isfinite(need_total)
                or need_total <= src.booster_max_dbm
            )
        ),
        "max_fibers_per_comb_on_worst_path": max_fibers,
        "loss_budget_for_switches_db": budget_for_switches,
        "max_loss_per_switch_db": budget_for_switches / worst_cross,
        "comb_electrical_w": comb_w,
        "booster_electrical_w": booster_w,
        "source_power_per_fiber_mw": per_fiber_mw,
        "source_energy_fj_per_bit": per_fiber_mw / src.fiber_bandwidth_gbps() * 1000,
        "by_pair_class": classes,
    }

    # bandwidth
    bw_fiber = cfg.source.fiber_bandwidth_gbps()
    per_endpoint = bw_fiber * cfg.planes
    if d.g > 1:
        half = d.g // 2
        cut = sum(1 for u, v in glob if (group[u] < half) != (group[v] < half))
        cut_kind = "global links between the two halves of the groups"
    elif d.a > 1:
        cut = (d.a // 2) * (d.a - d.a // 2)
        cut_kind = "local links between the two halves of the group"
    else:
        cut = n // 2
        cut_kind = "single non-blocking switch"
    bis = cut * bw_fiber * cfg.planes
    full = (n / 2) * per_endpoint
    res["bandwidth"] = {
        "fiber_bandwidth_gbps": bw_fiber,
        "per_endpoint_gbps": per_endpoint,
        "aggregate_injection_tbps": n * per_endpoint / 1000.0,
        "gpu_injection_tbps": cfg.gpus * per_endpoint / 1000.0,
        "memory_injection_tbps": cfg.memory * per_endpoint / 1000.0,
        "gpu_memory_upper_bound_tbps": min(cfg.gpus, cfg.memory) * per_endpoint / 1000.0,
        "bisection_tbps": bis / 1000.0,
        "usable_bisection_tbps": min(bis, full) / 1000.0,
        "bisection_ratio": bis / full if full else float("nan"),
        "bisection_cut": f"{cut} links per plane ({cut_kind})",
        "local_links_per_plane": len(local),
        "global_links_per_plane": len(glob),
    }
    return res


# -----------------------------------------------------------------------------
# Output
# -----------------------------------------------------------------------------
def print_report(r: dict) -> None:
    i = r["inputs"]
    print("=" * 76)
    print(f"Optical Dragonfly: {i['gpus']:,} GPUs + {i['memory']:,} memory, "
          f"Benes {i['radix']}x{i['radix']} switches, {i['planes']} planes")
    print("=" * 76)
    if not r["feasible_topology"]:
        print("NOT BUILDABLE:", r["reason"])
        return
    d, o, b = r["design"], r["optical"], r["bandwidth"]
    print(f"Design   p={d['p']} endpoints/switch, a={d['a']} switches/group, "
          f"h={d['h']} global links/switch, g={d['g']} groups")
    print(f"         {d['ports_used_per_switch']} of {i['radix']} ports used; "
          f"{d['switches_per_plane']:,} switches per plane, {d['switches_total']:,} in total")
    die = f", {d['die_mm2_per_switch']} mm2 die" if d["die_mm2_per_switch"] else ""
    print(f"         each switch: {d['benes_cells_per_switch']} MZI cells, "
          f"{d['benes_stages_per_switch']} stages{die}")

    print("\nBandwidth (one direction)")
    print(f"  per fiber            {b['fiber_bandwidth_gbps']:,.0f} Gb/s "
          f"({i['lines']} wavelengths x {i['line_rate_gbps']:g} Gb/s)")
    print(f"  per endpoint         {b['per_endpoint_gbps'] / 1000:,.2f} Tb/s ({i['planes']} fibers)")
    print(f"  total injection      {b['aggregate_injection_tbps']:,.1f} Tb/s "
          f"(GPUs {b['gpu_injection_tbps']:,.1f}, memory {b['memory_injection_tbps']:,.1f})")
    print(f"  bisection            {b['bisection_tbps']:,.1f} Tb/s = "
          f"{b['bisection_ratio']:.0%} of full bisection")
    print(f"                       cut: {b['bisection_cut']}")
    if b["bisection_ratio"] > 1:
        print(f"  usable bisection     {b['usable_bisection_tbps']:,.1f} Tb/s "
              f"(limited by what the endpoints can send)")

    src_label = "booster output" if i["use_booster"] else "comb output"
    print(f"\nOptical loss, {src_label} to photodiode")
    print(f"  comb line (weakest)  {o['comb_out_dbm_per_line']:.1f} dBm after {o['comb_coupling_db']:.1f} dB "
          f"comb coupling" + (" (booster input)" if i["use_booster"] else ""))
    print(f"  fixed link loss      {o['fixed_link_loss_db']:.2f} dB (Tx + Rx chips, no switches or fiber)")
    print(f"  loss per switch      {o['switch_loss_db']:.2f} dB ({i['loss_case']}; {o['switch_loss_source']})")
    print(f"  loss per fiber stage {o['fiber_loss_per_stage_db']:.2f} dB (worst case)")
    print(f"  worst path           {o['worst_case_crossings']} switches, {o['worst_case_fiber_stages']} fiber "
          f"stages, {o['worst_case_loss_db']:.2f} dB")
    if i["use_booster"]:
        if math.isfinite(o["booster_total_needed_dbm"]):
            ok = "within" if o["booster_within_rating"] else "ABOVE"
            print(f"  booster output       {o['booster_total_needed_dbm']:.1f} dBm needed "
                  f"({ok} the {o['booster_max_dbm']:.0f} dBm rating)")
        else:
            print("  booster output       not needed; the comb alone closes the worst path")
    print(f"  launch per line      {o['launch_dbm_per_line']:.1f} dBm per fiber; receiver needs "
          f"{o['rx_sensitivity_dbm']:.2f} dBm")
    status = "link closes" if o["link_closes_for_all_pairs"] else "link DOES NOT close"
    print(f"  worst-case margin    {o['worst_case_margin_db']:+.1f} dB -> {status}")
    print(f"  switch loss allowed  {o['loss_budget_for_switches_db']:.1f} dB in total, "
          f"{o['max_loss_per_switch_db']:.2f} dB per switch on the worst path"
          + (" (booster at its rating)" if i["use_booster"] else ""))
    print(f"  fibers one comb can feed on the worst path: {o['max_fibers_per_comb_on_worst_path']}")
    print(f"  source power         comb {o['comb_electrical_w']:.2f} W + booster {o['booster_electrical_w']:.2f} W "
          f"-> {o['source_power_per_fiber_mw']:.0f} mW per fiber, {o['source_energy_fj_per_bit']:.0f} fJ/bit"
          + ("" if (not i["use_booster"] or o["booster_within_rating"]) else " (booster above its rating)"))
    print("  by pair type (switches crossed: number of pairs)")
    for k, v in o["by_pair_class"].items():
        hist = ", ".join(f"{c}: {cnt:,}" for c, cnt in v["crossings_histogram"].items())
        print(f"    {k:14s} {hist}")
        print(f"    {'':14s} loss min/mean/max {v['loss_db_min']:.1f}/{v['loss_db_mean']:.1f}/"
              f"{v['loss_db_max']:.1f} dB, {v['fraction_pairs_closing']:.0%} of pairs close")
    print()


def print_sweep(results: List[dict]) -> None:
    i0 = results[0]["inputs"]
    print("=" * 96)
    print(f"Radix sweep: {i0['gpus']:,} GPUs + {i0['memory']:,} memory, {i0['planes']} planes, "
          f"Benes switch loss = {i0['loss_case']} case")
    print("=" * 96)
    hdr = (f"{'radix':>5} {'build':>5} {'p,a,h,g':>16} {'switches':>9} {'bisect Tb/s':>11} "
           f"{'ratio':>6} {'switches':>8} {'dB per':>6} {'worst':>6} {'booster':>8} {'margin':>7} "
           f"{'fibers':>6} {'source':>7}")
    sub = (f"{'':>5} {'':>5} {'':>16} {'total':>9} {'':>11} {'':>6} {'crossed':>8} "
           f"{'switch':>6} {'dB':>6} {'dBm need':>8} {'dB':>7} {'/comb':>6} {'fJ/bit':>7}")
    print(hdr)
    print(sub)
    print("-" * len(hdr))
    for r in results:
        i = r["inputs"]
        if not r["feasible_topology"]:
            print(f"{i['radix']:>5} {'no':>5}  {r['reason']}")
            continue
        d, o, b = r["design"], r["optical"], r["bandwidth"]
        shape = f"{d['p']},{d['a']},{d['h']},{d['g']}"
        print(f"{i['radix']:>5} {'yes':>5} {shape:>16} {d['switches_total']:>9,} "
              f"{b['bisection_tbps']:>11,.1f} {b['bisection_ratio']:>6.0%} "
              f"{o['worst_case_crossings']:>8} {o['switch_loss_db']:>6.2f} "
              f"{o['worst_case_loss_db']:>6.1f} "
              f"{(format(o['booster_total_needed_dbm'], '8.1f') if i['use_booster'] else '       -')} "
              f"{o['worst_case_margin_db']:>+7.1f} "
              f"{o['max_fibers_per_comb_on_worst_path']:>6} {o['source_energy_fj_per_bit']:>7.0f}")
    print(f"\nbooster dBm need = total booster output that closes the worst path with "
          f"{i0['fibers_per_comb']} fibers per comb ({BOOSTER_MAX_DBM:g} dBm rating).")
    print("margin = launch power - worst-case loss - receiver sensitivity; "
          "negative means the link does not close.")
    print("fibers/comb = most fibers one comb + booster at its rating can feed on the worst path.")
    print("source fJ/bit = comb + booster electrical power per fiber / fiber bandwidth, with the booster\n"
          "                sized to the worst path (even when that is above its rating).\n")


def write_csv(results: List[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = ["radix", "gpus", "memory", "planes", "loss_case", "buildable", "p", "a", "h", "g",
            "switches_total", "per_endpoint_tbps", "aggregate_injection_tbps", "bisection_tbps",
            "bisection_ratio", "worst_switches_crossed", "worst_fiber_stages", "loss_per_switch_db",
            "fixed_link_loss_db", "worst_loss_db", "booster_needed_dbm", "worst_margin_db",
            "max_fibers_per_comb", "source_energy_fj_per_bit", "note"]
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in results:
            i = r["inputs"]
            base = [i["radix"], i["gpus"], i["memory"], i["planes"], i["loss_case"]]
            if not r["feasible_topology"]:
                w.writerow(base + [False] + [""] * 18 + [r["reason"]])
                continue
            d, o, b = r["design"], r["optical"], r["bandwidth"]
            w.writerow(base + [True, d["p"], d["a"], d["h"], d["g"], d["switches_total"],
                               round(b["per_endpoint_gbps"] / 1000, 3),
                               round(b["aggregate_injection_tbps"], 2), round(b["bisection_tbps"], 2),
                               round(b["bisection_ratio"], 4), o["worst_case_crossings"],
                               o["worst_case_fiber_stages"],
                               o["switch_loss_db"], round(o["fixed_link_loss_db"], 2),
                               round(o["worst_case_loss_db"], 2), round(o["booster_total_needed_dbm"], 2),
                               round(o["worst_case_margin_db"], 2),
                               o["max_fibers_per_comb_on_worst_path"],
                               round(o["source_energy_fj_per_bit"], 1), ""])


# -----------------------------------------------------------------------------
# Entry point
# -----------------------------------------------------------------------------
def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Bandwidth and optical loss of an optical Dragonfly built from Benes "
                    "silicon photonic switches. With no options, the USER SETTINGS at the top "
                    "of the file are used.")
    ap.add_argument("--gpus", type=int, default=GPUS)
    ap.add_argument("--memory", type=int, default=MEMORY, help="number of memory elements")
    ap.add_argument("--radix", type=int, default=RADIX, help=f"switch radix, one of {ALLOWED_RADICES}")
    ap.add_argument("--sweep", type=str, default=None,
                    help="comma-separated radices, e.g. 16,32,64,128 (overrides RUN_SWEEP)")
    ap.add_argument("--single", action="store_true", help="force a single run even if RUN_SWEEP is True")
    ap.add_argument("--loss-case", choices=["worst", "median"], default=LOSS_CASE)
    ap.add_argument("--planes", type=int, default=PLANES, help="fibers per endpoint")
    ap.add_argument("--p", type=int, default=None, help="endpoints per switch")
    ap.add_argument("--a", type=int, default=None, help="switches per group")
    ap.add_argument("--h", type=int, default=None, help="global links per switch")
    ap.add_argument("--memory-placement", choices=["spread", "grouped"], default=MEMORY_PLACEMENT)
    ap.add_argument("--objective", choices=["loss", "bandwidth", "balanced"], default=DESIGN_OBJECTIVE)
    ap.add_argument("--line-rate", type=float, default=LINE_RATE_GBPS, help="Gb/s per wavelength")
    ap.add_argument("--fibers-per-comb", type=int, default=FIBERS_PER_COMB,
                    help="transmit fibers fed by one comb + booster")
    ap.add_argument("--no-booster", action="store_true", default=not USE_BOOSTER,
                    help="send the comb lines straight to the Tx chips (no amplifier)")
    ap.add_argument("--booster-max", type=float, default=BOOSTER_MAX_DBM,
                    help="booster output rating, total dBm")
    ap.add_argument("--fiber-stage-db", type=float, default=FIBER_LOSS_PER_STAGE_DB,
                    help="loss of one fiber run between two chips, dB")
    ap.add_argument("--details", action="store_true", default=SHOW_DETAILS_IN_SWEEP,
                    help="print the detailed report for every radix in a sweep")
    ap.add_argument("--json", action="store_true", help="print full results as JSON")
    ap.add_argument("--no-csv", action="store_true", help="do not write the CSV file")
    return ap.parse_args()


def main() -> None:
    args = parse_args()

    def make(radix: int) -> NetworkConfig:
        return NetworkConfig(
            gpus=args.gpus, memory=args.memory, radix=radix, planes=args.planes,
            loss_case=args.loss_case, p=args.p, a=args.a, h=args.h,
            memory_placement=args.memory_placement, objective=args.objective,
            fiber_stage_db=args.fiber_stage_db,
            source=CombSource(line_rate_gbps=args.line_rate, fibers_per_comb=args.fibers_per_comb,
                              use_booster=not args.no_booster, booster_max_dbm=args.booster_max))

    if args.sweep:
        radices = [int(x) for x in args.sweep.split(",") if x.strip()]
        sweep = True
    elif RUN_SWEEP and not args.single:
        radices, sweep = list(SWEEP_RADICES), True
    else:
        radices, sweep = [args.radix], False

    bad = [r for r in radices if r not in BENES_SWITCHES]
    if bad:
        print(f"Radix {bad} not available. The OCS paper reports Benes loss only for radix "
              f"{ALLOWED_RADICES}; those values will be skipped.\n")
        radices = [r for r in radices if r in BENES_SWITCHES]
        if not radices:
            return

    results = [simulate(make(r)) for r in radices]

    if args.json:
        print(json.dumps(results if sweep else results[0], indent=2, default=str))
    elif sweep:
        print_sweep(results)
        if args.details:
            for r in results:
                print_report(r)
    else:
        print_report(results[0])

    if SAVE_CSV and not args.no_csv:
        name = "sweep" if sweep else f"radix{radices[0]}"
        path = Path(__file__).resolve().parent / "results" / \
            f"{name}_{args.gpus}gpu_{args.memory}mem_{args.loss_case}.csv"
        write_csv(results, path)
        print(f"CSV saved to {path}")


if __name__ == "__main__":
    main()
