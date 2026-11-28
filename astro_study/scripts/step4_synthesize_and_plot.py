#!/usr/bin/env python3
"""
Step 4: Master 16-Year Synthesis (AllWISE 2010 + NEOWISE 2014-2024 + SPHEREx 2025-2026),
102-Channel Emission-Line / Hot-Dust Physical Analysis, and Publication-Grade Pillow Figures.
"""
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
FIG_DIR = BASE / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

FINALIST_META = [
    ("ndf_j174727", "J174727.17+662623.7", "RX J1747.4+6626", "CL-AGN Turn-Off", 0.1416, "NDF"),
    ("ndf_j180328", "J180328.89+673810.5", "QSO B1803+6737", "Turn-On QSO", 0.1360, "NDF"),
    ("ndf_j175824", "J175824.24+653107.5", "RX J17584+6531", "Flare-then-Plunge Sy1", 0.3261, "NDF"),
    ("ndf_j175723", "J175723.92+653609.8", "7C 1757+6536", "Stern-Crossing BL Lac", 1.6446, "NDF"),
    ("ndf_j175445", "J175445.72+662349.4", "2MASX J17544579", "Galaxy Dust Echo", 0.0873, "NDF"),
    ("ndf_j174829", "J174829.31+655424.1", "WISEA J1748+6554*", "Uncat. Galaxy Var.", 0.1174, "NDF"),
    ("ndf_j175905", "J175905.14+652057.1", "WISEA J1759+6520*", "Uncat. Rising AGN", None, "NDF"),
    ("sdf_j050754", "J050754.67-610443.1", "PMN J0507-6104", "2.65-mag Blazar", 1.0890, "SDF"),
    ("sdf_j051330", "J051330.75-600237.2", "Gaia 4761304678", "Rising SDF AGN", 0.3400, "SDF"),
    ("sdf_j051659", "J051659.38-604157.6", "WISEA J0516-6041*", "Uncat. SDF Transient", None, "SDF"),
]

REST_LINES = [
    ("Ha", 0.6563),
    ("PaB", 1.2818),
    ("PaA", 1.8751),
    ("PAH3.3", 3.290),
    ("BrA", 4.0512),
]


def load_font(size, bold=False):
    candidates = (
        ["/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Helvetica.ttc",
         "/Library/Fonts/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]
        if bold else
        ["/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Helvetica.ttc",
         "/Library/Fonts/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"]
    )
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size, index=(1 if bold and p.endswith(".ttc") else 0))
            except Exception:
                try:
                    return ImageFont.truetype(p, size=size)
                except Exception:
                    pass
    return ImageFont.load_default()


def lum_dist_cm(z):
    """Flat LCDM (H0=70, Om=0.3, Ol=0.7) luminosity distance in cm."""
    if z is None or z <= 0:
        return None
    zs = np.linspace(0, z, 500)
    ez = np.sqrt(0.3 * (1 + zs) ** 3 + 0.7)
    dc_mpc = (299792.458 / 70.0) * float(np.trapezoid(1.0 / ez, zs))
    dl_mpc = dc_mpc * (1.0 + z)
    return dl_mpc * 3.085677581e24


def mjd_to_year(mjd):
    return 2000.0 + (mjd - 51544.5) / 365.25


def measure_line_excess(channels, z):
    """Measure local-continuum excess (SNR & fractional excess) at rest-frame lines."""
    if not channels or z is None:
        return {}
    wls = np.array([c["wl_um"] for c in channels])
    flx = np.array([c["flux_ujy"] for c in channels])
    err = np.array([max(c["err_ujy"], 1e-3) for c in channels])
    out = {}
    for name, wl0 in REST_LINES:
        wl_obs = wl0 * (1.0 + z)
        if not (0.80 <= wl_obs <= 4.85):
            continue
        # Line window: within 2.5% of wl_obs; continuum window: 3% to 10% on either side
        in_line = np.abs(wls - wl_obs) / wl_obs <= 0.025
        in_cont = (np.abs(wls - wl_obs) / wl_obs > 0.035) & (np.abs(wls - wl_obs) / wl_obs <= 0.11)
        if np.sum(in_line) >= 1 and np.sum(in_cont) >= 3:
            # Linear continuum fit across surrounding channels
            cx, cy, ce = wls[in_cont], flx[in_cont], err[in_cont]
            # Clip single outliers in continuum
            med = float(np.median(cy))
            mad = float(np.median(np.abs(cy - med))) + 1e-3
            keep = np.abs(cy - med) <= 3.5 * 1.4826 * mad + 2.0 * ce
            if np.sum(keep) >= 2:
                cx, cy, ce = cx[keep], cy[keep], ce[keep]
            coef = np.polyfit(cx, cy, 1, w=1.0 / ce)
            lx, ly, le = wls[in_line], flx[in_line], err[in_line]
            pred = np.polyval(coef, lx)
            # Peak excess channel
            idx = int(np.argmax((ly - pred) / le))
            exc = float(ly[idx] - pred[idx])
            cont_val = float(pred[idx])
            snr = exc / float(le[idx])
            out[name] = {
                "wl_obs_um": round(wl_obs, 3),
                "ch_wl_um": round(float(lx[idx]), 3),
                "excess_ujy": round(exc, 1),
                "cont_ujy": round(cont_val, 1),
                "frac_excess": round(exc / cont_val, 3) if cont_val > 0 else None,
                "snr": round(snr, 2),
            }
    return out


