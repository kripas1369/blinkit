#!/usr/bin/env python3
"""
Step 9c: Full Gold-Standard Verification & Multi-Wavelength Follow-Up of our
         Blind Roll-Locked (+365d) SPHEREx Post-NEOWISE Discovery:
         2MASS J17555685+6540522 (J175556.84+654051.8, Sy1, Euclid spe_z=0.32465).

Runs:
  1. Full 102-channel split-epoch SPHEREx spectrum (Early 2025 vs Late 2026) & 90-day D2/D3/D4/D6 LCs
  2. Same-exposure 5-local-star differential SPHEREx validation (D4_W1 & D6_W2)
  3. 90-day ZTF optical g/r/i light curve (2018-2025.8) & 10.6-yr NEOWISE W1/W2 LC (2014-2024)
  4. Variable difference spectrum (2026 - 2025) blackbody dust fit!
"""
from __future__ import annotations

import csv
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
import requests

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit")
sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
import step3_spherex_timedomain as s3
import step6_differential_spherex as s6

OUT_DIR = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
SLUG = "ndf_j175556"
LABEL = "2MASS J17555685+6540522"
RA = 268.986862
DEC = 65.681089
Z = 0.324653


def main():
    print(f"================ GOLD-STANDARD FOLLOW-UP: {LABEL} (z={Z:.5f}) ================", flush=True)

    # 1. Full 102-ch split-epoch SPHEREx spectrum + 90-day D2/D3/D4/D6 LCs
    spx_res = s3.extract_timedomain_target(SLUG, LABEL, RA, DEC, full_spectrum=True, per_half=2, lc_per_bin=6)
    (OUT_DIR / "spherex" / f"{SLUG}.json").write_text(json.dumps(spx_res, indent=2))
    print("  Step 3 SPHEREx summary:", json.dumps(spx_res["lc_summary"], indent=2), flush=True)
    print("  Step 3 Band evolution (2026 vs 2025):", json.dumps(spx_res["band_evolution"], indent=2), flush=True)

    # 2. Same-exposure 5-local-star differential SPHEREx validation!
    diff_res = s6.run_differential_target(SLUG, LABEL, RA, DEC)

    # 3. Variable difference spectrum (2026 - 2025) across all 6 detectors!
    ce_all = [c for c in spx_res["channels_early"] if c.get("flux_ujy") and c.get("err_ujy") and c["err_ujy"] > 0]
    cl_all = [c for c in spx_res["channels_late"] if c.get("flux_ujy") and c.get("err_ujy") and c["err_ujy"] > 0]
    bins = []
    for det in range(1, 7):
        eb = sorted([c for c in ce_all if c.get("band") == det], key=lambda c: c["wl_um"])
        lb = sorted([c for c in cl_all if c.get("band") == det], key=lambda c: c["wl_um"])
        pairs = []
        for a in eb:
            if not lb:
                continue
            b = min(lb, key=lambda x: abs(x["wl_um"] - a["wl_um"]))
            if abs(b["wl_um"] - a["wl_um"]) / a["wl_um"] < 0.025:
                pairs.append((0.5 * (a["wl_um"] + b["wl_um"]), b["flux_ujy"] - a["flux_ujy"], math.hypot(a["err_ujy"], b["err_ujy"])))
        if len(pairs) >= 4:
            mid = len(pairs) // 2
            for half in (pairs[:mid], pairs[mid:]):
                wls = np.array([p[0] for p in half])
                dfs = np.array([p[1] for p in half])
                ers = np.array([p[2] for p in half])
                med = float(np.median(dfs))
                mad = max(1.4826 * float(np.median(np.abs(dfs - med))), 1.0)
                keep = np.abs(dfs - med) < 3.5 * mad
                if np.sum(keep) < 2:
                    keep = np.ones(len(half), dtype=bool)
                w = 1.0 / (ers[keep] ** 2)
                df_m = float(np.sum(w * dfs[keep]) / np.sum(w))
                er_m = float(1.0 / math.sqrt(np.sum(w)))
                bins.append({
                    "detector": det, "wl_um": round(float(np.mean(wls[keep])), 3),
                    "df_ujy": round(df_m, 2), "err_ujy": round(er_m, 2),
                    "snr": round(df_m / er_m, 2) if er_m > 0 else 0.0,
                })
    bb = s6.fit_blackbody_diff(
        np.array([b["wl_um"] for b in bins]),
        np.array([b["df_ujy"] for b in bins]),
        np.array([b["err_ujy"] for b in bins]),
        Z,
    )
    print("\n=== Variable Difference Spectrum (2026 - 2025) for 2MASS J17555685+6540522 ===", flush=True)
    print("  BB fit:", bb, flush=True)
    for b in bins:
        print(f"  D{b['detector']} {b['wl_um']:.3f} um: dF={b['df_ujy']:+.1f}±{b['err_ujy']:.1f} uJy ({b['snr']:+.2f}σ)", flush=True)

    # 4. Detailed 90-day ZTF optical light curve!
    zr = requests.get(
        f"https://irsa.ipac.caltech.edu/cgi-bin/ZTF/nph_light_curves?POS=CIRCLE+{RA:.6f}+{DEC:.6f}+0.00083&BAD_CATFLAGS_MASK=32768&FORMAT=CSV",
        timeout=60,
    )
    zrows = list(csv.DictReader(io.StringIO(zr.text))) if zr.status_code == 200 else []
    ztf_bins = {}
    for band in ("zg", "zr", "zi"):
        by_b = {}
        for x in zrows:
            if x.get("filtercode") != band or not x.get("mag") or not x.get("magerr"):
                continue
            mjd = float(x["mjd"])
            b = int((mjd - 58190.0) // 90.0)
            by_b.setdefault(b, []).append((mjd, float(x["mag"]), float(x["magerr"])))
        eps = []
        for b in sorted(by_b):
            arr = by_b[b]
            m = np.array([p[1] for p in arr])
            e = np.array([max(p[2], 0.01) for p in arr])
            w = 1.0 / (e ** 2)
            eps.append({
                "year": round(2000.0 + (float(np.median([p[0] for p in arr])) - 51544.5) / 365.25, 3),
                "n": len(arr),
                "mag": round(float(np.sum(w * m) / np.sum(w)), 4),
                "err": round(float(1.0 / math.sqrt(np.sum(w))), 4),
            })
        ztf_bins[band] = eps
    print("\n=== ZTF zg recent epochs (2023-2025.8) ===", flush=True)
    for ep in ztf_bins.get("zg", []):
        if ep["year"] >= 2023.0:
            print(f"  {ep['year']:.3f}: g={ep['mag']:.3f}±{ep['err']:.3f} (n={ep['n']})", flush=True)

    # 5. Check emission lines at z = 0.324653 in combined SPHEREx spectrum!
    ch = [c for c in spx_res["channels_all"] if c.get("flux_ujy") and c.get("err_ujy") and c["err_ujy"] > 0]
    wl = np.array([c["wl_um"] for c in ch])
    fx = np.array([c["flux_ujy"] for c in ch])
    er = np.array([c["err_ujy"] for c in ch])
    o = np.argsort(wl)
    wl, fx, er = wl[o], fx[o], er[o]
    lines_out = []
    print(f"\n=== SPHEREx emission line check at z = {Z:.5f} ===", flush=True)
    for name, rest in [("Ha 0.6563", 0.6563), ("Pa_b 1.282", 1.2818), ("Pa_a 1.875", 1.8751), ("PAH 3.29", 3.29)]:
        obs = rest * (1.0 + Z)
        i = int(np.argmin(np.abs(wl - obs)))
        side = [j for j in range(max(0, i - 6), min(len(wl), i + 7)) if abs(j - i) >= 2]
        cont = float(np.median(fx[side]))
        df_l = float(fx[i] - cont)
        snr = df_l / float(er[i]) if er[i] > 0 else 0.0
        lines_out.append({"line": name, "obs_um": round(obs, 3), "flux": round(float(fx[i]), 1), "cont": round(cont, 1), "snr": round(snr, 2)})
        print(f"  {name:10s} -> obs={obs:.3f} um: F={fx[i]:.1f} vs cont={cont:.1f} uJy ({snr:+.2f}σ)", flush=True)

    out = {
        "slug": SLUG,
        "label": LABEL,
        "ra": RA,
        "dec": DEC,
        "z": Z,
        "differential": diff_res,
        "diff_sed_bins": bins,
        "diff_sed_bb": bb,
        "ztf_90d": ztf_bins,
        "lines": lines_out,
    }
    out_p = OUT_DIR / "step9c_j175556_followup.json"
    out_p.write_text(json.dumps(out, indent=2))
    print(f"\nSaved {out_p}", flush=True)


if __name__ == "__main__":
    main()
