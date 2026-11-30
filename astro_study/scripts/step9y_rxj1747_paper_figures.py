#!/usr/bin/env python3
"""
Step 9y (Paper B1): Four publication figures for RX J1747.4+6626.

Inputs (astro_study/results unless noted):
  step9w_rxj1747_optical_spx_overlay.json
  step9v_rxj1747_sed_table.json
  step9u_rxj1747_aperture_detail.json
  step15_detrended_summary.json
  scratch/gap_study/neowise_lcs.json  (J174727.17+662623.7)
  scratch/gap_study/spherex/ndf_j174727.json

Outputs (astro_study/figures/):
  paper1_fig1_multimission_lc.png
  paper1_fig2_iccf_lag.png
  paper1_fig3_difference_sed.png
  paper1_fig4_aperture_ratios.png
  + paper1_figure_captions.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/Users/kripaskhatiwadaicloud.com/blinkit")
RES = ROOT / "astro_study" / "results"
FIG = ROOT / "astro_study" / "figures"
SCRATCH = ROOT / "scratch" / "gap_study"
FIG.mkdir(parents=True, exist_ok=True)

# DESI DR1 Greene & Ho virial mass → Lyu+2019 (STATUS / PAPER_ASSESSMENT)
Z = 0.141965
LYU_REST = 107.6  # days
LYU_OBS = LYU_REST * (1.0 + Z)
MEASURED_REST = 105.6
MEASURED_REST_LO = 44.3
MEASURED_REST_HI = 35.1

plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
        "axes.linewidth": 1.0,
        "axes.labelsize": 11,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 8,
        "figure.dpi": 160,
        "savefig.dpi": 220,
        "savefig.bbox": "tight",
    }
)


def mjd_to_year(mjd: float) -> float:
    return 2000.0 + (mjd - 51544.5) / 365.25


def save(fig: plt.Figure, name: str) -> Path:
    out = FIG / name
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    print(f"wrote {out}")
    return out


def fig1_multimission_lc() -> Path:
    opt = json.loads((RES / "step9w_rxj1747_optical_spx_overlay.json").read_text())
    neo = json.loads((SCRATCH / "neowise_lcs.json").read_text())["J174727.17+662623.7"]
    sph = json.loads((SCRATCH / "spherex" / "ndf_j174727.json").read_text())["light_curves"]
    sed = json.loads((RES / "step9v_rxj1747_sed_table.json").read_text())

    fig, axes = plt.subplots(2, 1, figsize=(8.2, 6.4), sharex=True, gridspec_kw={"hspace": 0.08})

    # --- optical ---
    ax = axes[0]
    for band, color, marker in (("g", "#1d4ed8", "o"), ("r", "#0f766e", "s")):
        rows = [q for q in opt["quarters"] if q["band"] == band and q["n"] >= 3]
        y = [q["year"] for q in rows]
        m = [q["wmean"] for q in rows]
        e = [q["err_of_mean"] for q in rows]
        ax.errorbar(y, m, yerr=e, fmt=marker, ms=4, color=color, ecolor=color, elinewidth=0.8, capsize=2, label=f"ZTF {band} (quarter)")
    # SPHEREx D1 AB (timeline only)
    d1 = opt["spherex_d1_roll_locked"]
    # approximate years from sed mjd ranges
    d1row = next(r for r in sed["sed_rows"] if r["detector"] == 1)
    y25 = 0.5 * (mjd_to_year(d1row["mjd_2025_range"][0]) + mjd_to_year(d1row["mjd_2025_range"][1]))
    y26 = 0.5 * (mjd_to_year(d1row["mjd_2026_range"][0]) + mjd_to_year(d1row["mjd_2026_range"][1]))
    ax.errorbar(
        [y25, y26],
        [d1["m_ab_2025"], d1["m_ab_2026"]],
        yerr=[0.1, 0.08],
        fmt="D",
        ms=6,
        color="#7c3aed",
        ecolor="#7c3aed",
        label="SPHEREx D1 AB (aperture; offset)",
    )
    ax.invert_yaxis()
    ax.set_ylabel("Magnitude (brighter up)")
    ax.set_title("RX J1747.4+6626 — multi-mission light curve", fontsize=12, pad=8)
    ax.legend(loc="upper left", frameon=False, ncol=2)
    ax.axvspan(2025.3, 2026.3, color="#ede9fe", zorder=0)
    ax.text(2025.8, ax.get_ylim()[0] + 0.08, "SPHEREx\n2025-26", ha="center", va="top", fontsize=8, color="#5b21b6")
    ax.grid(True, alpha=0.25)

    # --- mid-IR ---
    ax = axes[1]
    neo_y = [e["year"] for e in neo]
    ax.errorbar(
        neo_y,
        [e["w1"] for e in neo],
        yerr=[e["ew1"] for e in neo],
        fmt="o",
        ms=4,
        color="#ea580c",
        ecolor="#ea580c",
        elinewidth=0.8,
        capsize=2,
        label="NEOWISE W1",
    )
    ax.errorbar(
        neo_y,
        [e["w2"] for e in neo],
        yerr=[e["ew2"] for e in neo],
        fmt="s",
        ms=3.5,
        color="#b91c1c",
        ecolor="#b91c1c",
        elinewidth=0.8,
        capsize=2,
        label="NEOWISE W2",
        alpha=0.85,
    )
    for key, color, label in (("D4_W1", "#c2410c", "SPHEREx D4~W1"), ("D6_W2", "#991b1b", "SPHEREx D6~W2")):
        pts = [p for p in sph[key] if p.get("vega_mag") is not None]
        ax.errorbar(
            [p["year"] for p in pts],
            [p["vega_mag"] for p in pts],
            yerr=[p.get("vega_err", 0.05) for p in pts],
            fmt="D",
            ms=5.5,
            color=color,
            ecolor=color,
            label=label,
        )
    ax.invert_yaxis()
    ax.set_xlabel("Year")
    ax.set_ylabel("Vega mag (brighter up)")
    ax.legend(loc="upper left", frameon=False, ncol=2)
    ax.axvspan(2025.3, 2026.3, color="#ffedd5", zorder=0)
    ax.set_xlim(2013.5, 2026.8)
    ax.grid(True, alpha=0.25)
    fig.text(
        0.5,
        0.01,
        "Optical: ZTF/ALeRCE PSF mags. D1 AB is aperture-based (timeline only). Mid-IR: NEOWISE Vega + SPHEREx D4/D6 Vega.",
        ha="center",
        fontsize=7.5,
        color="#475569",
    )
    return save(fig, "paper1_fig1_multimission_lc.png")


def fig2_iccf_lag() -> Path:
    s15 = json.loads((RES / "step15_detrended_summary.json").read_text())["ndf_j174727"]["W1"]
    lags = np.asarray(s15["iccf_lags"], float)
    r = np.asarray(s15["iccf_r"], float)
    tau_obs = s15["tau_cent_nom_detrended"]  # 125.2
    tau_med = s15["tau_cent_med"]
    lo = s15["tau_cent_err_lo"]
    hi = s15["tau_cent_err_hi"]

    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    ax.plot(lags, r, color="#1e293b", lw=1.6, label="ICCF (cubic-detrended W1)")
    ax.axhline(0, color="#94a3b8", lw=0.8)
    # FR/RSS uncertainty band around median centroid
    ax.axvspan(tau_med - lo, tau_med + hi, color="#93c5fd", alpha=0.45, label=f"FR/RSS τ_cent {tau_med:.0f} (−{lo:.0f}/+{hi:.0f}) d obs")
    ax.axvline(tau_obs, color="#1d4ed8", ls="--", lw=1.4, label=f"Nominal τ_cent = {tau_obs:.1f} d obs ({MEASURED_REST:.1f} d rest)")
    ax.axvline(LYU_OBS, color="#dc2626", ls=":", lw=1.8, label=f"Lyu+19 from DESI M_BH = {LYU_OBS:.1f} d obs ({LYU_REST:.1f} d rest)")
    ax.set_xlim(-50, 400)
    ax.set_ylim(-0.55, 0.95)
    ax.set_xlabel("Lag τ (observed days; MIR minus optical)")
    ax.set_ylabel("ICCF correlation r")
    ax.set_title("RX J1747.4+6626 — dust reverberation lag (W1)", fontsize=12)
    ax.legend(loc="lower right", frameon=False)
    ax.grid(True, alpha=0.25)
    ax.text(
        0.02,
        0.98,
        f"Rest-frame: measured {MEASURED_REST:.1f} (−{MEASURED_REST_LO:.0f}/+{MEASURED_REST_HI:.0f}) d\n"
        f"Lyu+19 (DESI log M_BH=7.34): {LYU_REST:.1f} d\n"
        f"Circular-shift FAP = {s15['p_false_alarm_circular']}",
        transform=ax.transAxes,
        va="top",
        fontsize=8,
        color="#334155",
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#e2e8f0", alpha=0.9),
    )
    return save(fig, "paper1_fig2_iccf_lag.png")


def fig3_difference_sed() -> Path:
    sed = json.loads((RES / "step9v_rxj1747_sed_table.json").read_text())
    rows = [
        r
        for r in sed["sed_rows"]
        if isinstance(r.get("rx_j1747"), dict)
        and r["rx_j1747"].get("df_ujy") is not None
        and r.get("wl_um_mean_pairs") is not None
    ]
    # one row per detector (prefer first full measurement)
    by_det: dict[int, dict] = {}
    for r in rows:
        by_det.setdefault(r["detector"], r)
    rows = [by_det[d] for d in sorted(by_det)]
    flag_map = {p["det"]: p["flag"] for p in sed["paper_recommended_points"]}
    colors = {
        "PRIMARY": "#1d4ed8",
        "PRIMARY_LW": "#0f766e",
        "SUPPORTIVE_FEW_PAIRS": "#ca8a04",
        "SUPPORTIVE_STAR_TAIL": "#ea580c",
    }

    fig, ax = plt.subplots(figsize=(7.2, 4.8))
    for r in rows:
        det = r["detector"]
        flag = flag_map[det]
        rx = r["rx_j1747"]
        wl = r["wl_um_mean_pairs"]
        df = rx["df_ujy"]
        err = rx["err_ujy"]
        snr = rx.get("snr")
        if snr is None and err:
            snr = df / err
        ax.errorbar(
            wl,
            df,
            yerr=err,
            fmt="o",
            ms=8,
            color=colors[flag],
            ecolor=colors[flag],
            elinewidth=1.2,
            capsize=3,
            label=f"D{det} · {flag.replace('_', ' ').title()}",
        )
        ax.text(
            wl,
            df + err + 18,
            f"D{det}\nSNR {snr:+.2f}",
            ha="center",
            va="bottom",
            fontsize=7.5,
            color=colors[flag],
        )
    ax.axhline(0, color="#94a3b8", lw=0.9)
    ax.set_xlabel("Wavelength (um)")
    ax.set_ylabel("dF = F(2026) - F(2025) (uJy)")
    ax.set_title("Roll-locked annual difference SED (D1-D6)", fontsize=12)
    zc = sed["coherent_D1_D4_strict"]["Z_coh"]
    ax.text(
        0.02,
        0.98,
        f"Z_coh (D1-D4) = +{zc:.2f} (all positive)\n"
        "QA: MAD<=0.06 (D1-D4); MAD<=0.12 (D5-D6)\n"
        "D6: 0/1121 stars at |SNR|>=3.32",
        transform=ax.transAxes,
        va="top",
        fontsize=8,
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#e2e8f0", alpha=0.92),
    )
    ax.legend(loc="lower right", frameon=False, fontsize=7.5)
    ax.set_xlim(0.6, 5.4)
    ax.grid(True, alpha=0.25)
    return save(fig, "paper1_fig3_difference_sed.png")


def fig4_aperture() -> Path:
    ap = json.loads((RES / "step9u_rxj1747_aperture_detail.json").read_text())["per_detector"]
    dets = [f"D{i}" for i in range(1, 7)]
    ratios = [ap[d]["median_ratio"] for d in dets]
    n_both = [ap[d]["n_both_positive"] for d in dets]
    n_pairs = [ap[d]["n_pairs"] for d in dets]
    colors = []
    for d, r in zip(dets, ratios):
        if d in ("D1", "D5", "D6") and r >= 0.9:
            colors.append("#0f766e")
        elif r >= 0.7:
            colors.append("#ca8a04")
        else:
            colors.append("#ea580c")

    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(8.4, 4.0), gridspec_kw={"wspace": 0.28})

    x = np.arange(len(dets))
    bars = ax0.bar(x, ratios, color=colors, edgecolor="#1e293b", linewidth=0.6)
    ax0.axhline(1.0, color="#1e293b", ls="--", lw=1.0, label="df5/df3 = 1 (nuclear)")
    ax0.set_xticks(x)
    ax0.set_xticklabels(dets)
    ax0.set_ylabel("Median df(5×5) / df(3×3)")
    ax0.set_title("Aperture ratio by detector")
    ax0.set_ylim(0, 2.4)
    for i, (r, nb, np_) in enumerate(zip(ratios, n_both, n_pairs)):
        ax0.text(i, r + 0.06, f"{r:.2f}\n{nb}/{np_}+", ha="center", va="bottom", fontsize=7.5)
    ax0.legend(frameon=False, loc="upper right")
    ax0.grid(True, axis="y", alpha=0.25)

    # scatter df3 vs df5 for all pairs with both
    for d, c in zip(dets, colors):
        for p in ap[d]["pairs"]:
            if p.get("df3") is None or p.get("df5") is None:
                continue
            ax1.scatter(p["df3"], p["df5"], s=28, color=c, edgecolors="#1e293b", linewidths=0.3, label=d if d not in ax1.get_legend_handles_labels()[1] else "")
    lim = [-50, 550]
    ax1.plot(lim, lim, "--", color="#64748b", lw=1.0, label="1:1")
    ax1.set_xlim(lim)
    ax1.set_ylim(lim)
    ax1.set_xlabel("df 3×3 (µJy)")
    ax1.set_ylabel("df 5×5 (µJy)")
    ax1.set_title("Per-pair differential fluxes")
    # unique legend
    handles, labels = ax1.get_legend_handles_labels()
    uniq = dict(zip(labels, handles))
    ax1.legend(uniq.values(), uniq.keys(), frameon=False, fontsize=7.5, loc="upper left", ncol=2)
    ax1.grid(True, alpha=0.25)
    fig.suptitle("RX J1747.4+6626 — aperture consistency", fontsize=12, y=1.02)
    fig.text(
        0.5,
        -0.02,
        "D1/D5/D6 are nuclear-stable (ratio≈1, both apertures usually +). D2/D4 lower ratios are noise/host dilution; absolute F5/F3>1 on all detectors.",
        ha="center",
        fontsize=7.5,
        color="#475569",
    )
    return save(fig, "paper1_fig4_aperture_ratios.png")


def main() -> None:
    paths = [
        fig1_multimission_lc(),
        fig2_iccf_lag(),
        fig3_difference_sed(),
        fig4_aperture(),
    ]
    captions = {
        "target": "RX J1747.4+6626",
        "figures": {
            "paper1_fig1_multimission_lc.png": (
                "Multi-mission light curve. Top: ZTF/ALeRCE g and r quarterly means with SPHEREx D1 "
                "roll-locked AB magnitudes (aperture AB for timeline shape only; not colour-matched to ZTF PSF). "
                "Bottom: NEOWISE-R W1/W2 Vega epochs and SPHEREx D4/D6 Vega. Shaded band marks the 2025–2026 SPHEREx window."
            ),
            "paper1_fig2_iccf_lag.png": (
                f"Cubic-detrended ICCF for optical vs W1. Nominal centroid {MEASURED_REST:.1f} d rest "
                f"({MEASURED_REST} (−{MEASURED_REST_LO:.0f}/+{MEASURED_REST_HI:.0f}) d) matches Lyu+2019 prediction "
                f"{LYU_REST:.1f} d from DESI DR1 virial log M_BH = 7.34. Circular-shift FAP = 0."
            ),
            "paper1_fig3_difference_sed.png": (
                "Roll-locked (+365.25 d) difference SED D1–D6. Primary points D1/D2/D4 and D6 (0/1121 stars). "
                "D3 supportive (2 pairs); D5 supportive (star tail under MAD≤0.12). Z_coh(D1–D4)=+8.05."
            ),
            "paper1_fig4_aperture_ratios.png": (
                "Aperture test. Left: median df5/df3 per detector; D1/D5/D6 near unity. Right: per-pair df3 vs df5. "
                "D2/D4 lower ratios are consistent with host dilution / noise; absolute F5/F3 > 1 on every detector."
            ),
        },
        "outputs": [str(p) for p in paths],
    }
    cap_path = FIG / "paper1_figure_captions.json"
    cap_path.write_text(json.dumps(captions, indent=2))
    print(f"wrote {cap_path}")


if __name__ == "__main__":
    main()
