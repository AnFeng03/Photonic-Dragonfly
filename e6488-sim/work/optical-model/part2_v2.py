#!/usr/bin/env python3
"""
part2_v2.py -- design-review part 2, rebuilt for the Benes-switch version of optical_dragonfly_sim.py
(imported unchanged). Needs numpy and matplotlib only.

  1. Calibration A: Kim et al. 2008 Dragonfly scale/structure vs the partner's topology code.
  2. Calibration B: switch-loss table vs the OCS paper's own component values (consistency check).
  3. Power: optical (transceivers + comb lasers needed to close the worst path) vs electrical leaf-spine.
  4. Lever sweep: loss per switch, fixed-loss cut, comb power: where the link closes / optical wins.
  5. Physical-numbers table, draft ASTRA-sim config, JSON of everything the deck uses.
"""
import os, sys, math, csv, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import optical_dragonfly_sim as S
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
N_GPU, PLANES, LINES = 1024, 16, 22
SENS = -19.36
E_OPT = 432.4e-15            # J/bit, optical link [SiPAM]
E_ELEC = 1.3e-12             # J/bit, electrical link
SW_W72 = 275.0               # W per 72-port electrical switch
ASSUMED = {"elec_port_rate_gbps": 800.0, "elec_switch_radix": 64, "laser_wall_plug_eff": 0.10}

def pwr_elec(n, per_gpu_gbps):
    ports = n * per_gpu_gbps / ASSUMED["elec_port_rate_gbps"]
    p_sw = ports * 3 * SW_W72 / 72.0
    p_link = n * per_gpu_gbps * 1e9 * 4 * E_ELEC
    return p_sw, p_link
PER_GPU_GBPS = LINES * 32 * PLANES
SP, LK = pwr_elec(N_GPU, PER_GPU_GBPS)
ELEC_KW = (SP + LK) / 1e3
k = ASSUMED["elec_switch_radix"]; ports = N_GPU * PER_GPU_GBPS / ASSUMED["elec_port_rate_gbps"]
LEAF, SPINE = math.ceil(ports / (k / 2)), math.ceil(ports / k)
XCVR_KW = N_GPU * PER_GPU_GBPS * 1e9 * E_OPT / 1e3
FIBERS = N_GPU * PLANES

def sim(radix, mem=0, **kw):
    return S.simulate(S.NetworkConfig(gpus=N_GPU, memory=mem, radix=radix, **kw))

def required_mw(L, X, n, fixed, fiber):
    return 10 ** ((SENS + fixed - X + n * L + fiber) / 10.0)

def total_kw(req_mw, n_ep=N_GPU):
    launch = max(req_mw, 5.0)
    xc = n_ep * PER_GPU_GBPS * 1e9 * E_OPT / 1e3
    return xc + launch * 1e-3 * LINES * n_ep * PLANES / ASSUMED["laser_wall_plug_eff"] / 1e3

out = {}
# ---------------- Calibration A -----------------------------------------------------------
cal = {"scale": []}
for kk in (15, 63):
    p = (kk + 1) // 4
    cal["scale"].append(dict(radix=kk, p=p, balanced_formula=2 * p * p * (2 * p * p + 1), max_endpoints_code=S.max_endpoints(kk)[0],
                             split=S.max_endpoints(kk)[1]))
d = S.DragonflyDesign(4, 8, 4, 33)
local, glob = S.build_topology(d)
hops = S.hop_distances(d.switches, local + glob)
grp = np.arange(d.switches) // d.a
pl = {}
for u, v in glob:
    key = tuple(sorted((int(grp[u]), int(grp[v])))); pl[key] = pl.get(key, 0) + 1
cal["balanced_p4"] = dict(endpoints=d.p * d.switches, ports=d.ports_used, switches=d.switches,
                          diameter_hops=int(hops.max()), group_pairs=len(pl), links_per_pair=sorted(set(pl.values())))
