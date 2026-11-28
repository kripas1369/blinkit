#!/usr/bin/env python3
"""
Step 4c: Polish fig3 (non-overlapping labels + aperture-bias note) and build
fig4_hero_discoveries.png — 4x2 showcase pairing 16-year light curves with
102-channel SPHEREx spectra for our top 4 discoveries.
"""
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
FIG_DIR = BASE / "figures"

import sys
sys.path.insert(0, str(BASE))
from step4_synthesize_and_plot import load_font, REST_LINES, synthesize


def draw_fig3_clean(records, ranked_list, cal, ap_audit):
    W, H = 2200, 1040
    img = Image.new("RGB", (W, H), (252, 252, 253))
    d = ImageDraw.Draw(img)
    f_title = load_font(28, bold=True)
    f_sub = load_font(16)
    f_pt = load_font(20, bold=True)
    f_sm = load_font(14)
    f_xs = load_font(13)

    d.text((40, 22), "Mid-IR Time-Domain Discovery Space & Post-NEOWISE (2024 -> 2026) Evolution", fill=(18, 22, 32), font=f_title)
    d.text((40, 58), "Left: 10.6-yr NEOWISE amplitude vs W1-W2 colour across all 89 NDF+SDF screened sources (39 quiet galaxies set 0.062 mag floor). Right: Post-NEOWISE evolution (SPHEREx - 2024 NEOWISE; open rings = partially resolved host aperture bias audited via AllWISE ap3-psf).", fill=(75, 82, 95), font=f_sub)

    rec_by_desig = {r["designation"]: r for r in records}

    # --- LEFT PANEL ---
    pl1, pr1, pt1, pb1 = 110, 1040, 145, 935
    d.rectangle([pl1, pt1, pr1, pb1], fill=(255, 255, 255), outline=(170, 176, 188), width=2)
    d.text((pl1, pt1 - 32), "A. 10.6-Year NEOWISE Variability vs Mid-IR Colour (N = 89)", fill=(22, 28, 40), font=f_pt)

    xmin1, xmax1 = -0.25, 1.55
    ymin1, ymax1 = 0.015, 3.6
    def tx1(c): return pl1 + (c - xmin1) / (xmax1 - xmin1) * (pr1 - pl1)
    def ty1(a): return pb1 - (math.log10(max(a, ymin1)) - math.log10(ymin1)) / (math.log10(ymax1) - math.log10(ymin1)) * (pb1 - pt1)

    d.rectangle([tx1(0.8), pt1 + 1, pr1 - 1, pb1 - 1], fill=(252, 246, 238))
    d.line([(tx1(0.8), pt1), (tx1(0.8), pb1)], fill=(205, 130, 55), width=2)
    d.text((tx1(0.82), pt1 + 10), "Stern+2012 AGN Wedge (W1-W2 > 0.8)", fill=(165, 95, 30), font=f_xs)

    d.rectangle([pl1 + 1, ty1(0.10), pr1 - 1, pb1 - 1], fill=(242, 246, 242))
    d.line([(pl1, ty1(0.062)), (pr1, ty1(0.062))], fill=(95, 145, 105), width=1)
    d.text((pl1 + 12, ty1(0.054)), "Quiet-galaxy baseline (N=39, median dW1 = 0.062 mag)", fill=(65, 110, 75), font=f_xs)

    for xt in (0.0, 0.4, 0.8, 1.2):
        xx = tx1(xt)
        d.line([(xx, pt1), (xx, pb1)], fill=(235, 238, 242), width=1)
        d.text((xx - 12, pb1 + 10), f"{xt:+.1f}", fill=(70, 75, 85), font=f_sm)
    for yt in (0.03, 0.06, 0.1, 0.2, 0.5, 1.0, 2.0, 3.0):
        yy = ty1(yt)
        d.line([(pl1, yy), (pr1, yy)], fill=(235, 238, 242), width=1)
        d.text((pl1 - 52, yy - 8), f"{yt:.2f}", fill=(70, 75, 85), font=f_sm)
    d.text((pl1 + 310, pb1 + 42), "Mean NEOWISE W1 - W2 Colour (Vega mag)", fill=(30, 36, 48), font=f_sm)
    d.text((22, pt1 + 350), "dW1 (mag)", fill=(30, 36, 48), font=f_sm)

    for r in ranked_list:
        cmean = 0.5 * (r["col_lc"]["min"] + r["col_lc"]["max"])
        amp = r["w1_lc"]["amp"]
        xx, yy = tx1(cmean), ty1(amp)
        if r["designation"] in rec_by_desig:
            continue
        col = (145, 156, 172) if amp >= 0.10 else (120, 165, 130)
        d.ellipse([xx - 5, yy - 5, xx + 5, yy + 5], fill=col, outline=(255, 255, 255))

    # Custom clean label offsets for Panel A
    off_a = {
        "ndf_j174727": (-10, -24),
        "ndf_j175824": (12, -8),
        "ndf_j175723": (-108, -8),
        "ndf_j180328": (12, -6),
        "sdf_j050754": (12, -8),
        "sdf_j051330": (12, -10),
        "ndf_j175905": (12, 4),
        "ndf_j174829": (12, -8),
        "ndf_j175445": (-128, -8),
        "sdf_j051659": (12, -8),
    }
    for rec in records:
        cmean = 0.5 * (rec["nw_col_min"] + rec["nw_col_max"])
        xx, yy = tx1(cmean), ty1(rec["nw_dW1"])
        fill = (212, 58, 42) if rec["uncatalogued_simbad_mq"] else (24, 98, 198)
        d.ellipse([xx - 8, yy - 8, xx + 8, yy + 8], fill=fill, outline=(18, 22, 32), width=2)
        dx, dy = off_a.get(rec["slug"], (11, -8))
        d.text((xx + dx, yy + dy), rec["short_name"], fill=(20, 24, 34), font=f_xs)

    d.rectangle([pl1 + 14, pt1 + 14, pl1 + 315, pt1 + 108], fill=(255, 255, 255), outline=(200, 206, 216))
    d.ellipse([pl1 + 26, pt1 + 26, pl1 + 40, pt1 + 40], fill=(24, 98, 198), outline=(18, 22, 32))
    d.text((pl1 + 50, pt1 + 25), "Gold-Standard (known AGN/Galaxy)", fill=(30, 35, 45), font=f_xs)
    d.ellipse([pl1 + 26, pt1 + 52, pl1 + 40, pt1 + 66], fill=(212, 58, 42), outline=(18, 22, 32))
    d.text((pl1 + 50, pt1 + 51), "Gold-Standard (Uncat. SIMBAD+MQ)", fill=(30, 35, 45), font=f_xs)
    d.ellipse([pl1 + 28, pt1 + 78, pl1 + 38, pt1 + 88], fill=(120, 165, 130))
    d.text((pl1 + 50, pt1 + 76), "Quiet Galaxy Controls (dW1 < 0.10m)", fill=(30, 35, 45), font=f_xs)

    # --- RIGHT PANEL (Aperture-audited post-NEOWISE jump vs 10-yr trend) ---
    pl2, pr2, pt2, pb2 = 1190, 2140, 145, 935
    d.rectangle([pl2, pt2, pr2, pb2], fill=(255, 255, 255), outline=(170, 176, 188), width=2)
    d.text((pl2, pt2 - 32), "B. Post-NEOWISE Jump (2024 -> 2026) vs 10-Yr Trend", fill=(22, 28, 40), font=f_pt)

    xmin2, xmax2 = -0.62, 1.02
    ymin2, ymax2 = -0.50, 0.50
    def tx2(v): return pl2 + (v - xmin2) / (xmax2 - xmin2) * (pr2 - pl2)
    def ty2(v): return pb2 - (v - ymin2) / (ymax2 - ymin2) * (pb2 - pt2)

    d.line([(tx2(0), pt2), (tx2(0), pb2)], fill=(150, 158, 172), width=2)
    d.line([(pl2, ty2(0)), (pr2, ty2(0))], fill=(150, 158, 172), width=2)

    d.text((pl2 + 12, pt2 + 10), "Brightened 2014-24, Faded Post-2024", fill=(125, 132, 145), font=f_xs)
    d.text((pr2 - 235, pt2 + 10), "Continued Turn-Off / Fading", fill=(165, 65, 55), font=f_xs)
    d.text((pl2 + 12, pb2 - 24), "Continued Brightening / Outburst", fill=(35, 115, 65), font=f_xs)
    d.text((pr2 - 250, pb2 - 24), "Faded 2014-24, Rebounded 2025-26", fill=(35, 95, 165), font=f_xs)

    for xt in (-0.5, -0.25, 0.0, 0.25, 0.5, 0.75):
        xx = tx2(xt)
        d.line([(xx, pt2), (xx, pb2)], fill=(238, 240, 244), width=1)
        d.text((xx - 16, pb2 + 10), f"{xt:+.2f}", fill=(70, 75, 85), font=f_sm)
    for yt in (-0.4, -0.2, 0.0, 0.2, 0.4):
        yy = ty2(yt)
        d.line([(pl2, yy), (pr2, yy)], fill=(238, 240, 244), width=1)
        d.text((pl2 - 54, yy - 8), f"{yt:+.2f}", fill=(70, 75, 85), font=f_sm)

    d.text((pl2 + 210, pb2 + 42), "NEOWISE 2014->2024 Trend: W1(late) - W1(early)  (+ = faded)", fill=(30, 36, 48), font=f_sm)
    d.text((pl2 - 115, pt2 + 345), "SPX-NW", fill=(30, 36, 48), font=f_sm)

    for cslug in ("ctrl_ndf_j180044", "ctrl_sdf_j051339"):
        xx, yy = tx2(0.0), ty2(cal[cslug]["w1_2025_to_2026_mag"])
        d.rectangle([xx - 7, yy - 7, xx + 7, yy + 7], fill=(60, 150, 90), outline=(18, 22, 32), width=2)
    d.text((tx2(0.0) + 12, ty2(0.02) + 6), "NDF & SDF Controls", fill=(50, 125, 75), font=f_xs)

    off_b = {
        "ndf_j174727": (-185, -24),
        "ndf_j180328": (12, -8),
        "ndf_j175824": (-185, -18),
        "ndf_j175723": (12, -10),
        "sdf_j050754": (12, -6),
        "ndf_j175445": (-185, 10),
        "ndf_j174829": (12, -8),
        "ndf_j175905": (-185, -8),
        "sdf_j051330": (-165, 10),
        "sdf_j051659": (12, -8),
    }
    for rec in records:
        if rec["post_nw_dW1"] is None:
            continue
        ap = ap_audit.get(rec["slug"], {})
        is_ext_host = (ap.get("ap3_minus_psf_w1", 0.0) < -0.10)
        # Plot aperture-corrected value for extended-host galaxies, raw control-ZP for point sources
        yval = ap["ap_corr_post_nw_dW1"] if is_ext_host else rec["post_nw_dW1"]
        xx, yy = tx2(rec["nw_late_minus_early_w1"]), ty2(yval)
        fill = (212, 58, 42) if rec["uncatalogued_simbad_mq"] else (24, 98, 198)
        if is_ext_host:
            d.ellipse([xx - 9, yy - 9, xx + 9, yy + 9], fill=(255, 255, 255), outline=fill, width=3)
        else:
            d.ellipse([xx - 8, yy - 8, xx + 8, yy + 8], fill=fill, outline=(18, 22, 32), width=2)
        dx, dy = off_b.get(rec["slug"], (11, -8))
        tag = f"{rec['short_name']} ({yval:+.2f}m{'*' if is_ext_host else ''})"
        d.text((xx + dx, yy + dy), tag, fill=(20, 24, 34), font=f_xs)

    d.text((pl2 + 12, pb2 - 46), "*Open ring = extended-host aperture-corrected (AllWISE ap3-psf subtracted)", fill=(95, 102, 114), font=f_xs)

    out_p = FIG_DIR / "fig3_gap_discovery_summary.png"
    img.save(out_p, dpi=(150, 150))
    print(f"Saved polished {out_p}")