def find_blind_features(channels):
    """For z=None targets, find top >3-sigma narrow emission spikes above local continuum."""
    if not channels or len(channels) < 15:
        return []
    wls = np.array([c["wl_um"] for c in channels])
    flx = np.array([c["flux_ujy"] for c in channels])
    err = np.array([max(c["err_ujy"], 1e-3) for c in channels])
    spikes = []
    for i in range(3, len(wls) - 3):
        if flx[i] <= 0 or flx[i] / err[i] < 4:
            continue
        idx_c = [j for j in range(max(0, i - 5), min(len(wls), i + 6)) if abs(j - i) >= 2 and flx[j] > 0]
        if len(idx_c) < 4:
            continue
        cx, cy = wls[idx_c], flx[idx_c]
        cont = float(np.median(cy))
        exc = float(flx[i] - cont)
        # Robust continuum scatter
        scat = max(float(err[i]), float(np.median(np.abs(cy - cont))) * 1.4826)
        snr = exc / scat
        if snr >= 3.0 and exc > 0.12 * cont:
            spikes.append({
                "wl_um": round(float(wls[i]), 3),
                "flux_ujy": round(float(flx[i]), 1),
                "cont_ujy": round(cont, 1),
                "snr_local": round(snr, 2),
                "z_if_Ha": round(float(wls[i]) / 0.6563 - 1.0, 3),
                "z_if_PaA": round(float(wls[i]) / 1.8751 - 1.0, 3) if wls[i] > 1.875 else None,
                "z_if_PAH33": round(float(wls[i]) / 3.290 - 1.0, 3) if wls[i] > 3.29 else None,
            })
    spikes.sort(key=lambda x: x["snr_local"], reverse=True)
    return spikes[:6]


