"""
Step 9r: Independent checks of the 2MASS J175556 (WISEA J175556.84+654051.8) candidate.

Uses:
  1. SPHEREx D4_W1 / D6_W2 same-exposure differential light curves (from step9c, already run).
     Recomputes the 2025 -> 2026 change, a linear trend in 2026, the ensemble
     calibration drift, and the D4 - D6 colour at matched epochs.
  2. ZTF DR24 g/r/i light curve (IRSA, 2 arcsec cone). DR24 ends at MJD 60969 (2025.80):
     it cannot test the 2026 brightening, but it checks the optical 2025 state.
  3. NEOWISE-R single-exposure W1/W2 (IRSA TAP neowiser_p1bs_psd), 2014-2024.5:
     the mid-IR pre-SPHEREx baseline and its scatter.

Raw downloads are cached in astro_study/results/raw/ so the script can be re-run offline.
Output: astro_study/results/step9r_j175556_independent_check.json

No new detection statistic is defined here. This is a consistency check of the
existing candidate, not a discovery test.
"""
from __future__ import annotations

import csv
import json
import math
import statistics as st
import subprocess
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results"
RAW = RESULTS / "raw"
RAW.mkdir(parents=True, exist_ok=True)

RA, DEC = 268.986862, 65.681089
ZTF_CSV = RAW / "ztf_dr24_j175556.csv"
NEOWISE_CSV = RAW / "neowise_j175556.csv"
STEP9C = RESULTS / "step9c_j175556_followup.json"
OUT = RESULTS / "step9r_j175556_independent_check.json"


def mjd_to_year(mjd: float) -> float:
    return 2000.0 + (mjd - 51544.5) / 365.25


def fetch_ztf() -> None:
    if ZTF_CSV.exists() and ZTF_CSV.stat().st_size > 1000:
        return
    url = (
        "https://irsa.ipac.caltech.edu/cgi-bin/ZTF/nph_light_curves"
        f"?POS=CIRCLE+{RA}+{DEC}+0.0006&BANDNAME=g,r,i&FORMAT=csv"
    )
    subprocess.run(["curl", "-s", "--max-time", "170", url, "-o", str(ZTF_CSV)], check=True)


def fetch_neowise() -> None:
    if NEOWISE_CSV.exists() and NEOWISE_CSV.stat().st_size > 1000:
        return
    query = (
        "SELECT mjd, w1mpro, w1sigmpro, w2mpro, w2sigmpro, qual_frame, ph_qual, cc_flags "
        "FROM neowiser_p1bs_psd WHERE 1=CONTAINS(POINT('ICRS',ra,dec),"
        f"CIRCLE('ICRS',{RA},{DEC},0.0008)) AND w1mpro IS NOT NULL"
    )
    subprocess.run(
        [
            "curl", "-s", "--max-time", "170",
            "https://irsa.ipac.caltech.edu/TAP/sync",
            "--data-urlencode", "REQUEST=doQuery",
            "--data-urlencode", "LANG=ADQL",
            "--data-urlencode", "FORMAT=csv",
            "--data-urlencode", f"QUERY={query}",
            "-o", str(NEOWISE_CSV),
        ],
        check=True,
    )


def ztf_analysis() -> dict:
    rows = list(csv.DictReader(open(ZTF_CSV)))
    mjds = [float(r["mjd"]) for r in rows]
    out: dict = {
        "n_detections": len(rows),
        "mjd_min": min(mjds),
        "mjd_max": max(mjds),
        "year_max": round(mjd_to_year(max(mjds)), 3),
        "note": "DR24 light curve ends before 2026: no optical test of the 2026 brightening.",
    }
    by = defaultdict(list)  # (band, year-quarter) -> (mag, err)
    for r in rows:
        if r["catflags"] != "0" or not r["mag"] or not r["magerr"]:
            continue
        m, e = float(r["mag"]), float(r["magerr"])
        if e > 0.2:
            continue
        yr = mjd_to_year(float(r["mjd"]))
        by[(r["filtercode"], round(yr * 4) / 4)].append((m, e))

    for band in ("zg", "zr", "zi"):
        pre = []  # 2018 to 2024.99
        dip = []  # 2025.0 - 2025.8
        for (b, yq), v in by.items():
            if b != band:
                continue
            ms = [x[0] for x in v]
            if yq < 2025.0:
                pre.extend(ms)
            else:
                w = [1 / x[1] ** 2 for x in v]
                wm = sum(x[0] * wi for x, wi in zip(v, w)) / sum(w)
                dip.append((yq, round(wm, 3), len(ms)))
        base = st.median(pre)
        out[band] = {
            "baseline_median_pre2025": round(base, 3),
            "baseline_sd_pre2025": round(st.pstdev(pre), 3),
            "quarters_2025": [
                {"year": yq, "wmean": wm, "n": n, "minus_baseline": round(wm - base, 3)}
                for yq, wm, n in sorted(dip)
            ],
        }
    return out