out["calA"] = cal
# ---------------- Calibration B: switch loss vs the paper's components -------------------------
rows = []
for R, v in S.BENES_SWITCHES.items():
    stages = 2 * int(math.log2(R)) - 1
    comp = stages * 0.2 + 2 * 0.5 + 2 * 0.4 + 0.5 * 0.5   # cells + 2 edge couplers + 2 pol parts + 5 mm waveguide
    rows.append(dict(radix=R, worst=v["worst_db"], median=v["median_db"], components=round(comp, 2), stages=stages,
                     diff_vs_median=round(comp - v["median_db"], 2), source=v["source"]))
out["calB"] = rows
# ---------------- Power per radix ------------------------------------------------------
per = {}
for R in (16, 32, 64, 128):
    r = sim(R); o, dsg, b = r["optical"], r["design"], r["bandwidth"]
    worst = o["worst_case_loss_db"]; need = SENS + worst
    mw = max(10 ** (need / 10), 5.0)
    laser_opt_kw = mw * 1e-3 * LINES * FIBERS / 1e3
    per[R] = dict(design=[dsg["p"], dsg["a"], dsg["h"], dsg["g"]], ports=dsg["ports_used_per_switch"], switches_plane=dsg["switches_per_plane"],
                  switches_total=dsg["switches_total"], crossings=o["worst_case_crossings"], sw_db=o["switch_loss_db"], fixed_db=o["fixed_link_loss_db"],
                  worst_db=worst, margin_db=o["worst_case_margin_db"], closes=o["link_closes_for_all_pairs"],
                  need_dbm=need, need_mw=mw, comb_multiple=mw / 5.0, laser_optical_kw=laser_opt_kw,
                  laser_wall_kw=laser_opt_kw / ASSUMED["laser_wall_plug_eff"], xcvr_kw=XCVR_KW,
                  total_kw=total_kw(10 ** (need / 10)), ratio_vs_elec=total_kw(10 ** (need / 10)) / ELEC_KW,
                  bisection_ratio=b["bisection_ratio"], bisection_tbps=b["bisection_tbps"], per_endpoint_tbps=b["per_endpoint_gbps"] / 1000,
                  max_loss_per_switch=o["max_loss_per_switch_db"], budget_db=o["loss_budget_for_switches_db"],
                  pairs_closing=o["by_pair_class"]["GPU-GPU"]["fraction_pairs_closing"], max_endpoints=S.max_endpoints(R)[0],
                  max_split=S.max_endpoints(R)[1])
out["per_radix"] = per
out["elec"] = dict(per_gpu_gbps=PER_GPU_GBPS, p_switch_kw=SP / 1e3, p_link_kw=LK / 1e3, total_kw=ELEC_KW, leaf=LEAF, spine=SPINE)
# memory-64 variant (default of the new script) for reference
mem64 = {}
for R in (16, 32, 64, 128):
    r = sim(R, 64); o, dsg = r["optical"], r["design"]
    nep = N_GPU + 64
    e_kw = sum(pwr_elec(nep, PER_GPU_GBPS)) / 1e3
    need = SENS + o["worst_case_loss_db"]
    mem64[R] = dict(design=[dsg["p"], dsg["a"], dsg["h"], dsg["g"]], crossings=o["worst_case_crossings"], worst_db=o["worst_case_loss_db"],
                    margin_db=o["worst_case_margin_db"], total_kw=total_kw(10 ** (need / 10), nep), elec_kw=e_kw)
out["mem64"] = mem64

# ---------------- Needed to close (radix 16, 32) ---------------------------------------------------
need = {}
for R in (16, 32):
    p = per[R]; n = p["crossings"]; gap = -p["margin_db"]
    need[R] = dict(gap_db=gap, cut_per_switch=gap / n, fixed_cut=gap, comb_multiple=10 ** (gap / 10), max_L_close=p["max_loss_per_switch"])
out["need_to_close"] = need