def synthesize():
    ranked_list = json.loads((BASE / "step2_ranked.json").read_text())
    ranked = {r["designation"]: r for r in ranked_list}
    nw_lcs = json.loads((BASE / "neowise_lcs.json").read_text())
    vetted = {r["designation"]: r for r in json.loads((BASE / "step2b_vetted.json").read_text())}
    multiwav = json.loads((BASE / "step2c_multiwav.json").read_text())
    cal = json.loads((BASE / "spherex_control_cal.json").read_text())

    zp_by_field = {
        "NDF": (cal["ctrl_ndf_j180044"]["zp_offset_w1_mag"], cal["ctrl_ndf_j180044"]["zp_offset_w2_mag"]),
        "SDF": (cal["ctrl_sdf_j051339"]["zp_offset_w1_mag"], cal["ctrl_sdf_j051339"]["zp_offset_w2_mag"]),
    }

    records = []
    for slug, desig, short_name, role, z_lit, field in FINALIST_META:
        spx_path = BASE / "spherex" / f"{slug}.json"
        if not spx_path.exists():
            print(f"WARNING: missing {spx_path}")
            continue
        spx = json.loads(spx_path.read_text())
        r = ranked[desig]
        nw = nw_lcs[desig]
        vet = vetted.get(desig, {})
        mw = multiwav.get(slug, {})
        zp1, zp2 = zp_by_field[field]

        # Build calibrated SPHEREx 90-day W1 and W2 points
        spx_w1_pts = []
        for ep in spx.get("light_curves", {}).get("D4_W1", []):
            if ep.get("vega_mag") is not None:
                spx_w1_pts.append({
                    "year": round(mjd_to_year(ep["mjd"]), 3),
                    "mjd": ep["mjd"],
                    "mag": round(ep["vega_mag"] + zp1, 4),
                    "err": round(math.hypot(ep["vega_err"] or 0.02, 0.02), 4),
                    "n": ep.get("n_exp", ep.get("n", 1)),
                })
        spx_w2_pts = []
        for ep in spx.get("light_curves", {}).get("D6_W2", []):
            if ep.get("vega_mag") is not None:
                spx_w2_pts.append({
                    "year": round(mjd_to_year(ep["mjd"]), 3),
                    "mjd": ep["mjd"],
                    "mag": round(ep["vega_mag"] + zp2, 4),
                    "err": round(math.hypot(ep["vega_err"] or 0.03, 0.03), 4),
                    "n": ep.get("n_exp", ep.get("n", 1)),
                })

        # Last 2 NEOWISE epochs (2024.0 - 2024.6)
        nw_valid_w1 = [e for e in nw if e.get("w1") is not None]
        nw_valid_w2 = [e for e in nw if e.get("w2") is not None]
        last_nw_w1 = float(np.median([e["w1"] for e in nw_valid_w1[-2:]]))
        last_nw_w2 = float(np.median([e["w2"] for e in nw_valid_w2[-2:]]))
        last_nw_col = last_nw_w1 - last_nw_w2

        spx_sum_w1 = spx.get("lc_summary", {}).get("D4_W1", {})
        spx_sum_w2 = spx.get("lc_summary", {}).get("D6_W2", {})
        spx_w1_mean = round(spx_sum_w1["mean_vega_raw"] + zp1, 4) if spx_sum_w1.get("mean_vega_raw") is not None else None
        spx_w2_mean = round(spx_sum_w2["mean_vega_raw"] + zp2, 4) if spx_sum_w2.get("mean_vega_raw") is not None else None
        spx_col_mean = round(spx_w1_mean - spx_w2_mean, 3) if (spx_w1_mean is not None and spx_w2_mean is not None) else None

        post_nw_dw1 = round(spx_w1_mean - last_nw_w1, 3) if spx_w1_mean is not None else None
        post_nw_dw2 = round(spx_w2_mean - last_nw_w2, 3) if spx_w2_mean is not None else None
        post_nw_dcol = round(spx_col_mean - last_nw_col, 3) if spx_col_mean is not None else None

        # Full 16-year range (AllWISE 2010 + NEOWISE + SPHEREx)
        all_w1_vals = [r["aw_w1"]] + [e["w1"] for e in nw_valid_w1] + [p["mag"] for p in spx_w1_pts]
        all_w2_vals = [r["aw_w2"]] + [e["w2"] for e in nw_valid_w2] + [p["mag"] for p in spx_w2_pts]
        full_16yr_dw1 = round(max(all_w1_vals) - min(all_w1_vals), 3)
        full_16yr_dw2 = round(max(all_w2_vals) - min(all_w2_vals), 3)

        # Trajectory classification
        trend_nw = r["w1_lc"]["late_minus_early"]
        intra_dw1 = spx_sum_w1.get("delta_mag_late_minus_early")
        intra_sig1 = spx_sum_w1.get("sig_change_2025_to_2026")
        if post_nw_dw1 is not None:
            if abs(post_nw_dw1) < 0.08 and (intra_dw1 is None or abs(intra_dw1) < 0.08):
                traj = "Plateaued at 2024 state"
            elif post_nw_dw1 <= -0.15:
                traj = "Post-2024 Rebound / Brightening" if trend_nw > 0.08 else "Continued Brightening / Outburst"
            elif post_nw_dw1 >= 0.15:
                traj = "Continued Turn-Off / Fading" if trend_nw > 0.08 else "Post-2024 Plunge / Decline"
            elif post_nw_dw1 < -0.08:
                traj = "Modest Post-2024 Brightening"
            else:
                traj = "Modest Post-2024 Fading"
        else:
            traj = "Unknown"

        # Physical dust temperature & luminosity
        sed = spx.get("sed_fits", {})
        tdust_obs = (sed.get("star_plus_dust") or {}).get("T_dust_K") or (sed.get("bb_ir") or {}).get("T_K")
        tdust_rest = round(tdust_obs * (1.0 + z_lit), 0) if (tdust_obs and z_lit) else None
        dl_cm = lum_dist_cm(z_lit)
        nuLnu_34 = None
        if dl_cm and spx_sum_w1.get("mean_ujy"):
            fnu_cgs = spx_sum_w1["mean_ujy"] * 1e-29  # 1 uJy = 1e-29 erg/s/cm2/Hz
            nu_obs = 2.99792458e14 / 3.4  # Hz
            nuLnu = 4.0 * math.pi * (dl_cm ** 2) * nu_obs * fnu_cgs
            nuLnu_34 = round(math.log10(nuLnu), 2) if nuLnu > 0 else None

        lines = measure_line_excess(spx.get("channels_all", []), z_lit)
        blind = find_blind_features(spx.get("channels_all", [])) if z_lit is None else []

        records.append({
            "slug": slug, "designation": desig, "short_name": short_name,
            "role": role, "field": field, "ra": r["ra"], "dec": r["dec"],
            "z_lit": z_lit,
            "simbad_id": r["simbad_id"], "simbad_otype": r["simbad_otype"],
            "uncatalogued_simbad_mq": vet.get("uncatalogued_simbad_and_milliquas", False),
            "ned_count": len([x for x in vet.get("ned", []) if "_error" not in x]),
            "aw_w1": r["aw_w1"], "aw_w2": r["aw_w2"], "aw_w1w2": r["aw_w1w2"],
            "nw_n_raw": r["n_raw_nw"],
            "nw_dW1": r["w1_lc"]["amp"], "nw_w1_sig": r["w1_lc"]["amp_sig"],
            "nw_dW2": r["w2_lc"]["amp"], "nw_w2_sig": r["w2_lc"]["amp_sig"],
            "nw_late_minus_early_w1": trend_nw,
            "nw_col_min": r["col_lc"]["min"], "nw_col_max": r["col_lc"]["max"],
            "nw_crossed_stern": r["col_lc"]["crossed_stern_0p8"],
            "last_2024_w1": round(last_nw_w1, 3),
            "last_2024_w2": round(last_nw_w2, 3),
            "last_2024_col": round(last_nw_col, 3),
            "spx_w1_cal": spx_w1_mean, "spx_w2_cal": spx_w2_mean, "spx_col_cal": spx_col_mean,
            "post_nw_dW1": post_nw_dw1, "post_nw_dW2": post_nw_dw2, "post_nw_dCol": post_nw_dcol,
            "spx_intra_dW1": intra_dw1, "spx_intra_sig1": intra_sig1,
            "spx_intra_dW2": spx_sum_w2.get("delta_mag_late_minus_early"),
            "spx_intra_sig2": spx_sum_w2.get("sig_change_2025_to_2026"),
            "spx_chi2r_w1": spx_sum_w1.get("chi2r_90d"),
            "spx_chi2r_w2": spx_sum_w2.get("chi2r_90d"),
            "full_16yr_dW1": full_16yr_dw1, "full_16yr_dW2": full_16yr_dw2,
            "trajectory": traj,
            "sed_fits": sed,
            "T_dust_obs_K": tdust_obs, "T_dust_rest_K": tdust_rest,
            "log_nuLnu_3p4": nuLnu_34,
            "band_evolution": spx.get("band_evolution", {}),
            "lines": lines, "blind_features": blind,
            "multiwav": mw,
            "nw_epochs": nw,
            "spx_w1_pts": spx_w1_pts, "spx_w2_pts": spx_w2_pts,
            "channels_all": spx.get("channels_all", []),
            "channels_early": spx.get("channels_early", []),
            "channels_late": spx.get("channels_late", []),
        })

    # Print rich summary table
    print("\n" + "=" * 125)
    print("MASTER 16-YEAR POST-NEOWISE + SPHEREx SYNTHESIS TABLE")
    print("=" * 125)
    for rec in records:
        print(
            f"{rec['slug']:12s} | {rec['short_name']:17s} z={str(rec['z_lit']):6s} | "
            f"NW dW1={rec['nw_dW1']:.2f} dW2={rec['nw_dW2']:.2f} | "
            f"2024 W1={rec['last_2024_w1']:.2f} -> SPX={rec['spx_w1_cal']} (d={rec['post_nw_dW1']:+.2f}) | "
            f"25->26={rec['spx_intra_dW1']}({rec['spx_intra_sig1']}s) | "
            f"16yr dW1={rec['full_16yr_dW1']:.2f} dW2={rec['full_16yr_dW2']:.2f} | "
            f"Td={rec['T_dust_obs_K']}K (rest={rec['T_dust_rest_K']}K) | {rec['trajectory']}"
        )
        if rec["lines"]:
            lstr = ", ".join(f"{k}({v['wl_obs_um']}um):{v['snr']:+.1f}s" for k, v in rec["lines"].items())
            print(f"    Lines: {lstr}")
        if rec["blind_features"]:
            bstr = ", ".join(f"{b['wl_um']}um({b['snr_local']:.1f}s)" for b in rec["blind_features"][:4])
            print(f"    Blind spikes (z=None): {bstr}")

    # Save compact synthesis (without bulky per-channel duplicates for easy reading)
    compact = [{k: v for k, v in rec.items() if k not in ("nw_epochs", "channels_all", "channels_early", "channels_late")} for rec in records]
    (BASE / "step4_master_synthesis.json").write_text(json.dumps(compact, indent=2))
    print(f"\nSaved {BASE / 'step4_master_synthesis.json'}")
    return records, ranked_list, cal