def draw_fig4_hero(records, ap_audit):
    """4x2 Showcase Figure: Left = 16-year stitched LC, Right = 102-ch SPHEREx SED with annotations."""
    picks = [
        ("ndf_j174727", "1. RX J1747.4+6626 (z=0.1416) — Changing-Look AGN Caught Re-Igniting (+6.2s D4, -0.45m in 2026!)"),
        ("ndf_j180328", "2. QSO B1803+6737 (z=0.1360) — Twin-Redshift Turn-On Benchmark (+15.3s PaA, +10.9s PaB, +5.0s BrA)"),
        ("ndf_j175445", "3. 2MASX J17544579 (z=0.0873) — Normal-Galaxy Dust Echo: 2022 Peak (+0.55m W2) -> 2026 Host Quiescence"),
        ("sdf_j051330", "4. Gaia 4761304678 (SDF, z=0.340) — Rising Southern-Pole AGN with +17.5s H-alpha & +3.3s 3.3um PAH"),
    ]
    rec_map = {r["slug"]: r for r in records}

    W, H = 2400, 1880
    img = Image.new("RGB", (W, H), (252, 252, 253))
    d = ImageDraw.Draw(img)
    f_title = load_font(30, bold=True)
    f_sub = load_font(17)
    f_row = load_font(20, bold=True)
    f_sm = load_font(14)
    f_xs = load_font(13)

    d.text((40, 22), "Showcase Discoveries: Bridging the Post-NEOWISE Gap with SPHEREx 102-Channel Spectrophotometry", fill=(18, 22, 32), font=f_title)
    d.text((40, 62), "Left: 16-year mid-IR light curves (AllWISE 2010 + NEOWISE 2014-2024 + SPHEREx 2025-2026; Blue=W1, Red=W2). Right: SPHEREx 0.75-5.0 um spectra (Early 2025 cyan, Late 2026 magenta).", fill=(75, 82, 95), font=f_sub)

    c_w1, c_w2 = (24, 98, 198), (212, 72, 38)
    mt, mb = 110, 32
    row_h = (H - mt - mb - 3 * 22) // 4

    for idx, (slug, header) in enumerate(picks):
        rec = rec_map[slug]
        y0 = mt + idx * (row_h + 22)
        d.rectangle([38, y0, W - 38, y0 + row_h], fill=(255, 255, 255), outline=(206, 212, 222), width=1)
        d.text((54, y0 + 10), header, fill=(18, 22, 32), font=f_row)

        # LEFT SUBPLOT: 16-year LC
        pl, pr, pt, pb = 102, 1080, y0 + 48, y0 + row_h - 36
        ys = [rec["aw_w1"], rec["aw_w2"]] + [e["w1"] for e in rec["nw_epochs"] if e.get("w1")] + [e["w2"] for e in rec["nw_epochs"] if e.get("w2")]
        ys += [p["mag"] for p in rec["spx_w1_pts"]] + [p["mag"] for p in rec["spx_w2_pts"]]
        ymin, ymax = min(ys) - 0.16, max(ys) + 0.16
        xmin, xmax = 2009.6, 2027.3
        def tx(yr): return pl + (yr - xmin) / (xmax - xmin) * (pr - pl)
        def ty(m): return pt + (m - ymin) / (ymax - ymin) * (pb - pt)

        d.rectangle([tx(2024.58), pt, tx(2025.31), pb], fill=(246, 238, 230))
        d.rectangle([tx(2025.31), pt, tx(2026.85), pb], fill=(235, 244, 252))
        for yr in (2010, 2012, 2014, 2016, 2018, 2020, 2022, 2024, 2026):
            xx = tx(yr)
            d.line([(xx, pt), (xx, pb)], fill=(238, 240, 244), width=1)
            d.text((xx - 14, pb + 6), str(yr), fill=(85, 90, 102), font=f_xs)
        for k in range(4):
            mv = ymin + k * (ymax - ymin) / 3.0
            yy = ty(mv)
            d.line([(pl, yy), (pr, yy)], fill=(238, 240, 244), width=1)
            d.text((52, yy - 8), f"{mv:.1f}", fill=(85, 90, 102), font=f_xs)
        d.line([(tx(2024.58), pt), (tx(2024.58), pb)], fill=(175, 115, 85), width=2)
        d.text((tx(2025.38), pt + 5), "SPHEREx", fill=(24, 88, 172), font=f_xs)
        d.rectangle([pl, pt, pr, pb], outline=(160, 168, 180), width=1)

        for mag, col in [(rec["aw_w1"], c_w1), (rec["aw_w2"], c_w2)]:
            xx, yy = tx(2010.4), ty(mag)
            d.polygon([(xx, yy - 6), (xx + 6, yy), (xx, yy + 6), (xx - 6, yy)], outline=col, fill=(255, 255, 255))
        for key, col in [("w1", c_w1), ("w2", c_w2)]:
            pts = [(tx(e["year"]), ty(e[key])) for e in rec["nw_epochs"] if e.get(key) is not None]
            if len(pts) >= 2:
                d.line(pts, fill=col, width=2)
            for xx, yy in pts:
                d.ellipse([xx - 3, yy - 3, xx + 3, yy + 3], fill=col)
        for plist, col in [(rec["spx_w1_pts"], c_w1), (rec["spx_w2_pts"], c_w2)]:
            spts = []
            for p in plist:
                xx, yy = tx(p["year"]), ty(p["mag"])
                ye = abs(ty(p["mag"] + p["err"]) - yy)
                d.line([(xx, yy - ye), (xx, yy + ye)], fill=col, width=2)
                d.rectangle([xx - 4.5, yy - 4.5, xx + 4.5, yy + 4.5], fill=col, outline=(255, 255, 255))
                spts.append((xx, yy))
            if len(spts) >= 2:
                d.line(spts, fill=col, width=2)

        # RIGHT SUBPLOT: 102-ch SPHEREx SED
        sl, sr, st, sb = 1175, W - 60, y0 + 48, y0 + row_h - 36
        ch_all = [c for c in rec["channels_all"] if c["flux_ujy"] > 0 and c["flux_ujy"] / max(c["err_ujy"], 1) > 1.5]
        lvals = [math.log10(c["flux_ujy"]) for c in ch_all]
        ly_min, ly_max = float(np.percentile(lvals, 2)) - 0.22, float(np.percentile(lvals, 99)) + 0.24
        wl_min, wl_max = 0.72, 5.05
        def sx(w): return sl + (math.log10(w) - math.log10(wl_min)) / (math.log10(wl_max) - math.log10(wl_min)) * (sr - sl)
        def sy(f): return sb - (max(ly_min, min(ly_max, math.log10(max(f, 1e-3)))) - ly_min) / (ly_max - ly_min) * (sb - st)

        for wt in (0.8, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0):
            xx = sx(wt)
            d.line([(xx, st), (xx, sb)], fill=(238, 240, 244), width=1)
            d.text((xx - 12, sb + 6), f"{wt:g} um", fill=(85, 90, 102), font=f_xs)
        for k in range(4):
            lv = ly_min + k * (ly_max - ly_min) / 3.0
            yy = sb - k * (sb - st) / 3.0
            d.line([(sl, yy), (sr, yy)], fill=(238, 240, 244), width=1)
            d.text((sl - 62, yy - 8), f"{10**lv:.0f}", fill=(85, 90, 102), font=f_xs)

        if rec["z_lit"]:
            for lname, l0 in REST_LINES:
                wobs = l0 * (1.0 + rec["z_lit"])
                if wl_min < wobs < wl_max:
                    xx = sx(wobs)
                    for yy in range(int(st), int(sb), 8):
                        d.line([(xx, yy), (xx, min(yy + 4, sb))], fill=(215, 138, 72), width=1)
                    linfo = rec["lines"].get(lname, {})
                    snr_s = f" ({linfo['snr']:+.1f}s)" if linfo else ""
                    d.text((xx + 4, st + 6), f"{lname}{snr_s}", fill=(168, 82, 22), font=f_xs)

        d.rectangle([sl, st, sr, sb], outline=(160, 168, 180), width=1)
        for c in rec["channels_early"]:
            if c["flux_ujy"] > 0:
                xx, yy = sx(c["wl_um"]), sy(c["flux_ujy"])
                d.ellipse([xx - 3, yy - 3, xx + 3, yy + 3], fill=(28, 165, 200))
        for c in rec["channels_late"]:
            if c["flux_ujy"] > 0:
                xx, yy = sx(c["wl_um"]), sy(c["flux_ujy"])
                d.rectangle([xx - 3, yy - 3, xx + 3, yy + 3], fill=(208, 48, 128))
        ch_s = sorted(ch_all, key=lambda c: c["wl_um"])
        pts = [(sx(c["wl_um"]), sy(c["flux_ujy"])) for c in ch_s]
        if len(pts) >= 2:
            d.line(pts, fill=(22, 26, 36), width=2)
        for c in ch_s:
            xx, yy = sx(c["wl_um"]), sy(c["flux_ujy"])
            d.line([(xx, sy(c["flux_ujy"] + c["err_ujy"])), (xx, sy(max(c["flux_ujy"] - c["err_ujy"], 1e-2)))], fill=(90, 96, 108), width=1)

        d.text((sl + 10, sb - 20), f"F_nu (uJy) | T_dust(rest)={rec['T_dust_rest_K']:.0f}K | 2025->2026 D4={rec['spx_intra_dW1']}m ({rec['spx_intra_sig1']}s)", fill=(45, 52, 65), font=f_xs)

    out_p = FIG_DIR / "fig4_hero_discoveries.png"
    img.save(out_p, dpi=(150, 150))
    print(f"Saved {out_p}")


if __name__ == "__main__":
    records, ranked_list, cal = synthesize()
    ap_audit = json.loads((BASE / "step4b_aperture_audit.json").read_text())
    draw_fig3_clean(records, ranked_list, cal, ap_audit)
    draw_fig4_hero(records, ap_audit)