# ---------------- Lever sweep ---------------------------------------------------------------
Ls = np.linspace(1, 8, 141); Xs = np.linspace(0, 8, 161)
fig, axes = plt.subplots(1, 2, figsize=(11, 4.7), dpi=200, sharey=True)
cols = ["#E6F2E7", "#FEF3DC", "#FBE9E7"]
rowsT = []
for ax, R in zip(axes, (16, 32)):
    p = per[R]; n = p["crossings"]; fixed = p["fixed_db"]; fiber = p["worst_db"] - fixed - n * p["sw_db"]
    code = np.zeros((len(Xs), len(Ls))); ratio = np.zeros_like(code)
    for i, X in enumerate(Xs):
        for j, L in enumerate(Ls):
            req = required_mw(L, X, n, fixed, fiber); ratio[i, j] = total_kw(req) / ELEC_KW
            code[i, j] = 0 if req <= 5.0 else (1 if ratio[i, j] <= 1 else 2)
    ax.pcolormesh(Ls, Xs, code, cmap=ListedColormap(cols), vmin=0, vmax=2, shading="auto")
    for p_mw, ls in ((5, "-"), (10, "--"), (20, ":")):
        Lb = (10 * math.log10(p_mw) - SENS - fixed - fiber + Xs) / n
        ax.plot(Lb, Xs, color="#2E7D32" if p_mw == 5 else "#8A94A6", ls=ls, lw=2 if p_mw == 5 else 1.3)
        ax.text(Lb[-1] + 0.05, 7.6, f"{p_mw} mW", fontsize=8.5, color="#2E7D32" if p_mw == 5 else "#5B6678", va="center")
    ax.contour(Ls, Xs, ratio, levels=[1.0], colors=["#B45309"], linewidths=2)
    ax.plot([p["sw_db"]], [0], "o", color="#C0392B", ms=9, mec="white", mew=1.5, zorder=5)
    ax.annotate(f"today\n{p['sw_db']} dB", (p["sw_db"], 0), xytext=(8, 14), textcoords="offset points", fontsize=9, color="#C0392B", fontweight="bold")
    ax.text(1.1, 7.5, "link closes at 5 mW", fontsize=9, color="#2E7D32", fontweight="bold")
    ax.set_title(f"Radix {R}: {n} crossings on the worst path", fontsize=11, fontweight="bold", color="#14213D", loc="left")
    ax.set_xlabel("Loss per switch crossing (dB)", fontsize=10); ax.set_xlim(1, 8); ax.set_ylim(0, 8)
    for s_ in ("top", "right"): ax.spines[s_].set_visible(False)
    for X in (0, 2, 4, 6):
        Lc = (10 * math.log10(5.0) - SENS - fixed - fiber + X) / n
        lo, hi = 0.0, 40.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if total_kw(required_mw(mid, X, n, fixed, fiber)) <= ELEC_KW: lo = mid
            else: hi = mid
        rowsT.append([R, X, round(Lc, 2), round(lo, 2)])
axes[0].set_ylabel("Reduction in fixed link loss (dB)", fontsize=10)
fig.legend(handles=[Patch(fc=cols[0], ec="#2E7D32", label="Closes at 5 mW per color"),
                    Patch(fc=cols[1], ec="#B45309", label="Needs more laser; still less power than electrical"),
                    Patch(fc=cols[2], ec="#C0392B", label="Uses more power than electrical")], loc="lower center", ncol=3, fontsize=9, frameon=False, bbox_to_anchor=(0.5, -0.02))