# ---------------- PILLOW PUBLICATION-GRADE FIGURES ----------------

def draw_fig1_lightcurves(records, cal):
    """4x3 grid: 10 Gold-Standard targets + 2 quiet controls, 2010 -> 2026 stitched W1 & W2."""
    W, H = 2400, 1720
    img = Image.new("RGB", (W, H), (252, 252, 253))
    d = ImageDraw.Draw(img)
    f_title = load_font(30, bold=True)
    f_sub = load_font(18)
    f_pt = load_font(17, bold=True)
    f_sm = load_font(14)
    f_xs = load_font(12)

    d.text((40, 22), "16-Year Mid-Infrared Light Curves (2010-2026): Bridging the Post-NEOWISE Gap with SPHEREx", fill=(18, 22, 32), font=f_title)
    d.text((40, 62), "AllWISE (2010, open diamond) + NEOWISE-R 90-day bins (2014-2024, circles) + Control-Calibrated SPHEREx D4/D6 (2025-2026, filled squares). Blue = W1 (3.4 um), Vermilion = W2 (4.6 um).", fill=(75, 82, 95), font=f_sub)

    # Load 2 controls as panels 11 and 12
    ctrl_panels = []
    for cslug, cname, cfield in [
        ("ctrl_ndf_j180044", "NDF Control J1800+6617", "NDF"),
        ("ctrl_sdf_j051339", "SDF Control J0513-6045", "SDF"),
    ]:
        cp = BASE / "spherex" / f"{cslug}.json"
        if cp.exists():
            cd = json.loads(cp.read_text())
            cc = cal[cslug]
            zp1, zp2 = cc["zp_offset_w1_mag"], cc["zp_offset_w2_mag"]
            w1p = [{"year": round(mjd_to_year(e["mjd"]), 3), "mag": e["vega_mag"] + zp1, "err": e["vega_err"] or 0.02}
                   for e in cd["light_curves"].get("D4_W1", []) if e.get("vega_mag") is not None]
            w2p = [{"year": round(mjd_to_year(e["mjd"]), 3), "mag": e["vega_mag"] + zp2, "err": e["vega_err"] or 0.03}
                   for e in cd["light_curves"].get("D6_W2", []) if e.get("vega_mag") is not None]
            ctrl_panels.append({
                "is_ctrl": True, "short_name": cname, "role": f"Non-Var Control ({cfield})",
                "z_lit": None, "aw_w1": cc["aw1"], "aw_w2": cc["aw2"],
                "nw_epochs": [], "spx_w1_pts": w1p, "spx_w2_pts": w2p,
                "post_nw_dW1": cc["w1_2025_to_2026_mag"], "full_16yr_dW1": abs(cc["w1_2025_to_2026_mag"]),
                "trajectory": f"Flat ZP={zp1:+.3f}/{zp2:+.3f}",
            })

    panels = records[:10] + ctrl_panels[:2]
    cols, rows = 4, 3
    margin_l, margin_r, margin_t, margin_b = 42, 30, 105, 42
    gx, gy = 26, 30
    pw = (W - margin_l - margin_r - gx * (cols - 1)) // cols
    ph = (H - margin_t - margin_b - gy * (rows - 1)) // rows

    x_min, x_max = 2009.6, 2027.3
    c_w1 = (24, 98, 198)
    c_w2 = (212, 72, 38)
    c_gap = (240, 243, 249)

    for idx, rec in enumerate(panels):
        rr, cc = divmod(idx, cols)
        x0 = margin_l + cc * (pw + gx)
        y0 = margin_t + rr * (ph + gy)
        # Card background
        d.rectangle([x0, y0, x0 + pw, y0 + ph], fill=(255, 255, 255), outline=(210, 215, 224), width=1)

        # Plot region inside card
        pl, pr, pt, pb = x0 + 54, x0 + pw - 14, y0 + 50, y0 + ph - 36
        # Gather y range (inverted magnitudes: brighter at top!)
        ys = [rec["aw_w1"], rec["aw_w2"]]
        for e in rec.get("nw_epochs", []):
            if e.get("w1") is not None: ys.append(e["w1"])
            if e.get("w2") is not None: ys.append(e["w2"])
        for p in rec.get("spx_w1_pts", []): ys.append(p["mag"])
        for p in rec.get("spx_w2_pts", []): ys.append(p["mag"])
        ymin = min(ys) - 0.18
        ymax = max(ys) + 0.18
        if ymax - ymin < 0.7:
            mid = 0.5 * (ymin + ymax)
            ymin, ymax = mid - 0.35, mid + 0.35

        def tx(yr): return pl + (yr - x_min) / (x_max - x_min) * (pr - pl)
        def ty(mag): return pt + (mag - ymin) / (ymax - ymin) * (pb - pt)

        # Shaded post-NEOWISE gap (2024.58 -> 2025.31) & SPHEREx epoch (2025.31 -> 2026.80)
        d.rectangle([tx(2024.58), pt, tx(2025.31), pb], fill=(246, 238, 230))
        d.rectangle([tx(2025.31), pt, tx(2026.85), pb], fill=(235, 244, 252))

        # Grid lines
        for yr in (2010, 2014, 2018, 2022, 2026):
            xx = tx(yr)
            d.line([(xx, pt), (xx, pb)], fill=(236, 238, 242), width=1)
            d.text((xx - 14, pb + 5), str(yr), fill=(90, 95, 105), font=f_xs)
        for k in range(4):
            mv = ymin + k * (ymax - ymin) / 3.0
            yy = ty(mv)
            d.line([(pl, yy), (pr, yy)], fill=(236, 238, 242), width=1)
            d.text((x0 + 8, yy - 7), f"{mv:.1f}", fill=(90, 95, 105), font=f_xs)

        # Vertical line at NEOWISE end
        d.line([(tx(2024.58), pt), (tx(2024.58), pb)], fill=(175, 120, 90), width=1)
        d.rectangle([pl, pt, pr, pb], outline=(165, 172, 184), width=1)

        # Title & subtitle
        ztag = f" z={rec['z_lit']:.3f}" if rec.get("z_lit") else (" (Control)" if rec.get("is_ctrl") else " z=?")
        d.text((x0 + 10, y0 + 7), f"{rec['short_name']}{ztag}", fill=(18, 22, 32), font=f_pt)
        sub_txt = f"{rec['role']} | 24->26 dW1={rec['post_nw_dW1']:+.2f}" if rec.get("post_nw_dW1") is not None else rec["role"]
        d.text((x0 + 10, y0 + 28), sub_txt[:46], fill=(80, 88, 102), font=f_xs)

        # Draw AllWISE 2010 diamond
        for mag, col in [(rec["aw_w1"], c_w1), (rec["aw_w2"], c_w2)]:
            xx, yy = tx(2010.4), ty(mag)
            d.polygon([(xx, yy - 5), (xx + 5, yy), (xx, yy + 5), (xx - 5, yy)], outline=col, fill=(255, 255, 255))

        # Draw NEOWISE polyline + dots
        for key, col in [("w1", c_w1), ("w2", c_w2)]:
            pts = [(tx(e["year"]), ty(e[key])) for e in rec.get("nw_epochs", []) if e.get(key) is not None]
            if len(pts) >= 2:
                d.line(pts, fill=col, width=2)
            for xx, yy in pts:
                d.ellipse([xx - 2.5, yy - 2.5, xx + 2.5, yy + 2.5], fill=col)

        # Draw SPHEREx 2025-2026 calibrated points + error bars
        for plist, col in [(rec.get("spx_w1_pts", []), c_w1), (rec.get("spx_w2_pts", []), c_w2)]:
            spts = []
            for p in plist:
                xx, yy = tx(p["year"]), ty(p["mag"])
                ye = abs(ty(p["mag"] + p["err"]) - yy)
                d.line([(xx, yy - ye), (xx, yy + ye)], fill=col, width=2)
                d.rectangle([xx - 4, yy - 4, xx + 4, yy + 4], fill=col, outline=(255, 255, 255))
                spts.append((xx, yy))
            if len(spts) >= 2:
                d.line(spts, fill=col, width=2)

        # Badge in bottom-right of plot
        badge = f"dW1_16y={rec['full_16yr_dW1']:.2f}m"
        d.text((pr - 102, pb - 16), badge, fill=(45, 52, 65), font=f_xs)

    out_p = FIG_DIR / "fig1_16yr_lightcurves.png"
    img.save(out_p, dpi=(150, 150))
    print(f"Saved {out_p}")


