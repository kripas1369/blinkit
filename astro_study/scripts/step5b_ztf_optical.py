#!/usr/bin/env python3
"""
Step 5b: Pull ZTF Optical (g, r, i) Light Curves (2018-2025/2026) via IRSA ZTF API,
plus Pan-STARRS DR2 (MAST API) and Legacy Survey / DESI optical counterparts for our
7 NDF Gold-Standard targets!
"""
import csv
import io
import json
import math
import urllib.parse
import urllib.request
from pathlib import Path
import numpy as np

BASE = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
ZTF_API = "https://irsa.ipac.caltech.edu/cgi-bin/ZTF/nph_light_curves"
PS1_API = "https://catalogs.mast.stsci.edu/api/v0.1/panstarrs/dr2/mean.json"


def http_get(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": "SPHEREx-GapStudy/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def query_ztf_lc(ra, dec, radius_arcsec=2.0):
    """Query IRSA ZTF light curve service in CSV format, bin into 90-day epochs per band."""
    sr_deg = radius_arcsec / 3600.0
    params = urllib.parse.urlencode({
        "POS": f"CIRCLE {ra:.6f} {dec:.6f} {sr_deg:.6f}",
        "BAD_CATFLAGS_MASK": "32768",
        "FORMAT": "CSV",
    })
    txt = http_get(f"{ZTF_API}?{params}", timeout=60)
    lines = [l for l in txt.splitlines() if l.strip() and not l.startswith("#")]
    if len(lines) < 2:
        return {"n_raw": 0, "bands": {}}
    rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
    by_band = {}
    for r in rows:
        try:
            cat = int(r.get("catflags", "0") or 0)
            if cat != 0:
                continue
            mjd = float(r["mjd"])
            mag = float(r["mag"])
            err = float(r["magerr"])
            band = r.get("filtercode", "").strip()
            if not band or err <= 0 or err > 0.3:
                continue
            by_band.setdefault(band, []).append((mjd, mag, err))
        except Exception:
            continue

    out_bands = {}
    for band, pts in sorted(by_band.items()):
        pts.sort()
        mjds = np.array([p[0] for p in pts])
        mags = np.array([p[1] for p in pts])
        errs = np.array([p[2] for p in pts])
        # 90-day bins starting MJD 58178 (2018-03-01)
        bins = {}
        for mjd, mag, err in pts:
            bi = int(math.floor((mjd - 58178.0) / 90.0))
            bins.setdefault(bi, []).append((mjd, mag, err))
        epochs = []
        for bi in sorted(bins):
            arr = bins[bi]
            if len(arr) < 2:
                continue
            bm = np.array([x[1] for x in arr])
            be = np.array([x[2] for x in arr])
            bt = np.array([x[0] for x in arr])
            med = float(np.median(bm))
            mad = float(np.median(np.abs(bm - med))) + 1e-4
            keep = np.abs(bm - med) <= max(3.5 * 1.4826 * mad, 0.15)
            bm, be, bt = bm[keep], be[keep], bt[keep]
            if len(bm) == 0:
                continue
            w = 1.0 / (be * be + 0.01 ** 2)
            mu = float(np.sum(w * bm) / np.sum(w))
            emu = float(math.sqrt(1.0 / np.sum(w)))
            mjd_c = float(np.mean(bt))
            yr = 2000.0 + (mjd_c - 51544.5) / 365.25
            epochs.append({
                "mjd": round(mjd_c, 2), "year": round(yr, 3),
                "mag": round(mu, 4), "err": round(emu, 4), "n": int(len(bm)),
            })
        if epochs:
            emags = [e["mag"] for e in epochs]
            eyrs = [e["year"] for e in epochs]
            # Early (2018-2020), Mid (2022-2024.5), Late (2024.6+)
            e_early = [e["mag"] for e in epochs if e["year"] < 2020.5]
            e_mid = [e["mag"] for e in epochs if 2022.5 <= e["year"] <= 2024.6]
            e_late = [e["mag"] for e in epochs if e["year"] > 2024.6]
            out_bands[band] = {
                "n_raw": len(pts),
                "n_bins": len(epochs),
                "yr_min": round(min(eyrs), 2),
                "yr_max": round(max(eyrs), 2),
                "med_mag": round(float(np.median(emags)), 3),
                "amp_mag": round(max(emags) - min(emags), 3),
                "early_18_20": round(float(np.median(e_early)), 3) if e_early else None,
                "mid_22_24": round(float(np.median(e_mid)), 3) if e_mid else None,
                "late_25_26": round(float(np.median(e_late)), 3) if e_late else None,
                "epochs": epochs,
            }
    return {"n_raw": len(rows), "bands": out_bands}


def query_ps1(ra, dec, radius_arcsec=3.0):
    params = urllib.parse.urlencode({
        "ra": f"{ra:.6f}", "dec": f"{dec:.6f}",
        "radius": f"{radius_arcsec / 3600.0:.6f}",
        "pagesize": "5",
    })
    try:
        data = json.loads(http_get(f"{PS1_API}?{params}", timeout=25))
        rows = data.get("data", [])
        if not rows:
            return {}
        r = rows[0]
        out = {"objID": r.get("objID"), "nDetections": r.get("nDetections")}
        for b in ("g", "r", "i", "z", "y"):
            v = r.get(f"{b}MeanPSFMag")
            vk = r.get(f"{b}MeanKronMag")
            if v is not None and v > -900:
                out[f"{b}_psf"] = round(float(v), 3)
            if vk is not None and vk > -900:
                out[f"{b}_kron"] = round(float(vk), 3)
        if "i_psf" in out and "i_kron" in out:
            out["i_psf_minus_kron"] = round(out["i_psf"] - out["i_kron"], 3)
        return out
    except Exception as e:
        return {"error": str(e)[:100]}


def main():
    syn = json.loads((BASE / "step4_master_synthesis.json").read_text())
    results = {}
    for s in syn:
        if s["field"] != "NDF":
            continue
        print(f"Querying ZTF + PS1 DR2 for {s['slug']} ({s['short_name']})...", flush=True)
        ztf = query_ztf_lc(s["ra"], s["dec"], radius_arcsec=2.0)
        ps1 = query_ps1(s["ra"], s["dec"], radius_arcsec=3.0)
        results[s["slug"]] = {
            "designation": s["designation"], "short_name": s["short_name"],
            "ra": s["ra"], "dec": s["dec"], "z": s["z_lit"],
            "ps1": ps1, "ztf": ztf,
        }
        bstr = []
        for b, bd in ztf["bands"].items():
            bstr.append(
                f"{b}(n={bd['n_raw']}, {bd['yr_min']}->{bd['yr_max']}, amp={bd['amp_mag']:.2f}m, "
                f"18-20={bd['early_18_20']}, 22-24={bd['mid_22_24']}, 25+={bd['late_25_26']})"
            )
        print(f"  PS1: g={ps1.get('g_psf')} r={ps1.get('r_psf')} i={ps1.get('i_psf')} i_psf-kron={ps1.get('i_psf_minus_kron')}", flush=True)
        print(f"  ZTF: {' | '.join(bstr) if bstr else 'NO DATA'}", flush=True)

    (BASE / "step5b_ztf_ps1.json").write_text(json.dumps(results, indent=2))
    print(f"\nSaved {BASE / 'step5b_ztf_ps1.json'}", flush=True)


if __name__ == "__main__":
    main()
