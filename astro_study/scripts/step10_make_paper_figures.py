#!/usr/bin/env python3
"""
Step 10: Generate Publication-Grade (ApJ / MNRAS White-Background) Figures
         and Master Paper Data Tables from all verified Steps 1-9c outputs.

Produces:
  - figures/fig5_clagn_multimission_lcs_and_iccf.png  (2400x1600)
  - figures/fig6_differential_validation_and_physics.png (2400x1600)
  - figures/fig7_blind_rld_discovery_j175556.png (2400x1600)
  - step10_paper_master_table.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
FIG_DIR = OUT_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)


def get_font(size: int, bold: bool = False):
    candidates = [
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial.ttf",
        "/System/Library/Fonts/SFNS.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            try:
                idx = 1 if (p.endswith(".ttc") and bold) else 0
                return ImageFont.truetype(p, size=size, index=idx)
            except Exception:
                try:
                    return ImageFont.truetype(p, size=size)
                except Exception:
                    pass
    return ImageFont.load_default()


F_TITLE = get_font(34, bold=True)
F_SUB = get_font(22, bold=False)
F_PTITLE = get_font(25, bold=True)
F_LABEL = get_font(20, bold=True)
F_TICK = get_font(17, bold=False)
F_LEG = get_font(17, bold=False)
F_LEG_B = get_font(18, bold=True)
F_ANN = get_font(17, bold=True)

# Clean journal colorblind-safe palette (white paper background)
BG = (255, 255, 255)
PANEL_BG = (252, 253, 255)
GRID = (226, 232, 240)
AXIS = (30, 41, 59)
TXT = (15, 23, 42)
MUTED = (71, 85, 105)

C_BLUE = (29, 78, 216)       # ZTF g / W1
C_TEAL = (13, 148, 136)      # ZTF r
C_ORANGE = (217, 119, 6)     # NEOWISE W1 / D4
C_RED = (220, 38, 38)        # NEOWISE W2 / D6 / highlight
C_PURPLE = (124, 58, 237)    # SPHEREx highlight
C_GREEN = (22, 163, 74)      # Control / stars / positive
C_GRAY = (100, 116, 139)


class PlotBox:
    def __init__(self, draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int],
                 xmin: float, xmax: float, ymin: float, ymax: float, invert_y: bool = False):
        self.draw = draw
        self.x0, self.y0, self.x1, self.y1 = box
        self.xmin, self.xmax = xmin, xmax
        self.ymin, self.ymax = ymin, ymax
        self.invert_y = invert_y

    def px(self, x: float) -> float:
        return self.x0 + (x - self.xmin) / (self.xmax - self.xmin) * (self.x1 - self.x0)

    def py(self, y: float) -> float:
        frac = (y - self.ymin) / (self.ymax - self.ymin)
        if self.invert_y:
            return self.y0 + frac * (self.y1 - self.y0)
        return self.y1 - frac * (self.y1 - self.y0)

    def frame(self, xticks, yticks, xlabel="", ylabel="", title="", xfmt="{:.0f}", yfmt="{:.1f}",
              y_right_ticks=None, y_right_map=None, y_right_label="", y_right_color=C_BLUE, y_right_fmt="{:.1f}"):
        d = self.draw
        d.rectangle([self.x0, self.y0, self.x1, self.y1], fill=PANEL_BG, outline=AXIS, width=2)
        for xt in xticks:
            x = self.px(xt)
            if self.x0 <= x <= self.x1:
                d.line([(x, self.y0), (x, self.y1)], fill=GRID, width=1)
                d.line([(x, self.y1), (x, self.y1 + 7)], fill=AXIS, width=2)
                lbl = xfmt.format(xt)
                bb = d.textbbox((0, 0), lbl, font=F_TICK)
                d.text((x - (bb[2] - bb[0]) / 2, self.y1 + 10), lbl, fill=TXT, font=F_TICK)
        for yt in yticks:
            y = self.py(yt)
            if self.y0 <= y <= self.y1:
                d.line([(self.x0, y), (self.x1, y)], fill=GRID, width=1)
                d.line([(self.x0 - 7, y), (self.x0, y)], fill=AXIS, width=2)
                lbl = yfmt.format(yt)
                bb = d.textbbox((0, 0), lbl, font=F_TICK)
                d.text((self.x0 - 12 - (bb[2] - bb[0]), y - (bb[3] - bb[1]) / 2 - 2), lbl, fill=TXT, font=F_TICK)
        if y_right_ticks is not None and y_right_map is not None:
            for yt in y_right_ticks:
                y = self.py(y_right_map(yt))
                if self.y0 <= y <= self.y1:
                    d.line([(self.x1, y), (self.x1 + 7, y)], fill=y_right_color, width=2)
                    lbl = y_right_fmt.format(yt)
                    bb = d.textbbox((0, 0), lbl, font=F_TICK)
                    d.text((self.x1 + 11, y - (bb[3] - bb[1]) / 2 - 2), lbl, fill=y_right_color, font=F_TICK)

        if title:
            d.text((self.x0, self.y0 - 36), title, fill=TXT, font=F_PTITLE)
        if xlabel:
            bb = d.textbbox((0, 0), xlabel, font=F_LABEL)
            d.text(((self.x0 + self.x1) / 2 - (bb[2] - bb[0]) / 2, self.y1 + 40), xlabel, fill=TXT, font=F_LABEL)
        if ylabel:
            # Draw crisp vertical rotated y-label centered on left margin
            bb = d.textbbox((0, 0), ylabel, font=F_LABEL)
            tw, th = bb[2] - bb[0] + 8, bb[3] - bb[1] + 8
            txt_im = Image.new("RGBA", (tw, th), (255, 255, 255, 0))
            ImageDraw.Draw(txt_im).text((4, 2), ylabel, fill=AXIS, font=F_LABEL)
            rot = txt_im.rotate(90, expand=True)
            im_base = d._image
            im_base.paste(rot, (int(self.x0 - 76), int((self.y0 + self.y1) / 2 - rot.height / 2)), rot)
        if y_right_label and y_right_ticks is not None:
            bb = d.textbbox((0, 0), y_right_label, font=F_LABEL)
            tw, th = bb[2] - bb[0] + 8, bb[3] - bb[1] + 8
            txt_im = Image.new("RGBA", (tw, th), (255, 255, 255, 0))
            ImageDraw.Draw(txt_im).text((4, 2), y_right_label, fill=y_right_color, font=F_LABEL)
            rot = txt_im.rotate(270, expand=True)
            im_base = d._image
            im_base.paste(rot, (int(self.x1 + 56), int((self.y0 + self.y1) / 2 - rot.height / 2)), rot)

    def vline(self, x: float, color, width: int = 2, dashed: bool = True):
        px = self.px(x)
        if not (self.x0 <= px <= self.x1):
            return
        if not dashed:
            self.draw.line([(px, self.y0), (px, self.y1)], fill=color, width=width)
        else:
            y = self.y0
            while y < self.y1:
                self.draw.line([(px, y), (px, min(y + 10, self.y1))], fill=color, width=width)
                y += 18

    def hline(self, y: float, color, width: int = 2, dashed: bool = True):
        py = self.py(y)
        if not (self.y0 <= py <= self.y1):
            return
        if not dashed:
            self.draw.line([(self.x0, py), (self.x1, py)], fill=color, width=width)
        else:
            x = self.x0
            while x < self.x1:
                self.draw.line([(x, py), (min(x + 10, self.x1), py)], fill=color, width=width)
                x += 18

    def vshade(self, xlo: float, xhi: float, fill_rgb: tuple[int, int, int]):
        a = max(self.x0, self.px(xlo))
        b = min(self.x1, self.px(xhi))
        if b > a:
            self.draw.rectangle([a, self.y0 + 1, b, self.y1 - 1], fill=fill_rgb)

    def line(self, xs, ys, color, width: int = 3):
        pts = []
        for x, y in zip(xs, ys):
            if x is None or y is None or not (math.isfinite(x) and math.isfinite(y)):
                continue
            px, py = self.px(x), self.py(y)
            if self.x0 - 5 <= px <= self.x1 + 5 and self.y0 - 5 <= py <= self.y1 + 5:
                pts.append((px, py))
        if len(pts) >= 2:
            self.draw.line(pts, fill=color, width=width)

    def points(self, xs, ys, errs=None, color=C_BLUE, r: int = 5, outline=None, connect: bool = False, width: int = 2):
        pts = []
        for i, (x, y) in enumerate(zip(xs, ys)):
            if x is None or y is None or not (math.isfinite(x) and math.isfinite(y)):
                continue
            px, py = self.px(x), self.py(y)
            if not (self.x0 <= px <= self.x1 and self.y0 <= py <= self.y1):
                continue
            pts.append((px, py))
            if errs is not None and errs[i] is not None and math.isfinite(errs[i]) and errs[i] > 0:
                py_hi = max(self.y0, min(self.y1, self.py(y + errs[i])))
                py_lo = max(self.y0, min(self.y1, self.py(y - errs[i])))
                self.draw.line([(px, py_lo), (px, py_hi)], fill=color, width=2)
        if connect and len(pts) >= 2:
            self.draw.line(pts, fill=color, width=width)
        for px, py in pts:
            self.draw.ellipse([px - r, py - r, px + r, py + r], fill=color, outline=outline or (255, 255, 255), width=1)


def make_fig5(synth_map, neo, ztf, diff, iccf):
    """Fig 5: Multi-mission 16-year Optical + Mid-IR LCs & ICCF Dust Lags for RX J1747 & RX J17584."""
    W, H = 2400, 1520
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    d.text((60, 26), "Figure 5: Multi-Mission Changing-Look AGN Light Curves & Optical-to-Mid-IR Dust Reverberation Lags", fill=TXT, font=F_TITLE)
    d.text((60, 70), "AllWISE (2010) + NEOWISE-R (2014–2024) + ZTF Optical g/r (2018–2025.8) + 5-Star Differential SPHEREx D4/D6 (2025–2026.8)", fill=MUTED, font=F_SUB)

    configs = [
        {
            "slug": "ndf_j174727",
            "title_lc": "(a) RX J1747.4+6626 (z = 0.1420, Euclid QSO) — Turn-Off to Live 2025/2026 Re-Ignition",
            "title_cc": "(b) RX J1747 detrended ICCF: tau_rest = 106 (-44/+35) d",
            "row_y": (165, 745),
            "mir_lim": (12.1, 14.8),
            "ztf_off": -4.6,  # map ZTF g ~ 18.0..19.3 -> MIR axis ~ 13.4..14.7
            "ztf_ticks": [17.8, 18.2, 18.6, 19.0, 19.4],
            "pred_w1_obs": 148.2 * 1.142,  # Lyu+19 published normalization, total light (Step 15)
            "note": "ZTF g re-ignited -0.34 mag in 2024.94 -> SPHEREx D4 surged -0.21 mag (-10.9σ diff) in 2026!",
        },
        {
            "slug": "ndf_j175824",
            "title_lc": "(c) RX J17584+6531 (z = 0.3261) — 2.19-mag Optical + 1.15-mag Mid-IR Changing-Look Collapse",
            "title_cc": "(d) RX J17584 detrended ICCF: 144 (-38/+37) d vs Lyu+19 285 d",
            "row_y": (875, 1445),
            "mir_lim": (12.0, 15.2),
            "ztf_off": -5.6,  # map ZTF g ~ 18.3..20.6 -> MIR axis ~ 12.7..15.0
            "ztf_ticks": [18.2, 18.8, 19.4, 20.0, 20.6],
            "pred_w1_obs": 285.0 * 1.3261,  # Lyu+19 published normalization, total light (Step 15)
            "note": "Detrended W1 lag 144 d rest (FAP 0.001, marginal); W2 not significant (FAP 0.58). Undetrended 311 d was trend-driven.",
        },
    ]

    for cfg in configs:
        slug = cfg["slug"]
        rec = synth_map[slug]
        desig = rec["designation"]
        y0, y1 = cfg["row_y"]

        # LEFT PANEL: 16-year multi-mission light curve
        pb = PlotBox(d, (110, y0, 1420, y1), 2009.5, 2027.3, cfg["mir_lim"][0], cfg["mir_lim"][1], invert_y=True)
        pb.vshade(2024.6, 2027.3, (243, 238, 255))  # SPHEREx post-NEOWISE era shading
        pb.frame(
            xticks=[2010, 2012, 2014, 2016, 2018, 2020, 2022, 2024, 2026],
            yticks=np.arange(math.ceil(cfg["mir_lim"][0] * 2) / 2, cfg["mir_lim"][1] + 0.01, 0.5),
            xlabel="Observation Year (UTC)" if y0 > 500 else "",
            ylabel="W1 / W2 (Vega)",
            title=cfg["title_lc"],
            y_right_ticks=cfg["ztf_ticks"],
            y_right_map=lambda g, off=cfg["ztf_off"]: g + off,
            y_right_label="ZTF g (AB)",
            y_right_color=C_BLUE,
        )
        pb.vline(2024.58, C_PURPLE, width=2, dashed=True)
        d.text((pb.px(2024.68), y0 + 8), "SPHEREx Era", fill=C_PURPLE, font=F_ANN)

        # AllWISE 2010
        pb.points([2010.4], [rec["aw_w1"]], [0.03], color=C_ORANGE, r=7)
        pb.points([2010.4], [rec["aw_w2"]], [0.03], color=C_RED, r=7)

        # NEOWISE 2014-2024
        neps = neo[desig]
        pb.points([e["year"] for e in neps], [e["w1"] for e in neps], [e.get("ew1", 0.02) for e in neps], color=C_ORANGE, r=4, connect=True, width=2)
        pb.points([e["year"] for e in neps], [e["w2"] for e in neps], [e.get("ew2", 0.02) for e in neps], color=C_RED, r=4, connect=True, width=2)

        # Differential SPHEREx D4 & D6 (ZP-shifted by control star -0.042/-0.039)
        d_spx = diff["differential"][slug]["bands"]
        d4_eps = d_spx["D4_W1"]["epochs"]
        d6_eps = d_spx["D6_W2"]["epochs"]
        pb.points([e["year"] for e in d4_eps], [e["m_diff"] + 0.042 for e in d4_eps], [e["e_diff"] for e in d4_eps], color=(194, 65, 12), r=6, outline=TXT, connect=True, width=3)
        pb.points([e["year"] for e in d6_eps], [e["m_diff"] + 0.039 for e in d6_eps], [e["e_diff"] for e in d6_eps], color=(153, 27, 27), r=6, outline=TXT, connect=True, width=3)

        # ZTF g (mapped to right axis)
        z_eps = ztf[slug]["ztf"]["bands"]["zg"]["epochs"]
        pb.points([e["year"] for e in z_eps], [e["mag"] + cfg["ztf_off"] for e in z_eps], [e["err"] for e in z_eps], color=C_BLUE, r=4, connect=True, width=2)

        # Legend & annotation box inside panel
        d.rectangle([125, y1 - 74, 1405, y1 - 12], fill=(255, 255, 255), outline=GRID, width=1)
        d.text((138, y1 - 66), cfg["note"], fill=TXT, font=F_ANN)
        d.text((138, y1 - 38), "Orange: WISE/NEOWISE W1 + diff SPHEREx D4   |   Red: W2 + diff SPHEREx D6   |   Blue: ZTF Optical g (right axis)", fill=MUTED, font=F_LEG)

        # RIGHT PANEL: ICCF Optical -> W1 & W2 Dust Lag
        ic = iccf[slug]["iccf"]
        w1c = ic["W1"]["combined_neo_spherex"]
        w2c = ic["W2"]["combined_neo_spherex"]
        pb2 = PlotBox(d, (1640, y0, 2340, y1), -250.0, 850.0, -0.1, 1.05, invert_y=False)
        pb2.frame(
            xticks=[-200, 0, 200, 400, 600, 800],
            yticks=[0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
            xlabel="Observed-Frame Lag tau_obs (days, MIR lags Optical)" if y0 > 500 else "",
            ylabel="ICCF r(tau)",
            title=cfg["title_cc"],
        )
        pb2.vline(0.0, C_GRAY, width=1, dashed=True)
        pb2.vline(cfg["pred_w1_obs"], C_GREEN, width=2, dashed=True)
        pb2.line(w1c["iccf_lags"], w1c["iccf_r"], C_ORANGE, width=4)
        pb2.line(w2c["iccf_lags"], w2c["iccf_r"], C_RED, width=4)
        # Also plot BL Lac 7C 1757+6536 zero-lag control on top panel for contrast
        if slug == "ndf_j174727":
            bl = iccf["ndf_j175723"]["iccf"]["W1"]["combined_neo_spherex"]
            pb2.line(bl["iccf_lags"], bl["iccf_r"], (148, 163, 184), width=2)

        # Mark W1 & W2 centroid lags
        if w1c.get("tau_cent_med") is not None:
            pb2.vline(w1c["tau_cent_med"], C_ORANGE, width=2, dashed=False)
        if w2c.get("tau_cent_med") is not None:
            pb2.vline(w2c["tau_cent_med"], C_RED, width=2, dashed=False)

        # Box stats
        bx0, by0 = 1650, y1 - 148
        d.rectangle([bx0, by0, 2315, y1 - 12], fill=(255, 255, 255), outline=GRID, width=1)
        d.text((bx0 + 12, by0 + 8), f"W1 (3.4 um): tau_obs = {w1c['tau_cent_med']} (-{w1c['tau_cent_err_lo']}/+{w1c['tau_cent_err_hi']}) d | r_max = {w1c['r_max_nom']}", fill=C_ORANGE, font=F_ANN)
        d.text((bx0 + 12, by0 + 36), f"W2 (4.6 um): tau_obs = {w2c['tau_cent_med']} (-{w2c['tau_cent_err_lo']}/+{w2c['tau_cent_err_hi']}) d | r_max = {w2c['r_max_nom']}", fill=C_RED, font=F_ANN)
        d.text((bx0 + 12, by0 + 64), f"Rest-frame: tau_W1 = {w1c['tau_rest_days']} d ({w1c['r_dust_pc']} pc) | tau_W2 = {w2c['tau_rest_days']} d ({w2c['r_dust_pc']} pc)", fill=TXT, font=F_LEG_B)
        d.text((bx0 + 12, by0 + 94), f"Green dashed: Lyu+2019 W1 prediction ({cfg['pred_w1_obs']:.0f} d obs)" + (" | Gray: BL Lac control" if slug == "ndf_j174727" else ""), fill=C_GREEN, font=F_LEG)

    out_p = FIG_DIR / "fig5_clagn_multimission_lcs_and_iccf.png"
    im.save(out_p, dpi=(300, 300))
    print(f"Saved {out_p}")


def make_fig6(diff, j1755_fu, iccf, phys):
    """Fig 6: 5-Star Differential SPHEREx Validation + Variable Difference Blackbody SEDs + R_dust-L_AGN + Obscuration Diagnostic."""
    W, H = 2400, 1540
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    d.text((60, 26), "Figure 6: Same-Exposure 5-Star Differential SPHEREx Validation, Variable Difference SEDs & Torus Physics", fill=TXT, font=F_TITLE)
    d.text((60, 70), "Zero-point precision 0.007–0.013 mag on local stars confirms live 2025->2026 hot-dust heating/cooling & separates unobscured CL-AGN from optically obscured sources", fill=MUTED, font=F_SUB)

    # TOP-LEFT: Same-exposure 5-star differential SPHEREx D4_W1 normalized light curves (Apr 2025 -> Oct 2026)
    pb1 = PlotBox(d, (115, 165, 1140, 735), 2025.30, 2026.90, -0.34, +0.26, invert_y=True)
    pb1.frame(
        xticks=[2025.4, 2025.7, 2026.0, 2026.3, 2026.6, 2026.9],
        yticks=[-0.3, -0.2, -0.1, 0.0, 0.1, 0.2],
        xlabel="SPHEREx Observation Year (2025–2026)",
        ylabel="Delta D4_W1 (mag)",
        title="(a) Same-Exposure 5-Local-Star Differential D4_W1 Light Curves",
        xfmt="{:.1f}",
    )
    pb1.hline(0.0, C_GRAY, width=1, dashed=True)

    series = [
        ("RX J1747.4+6626 (-10.92σ surge)", diff["differential"]["ndf_j174727"]["bands"]["D4_W1"], C_BLUE),
        ("2MASS J17555685 (-9.98σ blind outburst)", j1755_fu["differential"]["bands"]["D4_W1"], C_PURPLE),
        ("RX J17584+6531 (+3.40σ fading)", diff["differential"]["ndf_j175824"]["bands"]["D4_W1"], C_RED),
    ]
    # Plot local 5-star ensemble zero-point track (from RX J1747) as green control band
    s_eps = diff["differential"]["ndf_j174727"]["bands"]["D4_W1"]["epochs"]
    pb1.points([e["year"] for e in s_eps], [e["dzp_stars"] for e in s_eps], [0.010] * len(s_eps), color=C_GREEN, r=4, connect=True, width=2)

    for lbl, bdata, col in series:
        eps = bdata["epochs"]
        m0 = eps[0]["m_diff"]
        # Normalize relative to Early-2025 weighted mean so all start near 0!
        m_early = bdata["summary"]["m_diff_early_2025"]
        pb1.points([e["year"] for e in eps], [e["m_diff"] - m_early for e in eps], [e["e_diff"] for e in eps], color=col, r=6, connect=True, width=3)

    d.rectangle([130, 178, 725, 315], fill=(255, 255, 255), outline=GRID, width=1)
    d.text((145, 186), "Blue: RX J1747.4+6626 (-0.208 mag, -10.92σ)", fill=C_BLUE, font=F_ANN)
    d.text((145, 214), "Purple: 2MASS J17555685 (-0.187 mag, -9.98σ)", fill=C_PURPLE, font=F_ANN)
    d.text((145, 242), "Red: RX J17584+6531 (+0.100 mag, +3.40σ)", fill=C_RED, font=F_ANN)
    d.text((145, 270), "Green: 5 Local Stars (RMS = 0.007–0.013 mag)", fill=C_GREEN, font=F_ANN)

    # TOP-RIGHT: Pure Variable Difference Spectra (2026 - 2025) across 0.75-5.0 um with Blackbody Fits!
    pb2 = PlotBox(d, (1285, 165, 2330, 735), 0.7, 5.05, -160.0, 240.0, invert_y=False)
    pb2.frame(
        xticks=[1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0],
        yticks=[-150, -100, -50, 0, 50, 100, 150, 200],
        xlabel="Observed Wavelength (um) — SPHEREx Detectors D1–D6",
        ylabel="Delta F_nu (uJy)",
        title="(b) Pure Variable Difference Spectra: F_nu(2026) - F_nu(2025)",
        xfmt="{:.1f}", yfmt="{:.0f}",
    )
    pb2.hline(0.0, AXIS, width=2, dashed=False)

    def plot_bb_curve(pb, T_rest, z, amp, sign, color):
        wls = np.linspace(0.9, 4.95, 150)
        lm = (wls / (1.0 + z)) * 1e-6
        h, c, kb = 6.62607015e-34, 2.99792458e8, 1.380649e-23
        x = np.clip((h * c) / (lm * kb * T_rest), 1e-4, 400.0)
        b = (1.0 / (lm ** 3)) / np.expm1(x)
        b = sign * abs(amp) * (b / np.max(b))
        pb.line(wls, b, color, width=3)

    # RX J1747 brightening
    b1747 = diff["variable_difference_sed"]["ndf_j174727"]["bins"]
    bb1747 = diff["variable_difference_sed"]["ndf_j174727"]["bb_fit"]
    pb2.points([b["wl_um"] for b in b1747], [b["df_ujy"] for b in b1747], [b["err_ujy"] for b in b1747], color=C_BLUE, r=6)
    plot_bb_curve(pb2, bb1747["T_dust_var_rest_K"], 0.142, bb1747["peak_delta_ujy"], +1.0, C_BLUE)

    # 2MASS J17555685 blind outburst
    b1755 = j1755_fu["diff_sed_bins"]
    bb1755 = j1755_fu["diff_sed_bb"]
    pb2.points([b["wl_um"] for b in b1755], [b["df_ujy"] for b in b1755], [b["err_ujy"] for b in b1755], color=C_PURPLE, r=6)
    plot_bb_curve(pb2, bb1755["T_dust_var_rest_K"], 0.3247, bb1755["peak_delta_ujy"], +1.0, C_PURPLE)

    # RX J17584 cooling
    b1758 = diff["variable_difference_sed"]["ndf_j175824"]["bins"]
    bb1758 = diff["variable_difference_sed"]["ndf_j175824"]["bb_fit"]
    pb2.points([b["wl_um"] for b in b1758], [b["df_ujy"] for b in b1758], [b["err_ujy"] for b in b1758], color=C_RED, r=6)
    plot_bb_curve(pb2, bb1758["T_dust_var_rest_K"], 0.3261, bb1758["peak_delta_ujy"], -1.0, C_RED)

    d.rectangle([1300, 178, 1985, 290], fill=(255, 255, 255), outline=GRID, width=1)
    d.text((1314, 186), "Blue: RX J1747 re-heating (D4 +193 uJy, +10.5σ)", fill=C_BLUE, font=F_ANN)
    d.text((1314, 214), f"Purple: J175556 outburst (T_var={bb1755['T_dust_var_rest_K']:.0f} K, chi2r={bb1755['chi2_red']})", fill=C_PURPLE, font=F_ANN)
    d.text((1314, 242), f"Red: RX J17584 cooling (T_var={bb1758['T_dust_var_rest_K']:.0f} K, chi2r={bb1758['chi2_red']})", fill=C_RED, font=F_ANN)

    # BOTTOM-LEFT: Optical Obscuration Diagnostic (Euclid g - H vs Ratio of ZTF Optical / NEOWISE Mid-IR Amplitude!)
    pb3 = PlotBox(d, (115, 885, 1140, 1455), -1.8, 3.6, 0.0, 2.5, invert_y=False)
    pb3.vshade(1.8, 3.6, (254, 242, 242))  # Dusty obscured host regime
    pb3.frame(
        xticks=[-1.5, -0.5, 0.5, 1.5, 2.5, 3.5],
        yticks=[0.0, 0.5, 1.0, 1.5, 2.0, 2.5],
        xlabel="Euclid Optical-to-NIR Reddening Color: g_unif - H_unif (AB mag)",
        ylabel="Delta_g(ZTF) / Delta_W2(MIR)",
        title="(c) Optical vs Mid-IR Variability Ratio: Unobscured CL-AGN vs Optically Obscured Sources",
        xfmt="{:.1f}", yfmt="{:.1f}",
    )
    pb3.vline(1.8, C_RED, width=2, dashed=True)
    d.text((pb3.px(1.88), 900), "Optically Obscured Regime", fill=C_RED, font=F_ANN)
    d.text((pb3.px(-1.6), 900), "Unobscured Type-1 CL-AGN / QSO", fill=C_BLUE, font=F_ANN)

    # Plot all 7 NDF targets
    neowise_dw2 = {
        "ndf_j174727": 1.03, "ndf_j180328": 0.45, "ndf_j175824": 1.15,
        "ndf_j175723": 1.01, "ndf_j175445": 0.55, "ndf_j174829": 0.50, "ndf_j175905": 0.39,
    }
    ztf_amp_g = {
        "ndf_j174727": 1.11, "ndf_j180328": 0.70, "ndf_j175824": 2.19,
        "ndf_j175723": 1.42, "ndf_j175445": 0.57, "ndf_j174829": 0.04, "ndf_j175905": 0.02,
    }
    colors_p = {
        "ndf_j174727": C_BLUE, "ndf_j175824": C_RED, "ndf_j180328": C_TEAL,
        "ndf_j175723": C_GRAY, "ndf_j175445": C_ORANGE, "ndf_j174829": C_PURPLE, "ndf_j175905": C_PURPLE,
    }
    offsets_txt = {
        "ndf_j174727": (14, -14), "ndf_j175824": (14, -12), "ndf_j180328": (14, -12),
        "ndf_j175723": (-135, 14), "ndf_j175445": (-185, -28), "ndf_j174829": (-165, -46), "ndf_j175905": (-110, -40),
    }
    for row in phys:
        sl = row["slug"]
        gh = row["euclid_g_minus_H_ab"]
        if gh is None:
            continue
        ratio = ztf_amp_g[sl] / neowise_dw2[sl]
        col = colors_p[sl]
        pb3.points([gh], [ratio], color=col, r=9, outline=TXT)
        dx, dy = offsets_txt[sl]
        d.text((pb3.px(gh) + dx, pb3.py(ratio) + dy), row["short_name"], fill=col, font=F_ANN)

    # BOTTOM-RIGHT: Rest-Frame Dust-Torus Size-Luminosity Relation (R_dust vs L_5100) vs Lyu+2019 / Minezaki+2019!
    pb4 = PlotBox(d, (1285, 885, 2330, 1455), 43.0, 45.2, 1.3, 3.1, invert_y=False)
    pb4.frame(
        xticks=[43.0, 43.5, 44.0, 44.5, 45.0],
        yticks=[1.5, 2.0, 2.5, 3.0],
        xlabel="log10(L_5100 / erg s^-1) — AGN Optical Luminosity",
        ylabel="log10(tau_rest / days)",
        title="(d) Dust-Torus Size-Luminosity Relation vs Lyu+2019 & Koshida+2014",
        xfmt="{:.1f}", yfmt="{:.1f}",
    )
    # Theoretical / empirical scaling lines:
    lx = np.linspace(43.0, 45.2, 50)
    # Lyu+2019 published relations: tau_W1 = 10^2.10 (L_SED/1e11 Lsun)^0.47 d, tau_W2 = 10^2.20 (L_SED/1e11 Lsun)^0.45 d
    # with L_SED approximated as 9 x L_5100 (same assumption as Step 7/15), 1e11 Lsun = 10^44.583 erg/s
    ll = lx + math.log10(9.0) - 44.583
    ly_lyu1 = 2.10 + 0.47 * ll   # Lyu+2019 W1 (3.4 um)
    ly_lyu2 = 2.20 + 0.45 * ll   # Lyu+2019 W2 (4.6 um)
    pb4.line(lx, ly_lyu1, C_ORANGE, width=3)
    pb4.line(lx, ly_lyu2, C_RED, width=3)

    d.text((pb4.px(44.32), pb4.py(2.68) - 24), "Lyu+2019 W2 (4.6 um)", fill=C_RED, font=F_LEG_B)
    d.text((pb4.px(44.35), pb4.py(2.45) - 4), "Lyu+2019 W1 (3.4 um)", fill=C_ORANGE, font=F_LEG_B)

    for sl, lbl, offx, offy in [
        ("ndf_j174727", "RX J1747 (CL-AGN)", -160, -34),
        ("ndf_j175824", "RX J17584 (CL-AGN)", -200, 12),
        ("ndf_j180328", "QSO B1803", -115, -36),
        ("ndf_j175445", "2MASX J1754", 12, -10),
    ]:
        ic = iccf[sl]
        l51 = ic["physics"].get("log10_L5100_tot_erg_s")
        w1r = ic["iccf"]["W1"]["combined_neo_spherex"].get("tau_rest_days")
        w2r = ic["iccf"]["W2"]["combined_neo_spherex"].get("tau_rest_days")
        if l51 and w1r and w1r > 0:
            e1 = 0.434 * (0.5 * (ic["iccf"]["W1"]["combined_neo_spherex"]["tau_rest_err_lo"] + ic["iccf"]["W1"]["combined_neo_spherex"]["tau_rest_err_hi"]) / w1r)
            pb4.points([l51], [math.log10(w1r)], [min(e1, 0.35)], color=C_ORANGE, r=8, outline=TXT)
            d.text((pb4.px(l51) + offx, pb4.py(math.log10(w1r)) + offy), lbl, fill=TXT, font=F_ANN)
        if l51 and w2r and w2r > 0:
            e2 = 0.434 * (0.5 * (ic["iccf"]["W2"]["combined_neo_spherex"]["tau_rest_err_lo"] + ic["iccf"]["W2"]["combined_neo_spherex"]["tau_rest_err_hi"]) / w2r)
            pb4.points([l51 + 0.03], [math.log10(w2r)], [min(e2, 0.35)], color=C_RED, r=8, outline=TXT)

    out_p = FIG_DIR / "fig6_differential_validation_and_physics.png"
    im.save(out_p, dpi=(300, 300))
    print(f"Saved {out_p}")


def make_fig7(s9_ndf, s9_sdf, j1755_fu, synth_map, neo, ztf, diff):
    """Fig 7: Blind 6,251-Galaxy Roll-Locked (+365d) D4 Discovery Engine & New Discovery 2MASS J17555685+6540522 + Obscured AGN."""
    W, H = 2400, 1540
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    d.text((60, 26), "Figure 7: Blind Roll-Locked (+365d) SPHEREx D4 Survey (6,251 Galaxies) & Post-NEOWISE Outburst 2MASS J17555685+6540522", fill=TXT, font=F_TITLE)
    d.text((60, 70), "Zero-bias linear-flux 1-yr matched-roll scan across 10.2 deg^2 (NDF+SDF) discovers a brand-new 2025->2026 hot-dust outburst after 10.6 yr of NEOWISE quiescence", fill=MUTED, font=F_SUB)

    # TOP-LEFT: 16-year multi-mission LC of our brand-new blind discovery 2MASS J17555685+6540522!
    pb1 = PlotBox(d, (110, 165, 1085, 735), 2009.5, 2027.3, 12.4, 14.5, invert_y=True)
    pb1.vshade(2024.6, 2027.3, (243, 238, 255))
    pb1.frame(
        xticks=[2010, 2012, 2014, 2016, 2018, 2020, 2022, 2024, 2026],
        yticks=[12.5, 13.0, 13.5, 14.0, 14.5],
        xlabel="Observation Year (UTC)",
        ylabel="W1 / W2 (Vega)",
        title="(a) Blind Discovery: 2MASS J17555685+6540522 (Sy1, z = 0.3247)",
        y_right_ticks=[18.6, 18.8, 19.0, 19.2, 19.4],
        y_right_map=lambda g: g - 5.2,
        y_right_label="ZTF g (AB)",
        y_right_color=C_BLUE,
    )
    pb1.vline(2024.58, C_PURPLE, width=2, dashed=True)
    # AllWISE 2010
    pb1.points([2010.4], [14.15], [0.03], color=C_ORANGE, r=7)
    pb1.points([2010.4], [13.21], [0.03], color=C_RED, r=7)
    # NEOWISE 2014-2024 yearly from step9b
    vet9 = json.loads((OUT_DIR / "step9b_vetted_transients.json").read_text())[0]
    w1_y = vet9["neowise"]["w1_by_yr"]
    w2_y = vet9["neowise"]["w2_by_yr"]
    ys = sorted(int(k) for k in w1_y)
    pb1.points([y + 0.5 for y in ys], [w1_y[str(y)] for y in ys], [0.025] * len(ys), color=C_ORANGE, r=5, connect=True, width=2)
    pb1.points([y + 0.5 for y in ys], [w2_y[str(y)] for y in ys], [0.03] * len(ys), color=C_RED, r=5, connect=True, width=2)
    # Differential SPHEREx D4 & D6
    d4_e = j1755_fu["differential"]["bands"]["D4_W1"]["epochs"]
    d6_e = j1755_fu["differential"]["bands"]["D6_W2"]["epochs"]
    pb1.points([e["year"] for e in d4_e], [e["m_diff"] + 0.042 for e in d4_e], [e["e_diff"] for e in d4_e], color=(194, 65, 12), r=7, outline=TXT, connect=True, width=3)
    pb1.points([e["year"] for e in d6_e], [e["m_diff"] + 0.039 for e in d6_e], [e["e_diff"] for e in d6_e], color=(153, 27, 27), r=7, outline=TXT, connect=True, width=3)
    # ZTF g
    zg_e = j1755_fu["ztf_90d"]["zg"]
    pb1.points([e["year"] for e in zg_e], [e["mag"] - 5.2 for e in zg_e], [e["err"] for e in zg_e], color=C_BLUE, r=4, connect=True, width=2)
    d.rectangle([122, 668, 1072, 725], fill=(255, 255, 255), outline=GRID, width=1)
    d.text((134, 675), "10.6 yr NEOWISE flat (dW1=0.14m, n=8,428) -> LIVE 2025->2026 SPHEREx outburst (-9.98σ diff)!", fill=C_PURPLE, font=F_ANN)
    d.text((134, 700), "5-local-star drift = -0.0021 mag (RMS=0.013m) | First->Last D4 = -0.269 mag (-7.76σ)", fill=MUTED, font=F_LEG)

    # TOP-RIGHT: Full 102-channel SPHEREx Early-2025 vs Late-2026 Spectrum of 2MASS J17555685+6540522!
    sph = json.loads((OUT_DIR / "spherex" / "ndf_j175556.json").read_text())
    pb2 = PlotBox(d, (1320, 165, 2320, 735), 0.70, 5.05, 50.0, 1300.0, invert_y=False)
    pb2.frame(
        xticks=[1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0],
        yticks=[200, 400, 600, 800, 1000, 1200],
        xlabel="Observed Wavelength (um) — 102 SPHEREx LVF Channels",
        ylabel="F_nu (uJy)",
        title="(b) Split-Epoch 102-Ch SPHEREx Spectrum: 2025 vs 2026 Outburst + H-alpha (+8.2σ)",
        xfmt="{:.1f}", yfmt="{:.0f}",
    )
    # Highlight H-alpha at 0.869 um
    pb2.vline(0.869, C_GREEN, width=2, dashed=True)
    d.text((pb2.px(0.90), 210), "Broad H-alpha (+8.15σ)\nz = 0.3247 (Euclid 1.00)", fill=C_GREEN, font=F_ANN)

    def clean_ch(arr):
        ok = sorted([c for c in arr if c.get("flux_ujy") and c.get("err_ujy") and c["err_ujy"] > 0 and 0 < c["flux_ujy"] < 1400], key=lambda c: c["wl_um"])
        return [c["wl_um"] for c in ok], [c["flux_ujy"] for c in ok], [c["err_ujy"] for c in ok]

    w_e, f_e, e_e = clean_ch(sph["channels_early"])
    w_l, f_l, e_l = clean_ch(sph["channels_late"])
    pb2.points(w_e, f_e, e_e, color=C_BLUE, r=4, connect=True, width=2)
    pb2.points(w_l, f_l, e_l, color=C_RED, r=4, connect=True, width=2)
    d.rectangle([1305, 645, 2315, 725], fill=(255, 255, 255), outline=GRID, width=1)
    d.text((1318, 653), "Blue: Early SPHEREx (2025)   |   Red: Late SPHEREx (2026)", fill=TXT, font=F_ANN)
    d.text((1318, 682), "Coherent brightening across D2 (+4.0σ), D3 (+5.4σ), D4 (+7.6σ), D5 (+4.3σ), D6 (+3.3σ) -> >11.4σ total!", fill=C_RED, font=F_LEG_B)

    # BOTTOM-LEFT: Roll-Locked (+365.25d) Full-Field Survey Precision Across 13 NDF+SDF Frame Pairs
    pb3 = PlotBox(d, (115, 885, 1140, 1455), 0.3, 13.7, 0.0, 0.22, invert_y=False)
    pb3.frame(
        xticks=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13],
        yticks=[0.00, 0.05, 0.10, 0.15, 0.20],
        xlabel="Matched 1-Year Roll-Locked Pair Index (1–7: NDF, 8–13: SDF)",
        ylabel="Stellar MAD (mag)",
        title="(c) RLD-LVF (+365.25d) Calibration: 13 pairs; NDF pair 7 FAILS QA (MAD 0.18) and is excluded in step9_v2",
        xfmt="{:.0f}", yfmt="{:.2f}",
    )
    pb3.vline(7.5, AXIS, width=2, dashed=True)
    d.text((pb3.px(2.5), 900), "North Deep Field (3,656 gal)", fill=C_BLUE, font=F_ANN)
    d.text((pb3.px(9.0), 900), "South Deep Field (2,595 gal)", fill=C_TEAL, font=F_ANN)
    all_pairs = [("NDF", p) for p in s9_ndf["pairs"]] + [("SDF", p) for p in s9_sdf["pairs"]]
    for idx, (fld, p) in enumerate(all_pairs, start=1):
        col = C_BLUE if fld == "NDF" else C_TEAL
        mad = p["star_mad_mag"]
        x = pb3.px(idx)
        y_top = pb3.py(mad)
        y_bot = pb3.py(0.0)
        d.rectangle([x - 22, y_top, x + 22, y_bot], fill=col, outline=TXT, width=1)
        d.text((x - 24, y_top - 22), f"{mad:.3f}", fill=TXT, font=F_TICK)
    d.rectangle([130, 1380, 1125, 1445], fill=(255, 255, 255), outline=GRID, width=1)
    d.text((142, 1388), "12/13 roll-locked pairs achieve 0.025–0.037 mag single-pair precision across 350–783 calibrator stars!", fill=TXT, font=F_ANN)
    d.text((142, 1416), "Field-wide galaxy stability: NDF median=-0.005m (MAD=0.095m) | SDF median=-0.003m (MAD=0.095m)", fill=MUTED, font=F_LEG)

    # BOTTOM-RIGHT: Optically-Invisible Obscured AGN WISEA J175905.14+652057.1 (NEW Euclid z=0.2767!)
    slug = "ndf_j175905"
    rec = synth_map[slug]
    pb4 = PlotBox(d, (1320, 885, 2295, 1455), 2009.5, 2027.3, 12.0, 14.3, invert_y=True)
    pb4.vshade(2024.6, 2027.3, (243, 238, 255))
    pb4.frame(
        xticks=[2010, 2012, 2014, 2016, 2018, 2020, 2022, 2024, 2026],
        yticks=[12.0, 12.5, 13.0, 13.5, 14.0],
        xlabel="Observation Year (UTC)",
        ylabel="W1 / W2 (Vega)",
        title="(d) WISEA J1759+6520*: AGN claim WITHDRAWN (Euclid: star-forming galaxy)",
        y_right_ticks=[18.6, 19.0, 19.4, 19.8, 20.2],
        y_right_map=lambda r: r - 5.8,
        y_right_label="ZTF r (AB)",
        y_right_color=C_TEAL,
    )
    pb4.vline(2024.58, C_PURPLE, width=2, dashed=True)
    pb4.points([2010.4], [rec["aw_w1"]], [0.03], color=C_ORANGE, r=7)
    pb4.points([2010.4], [rec["aw_w2"]], [0.03], color=C_RED, r=7)
    neps = neo[rec["designation"]]
    pb4.points([e["year"] for e in neps], [e["w1"] for e in neps], [e.get("ew1", 0.02) for e in neps], color=C_ORANGE, r=4, connect=True, width=2)
    pb4.points([e["year"] for e in neps], [e["w2"] for e in neps], [e.get("ew2", 0.02) for e in neps], color=C_RED, r=4, connect=True, width=2)
    d4_59 = diff["differential"][slug]["bands"]["D4_W1"]["epochs"]
    d6_59 = diff["differential"][slug]["bands"]["D6_W2"]["epochs"]
    pb4.points([e["year"] for e in d4_59], [e["m_diff"] + 0.042 for e in d4_59], [e["e_diff"] for e in d4_59], color=(194, 65, 12), r=6, outline=TXT, connect=True, width=3)
    pb4.points([e["year"] for e in d6_59], [e["m_diff"] + 0.039 for e in d6_59], [e["e_diff"] for e in d6_59], color=(153, 27, 27), r=6, outline=TXT, connect=True, width=3)
    zr_59 = ztf[slug]["ztf"]["bands"]["zr"]["epochs"]
    pb4.points([e["year"] for e in zr_59], [e["mag"] - 5.8 for e in zr_59], [e["err"] for e in zr_59], color=C_TEAL, r=4, connect=True, width=2)
    d.rectangle([1300, 1380, 2315, 1445], fill=(255, 255, 255), outline=GRID, width=1)
    d.text((1312, 1388), "Teal: ZTF Optical r FLAT (<0.02 mag over 7 yr!) due to inclined dusty spiral host (a=3.07\", g-H=+3.08)", fill=C_TEAL, font=F_ANN)
    d.text((1312, 1416), "Orange/Red: 34σ mid-IR rise (0.52m 16-yr) + LIVE 2025->2026 D6 turnover (+0.137m, +3.41σ diff)!", fill=C_RED, font=F_LEG_B)

    out_p = FIG_DIR / "fig7_blind_rld_discovery_j175556.png"
    im.save(out_p, dpi=(300, 300))
    print(f"Saved {out_p}")


def main():
    synth = json.loads((OUT_DIR / "step4_master_synthesis.json").read_text())
    synth_map = {r["slug"]: r for r in synth}
    neo = json.loads((OUT_DIR / "neowise_lcs.json").read_text())
    ztf = json.loads((OUT_DIR / "step5b_ztf_ps1.json").read_text())
    diff = json.loads((OUT_DIR / "step6_differential_spherex.json").read_text())
    iccf = json.loads((OUT_DIR / "step7_dust_lag_iccf.json").read_text())
    # CORRECTED (Steps 11-15): replace the undetrended ICCF lags with the cubic-detrended,
    # FR/RSS-based summary, and the Lyu+2019 prediction with the published normalization.
    det = json.loads((OUT_DIR / "step15_detrended_summary.json").read_text())
    for _sl, _rec in det.items():
        if _sl in iccf:
            for _b in ("W1", "W2"):
                iccf[_sl]["iccf"][_b]["combined_neo_spherex"] = _rec[_b]
            iccf[_sl]["physics"]["tau_W1_Lyu19_pred_days_tot"] = _rec["lyu19_pred_tau_W1_rest_days_total_light"]
    phys = json.loads((OUT_DIR / "step7b_physics_table.json").read_text())
    s9_ndf = json.loads((OUT_DIR / "step9_blind_d4_1yr_transients.json").read_text())
    s9_sdf = json.loads((OUT_DIR / "step9d_blind_d4_sdf_transients.json").read_text())
    j1755_fu = json.loads((OUT_DIR / "step9c_j175556_followup.json").read_text())

    make_fig5(synth_map, neo, ztf, diff, iccf)
    make_fig6(diff, j1755_fu, iccf, phys)
    make_fig7(s9_ndf, s9_sdf, j1755_fu, synth_map, neo, ztf, diff)

    # Also compile one clean, unified master JSON summary table for the paper & Canvas!
    master = {
        "survey_stats": {
            "total_area_deg2": 10.2,
            "ndf_area_deg2": 7.07,
            "sdf_area_deg2": 3.14,
            "ndf_clean_extragal": s9_ndf["n_catalog_ndf_extragal"],
            "sdf_clean_extragal": s9_sdf["n_catalog_sdf_extragal"],
            "rld_lvf_high_snr_galaxies_scanned": s9_ndf["n_detected_snr5_ge2_pairs"] + s9_sdf["n_detected_snr5_ge2_pairs"],
            "rld_lvf_ndf_galaxies": s9_ndf["n_detected_snr5_ge2_pairs"],
            "rld_lvf_sdf_galaxies": s9_sdf["n_detected_snr5_ge2_pairs"],
            "rld_lvf_ndf_mad_mag": s9_ndf["field_mad_dm_mag"],
            "rld_lvf_sdf_mad_mag": s9_sdf["field_mad_dm_mag"],
            "rld_lvf_ndf_median_mag": s9_ndf["field_median_dm_mag"],
            "rld_lvf_sdf_median_mag": s9_sdf["field_median_dm_mag"],
            "rld_lvf_blind_transients_verified": 1,
            "empirical_1yr_outburst_rate_per_gal_yr": round(1.0 / (s9_ndf["n_detected_snr5_ge2_pairs"] + s9_sdf["n_detected_snr5_ge2_pairs"]), 6),
        },
        "differential_5star": {
            k: {b: v["bands"][b]["summary"] for b in ("D4_W1", "D6_W2")}
            for k, v in diff["differential"].items()
        },
        "j175556_blind_discovery": {
            "designation": "J175556.84+654051.8",
            "name": "2MASS J17555685+6540522",
            "z_euclid": 0.324653,
            "diff_D4": j1755_fu["differential"]["bands"]["D4_W1"]["summary"],
            "diff_D6": j1755_fu["differential"]["bands"]["D6_W2"]["summary"],
            "bb_fit": j1755_fu["diff_sed_bb"],
            "lines": j1755_fu["lines"],
        },
        "physics_table": phys,
    }
    (OUT_DIR / "step10_paper_master_table.json").write_text(json.dumps(master, indent=2))
    print("Saved step10_paper_master_table.json!")


if __name__ == "__main__":
    main()