fig.suptitle("Which parts would close the link? (1,024 GPUs; lines = comb power per color needed)", fontsize=11.5, x=0.02, ha="left", color="#14213D")
fig.tight_layout(rect=(0, 0.05, 1, 0.95)); fig.savefig(os.path.join(OUT, "lever_sweep.png"))
with open(os.path.join(OUT, "lever_table.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["radix", "fixed_loss_cut_dB", "max_loss_per_crossing_close_at_5mW", "max_loss_per_crossing_power_parity_with_electrical"]); w.writerows(rowsT)
out["lever_table"] = rowsT

# ---------------- crossover curves (for the deck) ------------------------------------------------
curves = {"L": [round(x * 0.25, 2) for x in range(0, 33)]}
for R in (16, 32):
    p = per[R]; n = p["crossings"]; fixed = p["fixed_db"]; fiber = p["worst_db"] - fixed - n * p["sw_db"]
    curves[f"R{R}"] = [round(total_kw(required_mw(L, 0, n, fixed, fiber)), 1) for L in curves["L"]]
    lo, hi = 0.0, 40.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if total_kw(required_mw(mid, 0, n, fixed, fiber)) <= ELEC_KW: lo = mid
        else: hi = mid
    curves[f"R{R}_parity"] = lo; curves[f"R{R}_fiber"] = fiber; curves[f"R{R}_n"] = n
curves["elec_kw"] = ELEC_KW
out["curves"] = curves

# ---------------- physical numbers table ---------------------------------------------------------
fx, parts = S.LinkBudget().fixed_db(22)
tab = [("Comb lines per fiber", 22, "", "Innolume COMB1310-50-CoC", "sourced (preliminary spec)"),
       ("Power per line", 5.0, "mW (7.0 dBm)", "Innolume", "sourced"),
       ("Data rate per line", 32, "Gb/s", "Wang 2025, range 16-32", "sourced"),
       ("Fiber bandwidth", 704, "Gb/s one direction", "22 x 32", "derived"),
       ("Fibers (planes) per GPU", 16, "", "Wang 2025 (16); SiPAM (18)", "sourced"),
       ("Receiver sensitivity", SENS, "dBm @32 Gb/s", "Wang 2025 Table I", "sourced"),
       ("Fixed link loss (no switches)", round(fx, 2), "dB", "Wang 2025 adapted to 22 lines, 3 interleaver stages", "adapted"),
       ("  comb-to-fiber coupling", 2.20, "dB", "placeholder for bare chip", "ASSUMED"),
       ("  modulator penalties", 7.29, "dB", "Wang 2025", "sourced"),
       ("Budget left for switches", round(7.0 + 19.36 - fx, 2), "dB", "launch - sensitivity - fixed", "derived"),
       ("Switch loss per crossing R16", 3.45, "dB worst (median 3.40)", "OCS paper Fig. 4(c), read from plot", "estimated"),
       ("Switch loss per crossing R32", 4.00, "dB worst (median 3.85)", "OCS paper Table II (upper bound)", "sourced (bound)"),
       ("Switch loss per crossing R64", 4.50, "dB worst (median 4.30)", "OCS paper Table II (upper bound)", "sourced (bound)"),
       ("Switch loss per crossing R128", 5.00, "dB worst (median 4.85)", "OCS paper Table II (upper bound)", "sourced (bound)"),
       ("Fiber loss", 0.35, "dB/km", "typical O-band fiber", "ASSUMED"),
       ("Fiber lengths endpoint/local/global", "2 / 3 / 30", "m", "", "ASSUMED"),
       ("Optical link energy", 432.4, "fJ/bit", "SiPAM 64-color reference", "sourced (transceiver only)"),
       ("Electrical link energy", 1.3, "pJ/bit", "SiPAM", "sourced"),
       ("Electrical switch power", 275, "W @ 72 ports, scaled by ports", "SiPAM", "sourced"),
       ("Electrical port rate", 800, "Gb/s", "", "ASSUMED"),
       ("Electrical switch radix", 64, "", "", "ASSUMED"),
       ("Laser wall-plug efficiency", 0.10, "", "", "ASSUMED"),
       ("Optical switch static power", 0, "W", "circuit switch holds state", "ASSUMED; reconfiguration energy not modeled"),
       ("Crosstalk and blocking (Benes)", "not in budget", "", "OCS paper", "NOT MODELED")]
with open(os.path.join(OUT, "physical_numbers.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["parameter", "value", "unit", "source", "status"]); w.writerows(tab)
gbs = PER_GPU_GBPS / 8.0
open(os.path.join(OUT, "astra_electrical_baseline_DRAFT.yml"), "w").write(f"""# DRAFT electrical baseline for the ASTRA-sim analytical backend -- check keys against the TA starter config
topology: [ Switch ]
npus_count: [ {N_GPU} ]
bandwidth: [ {gbs:.1f} ]   # GB/s per NPU = {PER_GPU_GBPS/1000:.2f} Tb/s, same injection as the optical design
latency: [ 1000.0 ]        # ns, ASSUMED; replace with the TA value
""")
json.dump(out, open(os.path.join(OUT, "part2_results.json"), "w"), indent=2, default=str)
json.dump(curves, open(os.path.join(OUT, "curves.json"), "w"))
print(json.dumps({k_: v for k_, v in out.items() if k_ not in ("curves",)}, indent=1, default=str))