def draw_fig2_seds(records):
    """5x2 grid: 102-channel (0.75-5.0 um) SPHEREx SEDs with Early 2025 vs Late 2026 & line markers."""
    W, H = 2400, 1950
    img = Image.new("RGB", (W, H), (252, 252, 253))
    d = ImageDraw.Draw(img)
    f_title = load_font(30, bold=True)
    f_sub = load_font(18)
    f_pt = load_font(18, bold=True)
    f_xs = load_font(12)

    d.text((40, 22), "SPHEREx 102-Channel (0.75-5.0 um) Epoch-Resolved Spectrophotometry of Gold-Standard Mid-IR Variables", fill=(18, 22, 32), font=f_title)
    d.text((40, 62), "Combined 2025-2026 spectrum (black), Early 2025 (cyan circles, MJD<61055), Late 2026 (magenta squares, MJD>=61055). Vertical dashed lines = rest-frame H-alpha, Pa-beta, Pa-alpha, 3.3um PAH, Br-alpha.", fill=(75, 82, 95), font=f_sub)

    cols, rows = 2, 5
    ml, mr, mt, mb = 44, 34, 105, 40
    gx, gy = 34, 24
    pw = (W - ml - mr - gx * (cols - 1)) // cols
    ph = (H - mt - mb - gy * (rows - 1)) // rows

    wl_min, wl_max = 0.72, 5.05

    for idx, rec in enumerate(records[:10]):
        rr, cc = divmod(idx, cols)
        x0 = ml + cc * (pw + gx)
        y0 = mt + rr * (ph + gy)
        d.rectangle([x0, y0, x0 + pw, y0 + ph], fill=(255, 255, 255), outline=(210, 215, 224), width=1)
        pl, pr, pt, pb = x0 + 68, x0 + pw - 18, y0 + 50, y0 + ph - 34

        ch_all = [c for c in rec.get("channels_all", []) if c["flux_ujy"] > 0 and c["flux_ujy"] / max(c["err_ujy"], 1) > 1.5]
        ch_e = [c for c in rec.get("channels_early", []) if c["flux_ujy"] > 0]
        ch_l = [c for c in rec.get("channels_late", []) if c["flux_ujy"] > 0]
        if not ch_all:
            continue

        # Robust log-flux bounds
        lvals = [math.log10(c["flux_ujy"]) for c in ch_all]
        p5, p95 = float(np.percentile(lvals, 3)), float(np.percentile(lvals, 98))
        ly_min, ly_max = p5 - 0.25, p95 + 0.25
        if ly_max - ly_min < 0.7:
            m = 0.5 * (ly_min + ly_max)
            ly_min, ly_max = m - 0.35, m + 0.35

        def tx(w): return pl + (math.log10(w) - math.log10(wl_min)) / (math.log10(wl_max) - math.log10(wl_min)) * (pr - pl)
        def ty(f):
            lf = max(ly_min, min(ly_max, math.log10(max(f, 1e-3))))
            return pb - (lf - ly_min) / (ly_max - ly_min) * (pb - pt)

        # Grid
        for wtick in (0.8, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0):
            xx = tx(wtick)
            d.line([(xx, pt), (xx, pb)], fill=(238, 240, 244), width=1)
            d.text((xx - 10, pb + 5), f"{wtick:g}u", fill=(90, 95, 105), font=f_xs)
        for k in range(4):
            lv = ly_min + k * (ly_max - ly_min) / 3.0
            yy = pb - k * (pb - pt) / 3.0
            d.line([(pl, yy), (pr, yy)], fill=(238, 240, 244), width=1)
            d.text((x0 + 8, yy - 7), f"{10**lv:.0f}", fill=(90, 95, 105), font=f_xs)

        # Rest-frame line markers if z known
        if rec.get("z_lit"):
            for lname, l0 in REST_LINES:
                wobs = l0 * (1.0 + rec["z_lit"])
                if wl_min < wobs < wl_max:
                    xx = tx(wobs)
                    for yy in range(int(pt), int(pb), 8):
                        d.line([(xx, yy), (xx, min(yy + 4, pb))], fill=(215, 150, 95), width=1)
                    d.text((xx + 3, pt + 4), lname, fill=(175, 95, 35), font=f_xs)

        d.rectangle([pl, pt, pr, pb], outline=(165, 172, 184), width=1)

        # Early 2025 (cyan) & Late 2026 (magenta) points
        for c in ch_e:
            xx, yy = tx(c["wl_um"]), ty(c["flux_ujy"])
            d.ellipse([xx - 2.5, yy - 2.5, xx + 2.5, yy + 2.5], fill=(32, 165, 200))
        for c in ch_l:
            xx, yy = tx(c["wl_um"]), ty(c["flux_ujy"])
            d.rectangle([xx - 2.5, yy - 2.5, xx + 2.5, yy + 2.5], fill=(205, 52, 130))

        # Combined polyline + error bars
        ch_sorted = sorted(ch_all, key=lambda c: c["wl_um"])
        pts = [(tx(c["wl_um"]), ty(c["flux_ujy"])) for c in ch_sorted]
        if len(pts) >= 2:
            d.line(pts, fill=(24, 28, 38), width=2)
        for c in ch_sorted:
            xx, yy = tx(c["wl_um"]), ty(c["flux_ujy"])
            yhi = ty(c["flux_ujy"] + c["err_ujy"])
            ylo = ty(max(c["flux_ujy"] - c["err_ujy"], 1e-2))
            d.line([(xx, yhi), (xx, ylo)], fill=(90, 96, 108), width=1)

        # Header
        zstr = f"z={rec['z_lit']:.4f}" if rec.get("z_lit") else "z=unknown (uncatalogued)"
        td = rec.get("T_dust_rest_K") or rec.get("T_dust_obs_K")
        tlab = f"T_dust(rest)={td:.0f}K" if rec.get("T_dust_rest_K") else (f"T_obs={td:.0f}K" if td else "")
        pl_a = ((rec.get("sed_fits") or {}).get("powerlaw") or {}).get("alpha")
        d.text((x0 + 12, y0 + 7), f"{rec['short_name']}  ({rec['role']}, {zstr})", fill=(18, 22, 32), font=f_pt)
        sub = f"F_nu (uJy) | alpha={pl_a} | {tlab} | 2025->2026 D4={rec['spx_intra_dW1']}m ({rec['spx_intra_sig1']}s)"
        d.text((x0 + 12, y0 + 29), sub, fill=(80, 88, 102), font=f_xs)

    out_p = FIG_DIR / "fig2_spherex_102ch_seds.png"
    img.save(out_p, dpi=(150, 150))
    print(f"Saved {out_p}")