def neowise_analysis() -> dict:
    rows = [r for r in csv.DictReader(open(NEOWISE_CSV)) if r["w1mpro"] and r["w2mpro"]]
    rows = [
        r for r in rows
        if r["ph_qual"][:1] in ("A", "B") and r["cc_flags"] == "0000"
    ]
    by = defaultdict(lambda: {"w1": [], "w2": []})
    for r in rows:
        k = round(mjd_to_year(float(r["mjd"])) * 2) / 2
        by[k]["w1"].append(float(r["w1mpro"]))
        by[k]["w2"].append(float(r["w2mpro"]))
    halfyears = []
    for k in sorted(by):
        a, b = by[k]["w1"], by[k]["w2"]
        if len(a) < 5:
            continue
        halfyears.append(
            {
                "year": k,
                "n": len(a),
                "w1_median": round(st.median(a), 3),
                "w2_median": round(st.median(b), 3),
                "w1_minus_w2": round(st.median(a) - st.median(b), 3),
            }
        )
    w1 = [h["w1_median"] for h in halfyears]
    wc = [h["w1_minus_w2"] for h in halfyears]
    return {
        "n_rows_quality_cut": len(rows),
        "halfyear_bins": halfyears,
        "w1_mean_2014_2024": round(float(np.mean(w1)), 3),
        "w1_sd_halfyear_medians": round(float(np.std(w1, ddof=1)), 3),
        "w1_range": [min(w1), max(w1)],
        "w1_minus_w2_mean": round(float(np.mean(wc)), 3),
        "w1_minus_w2_sd": round(float(np.std(wc, ddof=1)), 3),
    }


def spherex_analysis() -> dict:
    d = json.load(open(STEP9C))["differential"]["bands"]
    out: dict = {}
    for band in ("D4_W1", "D6_W2"):
        eps = d[band]["epochs"]
        e25 = [e for e in eps if e["year"] < 2026.0]
        e26 = [e for e in eps if e["year"] >= 2026.0]
        yrs = np.array([e["year"] for e in eps])
        mags = np.array([e["m_diff"] for e in eps])
        errs = np.array([e["e_diff"] for e in eps])
        e26y = np.array([e["year"] for e in e26])
        e26m = np.array([e["m_diff"] for e in e26])
        e26e = np.array([e["e_diff"] for e in e26])
        slope, icpt = np.polyfit(e26y, e26m, 1, w=1 / e26e)
        w25 = 1 / np.array([e["e_diff"] ** 2 for e in e25])
        m25 = float(np.sum(w25 * np.array([e["m_diff"] for e in e25])) / np.sum(w25))
        e25m = float(1 / math.sqrt(np.sum(w25)))
        w26 = 1 / e26e ** 2
        m26 = float(np.sum(w26 * e26m) / np.sum(w26))
        e26m_err = float(1 / math.sqrt(np.sum(w26)))
        out[band] = {
            "epochs": [
                {"year": float(y), "m_diff": float(m), "e_diff": float(e)}
                for y, m, e in zip(yrs, mags, errs)
            ],
            "mean_2025": round(m25, 4),
            "err_2025": round(e25m, 4),
            "mean_2026": round(m26, 4),
            "err_2026": round(e26m_err, 4),
            "change_2026_minus_2025": round(m26 - m25, 4),
            "change_sigma": round((m26 - m25) / math.hypot(e25m, e26m_err), 2),
            "linear_slope_2026_mag_per_yr": round(float(slope), 3),
            "ensemble_zp_drift_2026_minus_2025": d[band]["summary"][
                "star_ensemble_drift_2026_minus_2025"
            ],
            "ref_star_rms": d[band]["ref_star_rms"],
            "n_matched_exposures": d[band]["n_matched_exposures"],
        }
    # D4 - D6 colour at the closest epoch pairs (within 0.05 yr)
    d4 = out["D4_W1"]["epochs"]
    d6 = out["D6_W2"]["epochs"]
    colours = []
    for a in d4:
        best = min(d6, key=lambda b: abs(b["year"] - a["year"]))
        if abs(best["year"] - a["year"]) <= 0.05:
            colours.append(
                {
                    "year_d4": a["year"],
                    "year_d6": best["year"],
                    "w1_minus_w2": round(a["m_diff"] - best["m_diff"], 3),
                    "err": round(math.hypot(a["e_diff"], best["e_diff"]), 3),
                }
            )
    out["colour_matched_epochs"] = colours
    return out


def main() -> None:
    fetch_ztf()
    fetch_neowise()
    res = {
        "target": {"ra": RA, "dec": DEC, "name": "WISEA J175556.84+654051.8 / 2MASS J17555685+6540522"},
        "spherex": spherex_analysis(),
        "ztf_dr24": ztf_analysis(),
        "neowise": neowise_analysis(),
    }
    OUT.write_text(json.dumps(res, indent=2))
    print(json.dumps(
        {
            "spherex_D4_change_2026_minus_2025": (
                res["spherex"]["D4_W1"]["change_2026_minus_2025"],
                res["spherex"]["D4_W1"]["change_sigma"],
            ),
            "spherex_D6_change_2026_minus_2025": (
                res["spherex"]["D6_W2"]["change_2026_minus_2025"],
                res["spherex"]["D6_W2"]["change_sigma"],
            ),
            "neowise_w1_mean_2014_2024": res["neowise"]["w1_mean_2014_2024"],
            "neowise_w1_sd": res["neowise"]["w1_sd_halfyear_medians"],
            "ztf_dr24_year_max": res["ztf_dr24"]["year_max"],
        },
        indent=2,
    ))


if __name__ == "__main__":
    main()