def draw_fig3_diagnostics(records, ranked_list, cal):
    """2-panel population discovery & post-NEOWISE trajectory diagram."""
    W, H = 2200, 1020
    img = Image.new("RGB", (W, H), (252, 252, 253))
    d = ImageDraw.Draw(img)
    f_title = load_font(28, bold=True)
    f_sub = load_font(17)
    f_pt = load_font(20, bold=True)
    f_sm = load_font(14)
    f_xs = load_font(13)

    d.text((40, 22), "Mid-IR Time-Domain Discovery Space & Post-NEOWISE (2024 -> 2026) Evolution", fill=(18, 22, 32), font=f_title)
    d.text((40, 58), "Left: 10.6-yr NEOWISE amplitude vs W1-W2 colour across all 89 NDF+SDF screened sources (39 quiet galaxies set 0.06 mag floor). Right: Post-NEOWISE jump measured by SPHEREx.", fill=(75, 82, 95), font=f_sub)

    rec_by_desig = {r["designation"]: r for r in records}

    # --- LEFT PANEL ---
    pl1, pr1, pt1, pb1 = 110, 1040, 145, 920
    d.rectangle([pl1, pt1, pr1, pb1], fill=(255, 255, 255), outline=(170, 176, 188), width=2)
    d.text((pl1, pt1 - 32), "A. 10.6-Year NEOWISE Variability vs Mid-IR Colour (N = 89)", fill=(22, 28, 40), font=f_pt)

    xmin1, xmax1 = -0.25, 1.55
    ymin1, ymax1 = 0.015, 3.6  # log scale for dW1!
    def tx1(c): return pl1 + (c - xmin1) / (xmax1 - xmin1) * (pr1 - pl1)
    def ty1(a): return pb1 - (math.log10(max(a, ymin1)) - math.log10(ymin1)) / (math.log10(ymax1) - math.log10(ymin1)) * (pb1 - pt1)

    # Stern AGN wedge region (W1-W2 > 0.8)
    d.rectangle([tx1(0.8), pt1 + 1, pr1 - 1, pb1 - 1], fill=(252, 246, 238))
    d.line([(tx1(0.8), pt1), (tx1(0.8), pb1)], fill=(205, 130, 55), width=2)
    d.text((tx1(0.82), pt1 + 10), "Stern+2012 AGN Wedge (W1-W2 > 0.8)", fill=(165, 95, 30), font=f_xs)

    # Quiet floor band
    d.rectangle([pl1 + 1, ty1(0.10), pr1 - 1, pb1 - 1], fill=(242, 246, 242))
    d.line([(pl1, ty1(0.062)), (pr1, ty1(0.062))], fill=(95, 145, 105), width=1)
    d.text((pl1 + 12, ty1(0.055)), "Quiet-galaxy baseline (N=39, median dW1 = 0.062 mag)", fill=(65, 110, 75), font=f_xs)

    for xt in (0.0, 0.4, 0.8, 1.2):
        xx = tx1(xt)
        d.line([(xx, pt1), (xx, pb1)], fill=(235, 238, 242), width=1)
        d.text((xx - 12, pb1 + 10), f"{xt:+.1f}", fill=(70, 75, 85), font=f_sm)
    for yt in (0.03, 0.06, 0.1, 0.2, 0.5, 1.0, 2.0, 3.0):
        yy = ty1(yt)
        d.line([(pl1, yy), (pr1, yy)], fill=(235, 238, 242), width=1)
        d.text((pl1 - 52, yy - 8), f"{yt:.2f}", fill=(70, 75, 85), font=f_sm)
    d.text((pl1 + 310, pb1 + 42), "Mean NEOWISE W1 - W2 Colour (Vega mag)", fill=(30, 36, 48), font=f_sm)
    d.text((22, pt1 + 340), "dW1 (mag)", fill=(30, 36, 48), font=f_sm)

    for r in ranked_list:
        cmean = 0.5 * (r["col_lc"]["min"] + r["col_lc"]["max"])
        amp = r["w1_lc"]["amp"]
        xx, yy = tx1(cmean), ty1(amp)
        if r["designation"] in rec_by_desig:
            continue
        col = (145, 156, 172) if amp >= 0.10 else (120, 165, 130)
        d.ellipse([xx - 5, yy - 5, xx + 5, yy + 5], fill=col, outline=(255, 255, 255))

    for rec in records:
        cmean = 0.5 * (rec["nw_col_min"] + rec["nw_col_max"])
        xx, yy = tx1(cmean), ty1(rec["nw_dW1"])
        fill = (212, 58, 42) if rec["uncatalogued_simbad_mq"] else (24, 98, 198)
        d.ellipse([xx - 8, yy - 8, xx + 8, yy + 8], fill=fill, outline=(18, 22, 32), width=2)
        d.text((xx + 11, yy - 8), rec["short_name"], fill=(20, 24, 34), font=f_xs)

    # Legend box
    d.rectangle([pl1 + 14, pt1 + 14, pl1 + 310, pt1 + 108], fill=(255, 255, 255), outline=(200, 206, 216))
    d.ellipse([pl1 + 26, pt1 + 26, pl1 + 40, pt1 + 40], fill=(24, 98, 198), outline=(18, 22, 32))
    d.text((pl1 + 50, pt1 + 25), "Gold-Standard (known AGN/Galaxy)", fill=(30, 35, 45), font=f_xs)
    d.ellipse([pl1 + 26, pt1 + 52, pl1 + 40, pt1 + 66], fill=(212, 58, 42), outline=(18, 22, 32))
    d.text((pl1 + 50, pt1 + 51), "Gold-Standard (Uncat. SIMBAD+MQ)", fill=(30, 35, 45), font=f_xs)
    d.ellipse([pl1 + 28, pt1 + 78, pl1 + 38, pt1 + 88], fill=(120, 165, 130))
    d.text((pl1 + 50, pt1 + 76), "Quiet Galaxy Controls (dW1 < 0.10m)", fill=(30, 35, 45), font=f_xs)

    # --- RIGHT PANEL ---
    pl2, pr2, pt2, pb2 = 1190, 2140, 145, 920
    d.rectangle([pl2, pt2, pr2, pb2], fill=(255, 255, 255), outline=(170, 176, 188), width=2)
    d.text((pl2, pt2 - 32), "B. Post-NEOWISE Jump (2024 -> 2026) vs 10-Yr Trend", fill=(22, 28, 40), font=f_pt)

    xs_all = [r["nw_late_minus_early_w1"] for r in records]
    ys_all = [r["post_nw_dW1"] for r in records if r["post_nw_dW1"] is not None]
    xmin2, xmax2 = min(-0.65, min(xs_all) - 0.15), max(1.0, max(xs_all) + 0.18)
    ymin2, ymax2 = min(-0.55, min(ys_all) - 0.15), max(0.65, max(ys_all) + 0.18)

    def tx2(v): return pl2 + (v - xmin2) / (xmax2 - xmin2) * (pr2 - pl2)
    def ty2(v): return pb2 - (v - ymin2) / (ymax2 - ymin2) * (pb2 - pt2)

    # Zero axes
    d.line([(tx2(0), pt2), (tx2(0), pb2)], fill=(150, 158, 172), width=2)
    d.line([(pl2, ty2(0)), (pr2, ty2(0))], fill=(150, 158, 172), width=2)

    # Quadrant labels
    d.text((pl2 + 12, pt2 + 10), "Brightened 2014-24, Faded Post-2024", fill=(125, 132, 145), font=f_xs)
    d.text((pr2 - 255, pt2 + 10), "Continued Turn-Off / Fading", fill=(165, 65, 55), font=f_xs)
    d.text((pl2 + 12, pb2 - 24), "Continued Brightening / Outburst", fill=(35, 115, 65), font=f_xs)
    d.text((pr2 - 240, pb2 - 24), "Faded 2014-24, Rebounded 2025-26", fill=(35, 95, 165), font=f_xs)

    for xt in (-0.5, -0.25, 0.0, 0.25, 0.5, 0.75):
        if xmin2 < xt < xmax2:
            xx = tx2(xt)
            d.line([(xx, pt2), (xx, pb2)], fill=(238, 240, 244), width=1)
            d.text((xx - 16, pb2 + 10), f"{xt:+.2f}", fill=(70, 75, 85), font=f_sm)
    for yt in (-0.6, -0.4, -0.2, 0.0, 0.2, 0.4, 0.6):
        if ymin2 < yt < ymax2:
            yy = ty2(yt)
            d.line([(pl2, yy), (pr2, yy)], fill=(238, 240, 244), width=1)
            d.text((pl2 - 54, yy - 8), f"{yt:+.2f}", fill=(70, 75, 85), font=f_sm)

    d.text((pl2 + 210, pb2 + 42), "NEOWISE 2014->2024 Trend: W1(late) - W1(early)  (+ = faded)", fill=(30, 36, 48), font=f_sm)
    d.text((pl2 - 110, pt2 + 340), "SPX-NW", fill=(30, 36, 48), font=f_sm)

    # Controls near (0, 0)
    for cslug, clab in [("ctrl_ndf_j180044", "NDF Ctrl"), ("ctrl_sdf_j051339", "SDF Ctrl")]:
        xx, yy = tx2(0.0), ty2(cal[cslug]["w1_2025_to_2026_mag"])
        d.rectangle([xx - 7, yy - 7, xx + 7, yy + 7], fill=(60, 150, 90), outline=(18, 22, 32), width=2)
    d.text((tx2(0.0) + 10, ty2(0.02) + 8), "NDF & SDF Controls", fill=(50, 125, 75), font=f_xs)

    for rec in records:
        if rec["post_nw_dW1"] is None:
            continue
        xx, yy = tx2(rec["nw_late_minus_early_w1"]), ty2(rec["post_nw_dW1"])
        fill = (212, 58, 42) if rec["uncatalogued_simbad_mq"] else (24, 98, 198)
        d.ellipse([xx - 8, yy - 8, xx + 8, yy + 8], fill=fill, outline=(18, 22, 32), width=2)
        d.text((xx + 11, yy - 8), f"{rec['short_name']} ({rec['post_nw_dW1']:+.2f})", fill=(20, 24, 34), font=f_xs)

    out_p = FIG_DIR / "fig3_gap_discovery_summary.png"
    img.save(out_p, dpi=(150, 150))
    print(f"Saved {out_p}")


if __name__ == "__main__":
    records, ranked_list, cal = synthesize()
    if records:
        draw_fig1_lightcurves(records, cal)
        draw_fig2_seds(records)
        draw_fig3_diagnostics(records, ranked_list, cal)
