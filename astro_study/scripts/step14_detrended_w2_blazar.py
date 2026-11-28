#!/usr/bin/env python3
"""
Step 14: Cubic-detrended ICCF for W2 (4.6 um; NEOWISE + SPHEREx D6) for the four
headline targets, and the same detrended test for the blazar control 7C 1757+6536
(W1 and W2). Uses the exact Step 7 ICCF/FR-RSS code and Step 7 light-curve construction.
Outputs: step14_detrended_w2_blazar.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

OUT_DIR = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
sys.path.insert(0, str(OUT_DIR))
import step7_dust_lag_iccf as s7  # noqa: E402
import step11_lag_significance as s11  # noqa: E402

ZP = {"W1": -0.042, "W2": -0.039}
SPX_KEY = {"W1": "D4_W1", "W2": "D6_W2"}
NEO_KEY = {"W1": ("w1", "ew1"), "W2": ("w2", "ew2")}
TARGETS = dict(s11.TARGETS)
TARGETS["ndf_j175723"] = ("7C 1757+6536 (BL Lac control)", 1.6446)
DEG = 3
N_SHIFTS = 1000
N_INJ = 200
INJ = [0.0, 100.0, 200.0, 300.0]
FRRSS_TRIALS = 1000


def load(slug: str, band: str):
    ztf = json.loads((OUT_DIR / "step5b_ztf_ps1.json").read_text())[slug]["ztf"]["bands"]
    neo_all = json.loads((OUT_DIR / "neowise_lcs.json").read_text())
    synth = json.loads((OUT_DIR / "step4_master_synthesis.json").read_text())
    desig = next(r["designation"] for r in synth if r["slug"] == slug)
    neo = neo_all[desig]
    sph = json.loads((OUT_DIR / "spherex" / f"{slug}.json").read_text())
    g = ztf["zg"]["epochs"]
    tg = np.array([s7.mjd_from_year(e["year"]) for e in g], dtype=float)
    mg = np.array([e["mag"] for e in g], dtype=float)
    eg = np.array([max(e["err"], 0.015) for e in g], dtype=float)
    fg = s7.mag_to_mjy(mg, "zg")
    efg = s7.magerr_to_mjyerr(mg, eg, "zg")
    mk, ek = NEO_KEY[band]
    sel = [e for e in neo if e["year"] >= 2017.0 and e.get(mk) is not None]
    t_neo = np.array([e["mjd"] for e in sel], dtype=float)
    m_neo = np.array([e[mk] for e in sel], dtype=float)
    e_neo = np.array([max(e.get(ek) or 0.02, 0.02) for e in sel], dtype=float)
    sp = [e for e in sph["light_curves"][SPX_KEY[band]] if e.get("vega_mag") is not None]
    t_sph = np.array([e["mjd"] for e in sp], dtype=float)
    m_sph = np.array([e["vega_mag"] - ZP[band] for e in sp], dtype=float)
    e_sph = np.array([max(e.get("vega_err") or 0.03, 0.03) for e in sp], dtype=float)
    t = np.concatenate([t_neo, t_sph])
    m = np.concatenate([m_neo, m_sph])
    e = np.concatenate([e_neo, e_sph])
    o = np.argsort(t)
    t, m, e = t[o], m[o], e[o]
    return dict(tg=tg, fg=fg, efg=efg, t=t, f=s7.mag_to_mjy(m, band), ef=s7.magerr_to_mjyerr(m, e, band), band=band)


def detrend(t, y, t0, deg=DEG):
    x = (t - t0) / 365.25
    return y - np.polyval(np.polyfit(x, y, deg), x)


def nominal(t1, y1, t2, y2):
    r = s7.compute_iccf(t1, y1, t2, y2, s11.LAGS)
    tp, tc, rm = s7.iccf_peak_and_cent(s11.LAGS, r)
    return tc, rm


def run(slug: str, band: str, rng):
    d = load(slug, band)
    t0 = float(d["tg"].min())
    tg, fg_r = d["tg"], detrend(d["tg"], d["fg"], t0)
    t, f_r = d["t"], detrend(d["t"], d["f"], t0)
    tc, rm = nominal(tg, fg_r, t, f_r)

    span = tg[-1] - tg[0]
    nulls = []
    for _ in range(N_SHIFTS):
        s = rng.uniform(0.0, span)
        tw = tg[0] + np.mod(tg - tg[0] + s, span)
        o = np.argsort(tw)
        _, rms = nominal(tw[o], detrend(tw[o], d["fg"][o], t0), t, f_r)
        if np.isfinite(rms):
            nulls.append(rms)
    nulls = np.asarray(nulls)

    res_frrss = s7.run_fr_rss(tg, fg_r, d["efg"], t, f_r, d["ef"], s11.LAGS, n_trials=FRRSS_TRIALS, seed=11)

    inj = {}
    sa = float(np.std(f_r)) / float(np.std(fg_r))
    for tau in INJ:
        cs = []
        for _ in range(N_INJ):
            drv = np.interp(t - tau, tg, fg_r)
            mock = sa * drv + rng.normal(0.0, 0.3 * float(np.std(f_r)), size=len(t)) + rng.normal(0.0, d["ef"])
            c, _ = nominal(tg, fg_r, t, mock)
            if np.isfinite(c):
                cs.append(c)
        cs = np.asarray(cs)
        inj[str(int(tau))] = {"median": round(float(np.median(cs)), 1),
                              "p16": round(float(np.percentile(cs, 15.865)), 1),
                              "p84": round(float(np.percentile(cs, 84.135)), 1)}
    return {
        "band": band,
        "r_max": round(float(rm), 3),
        "tau_cent_obs_nominal": None if not np.isfinite(tc) else round(float(tc), 1),
        "frrss_tau_cent_med_obs": res_frrss.get("tau_cent_med"),
        "frrss_err_lo_obs": res_frrss.get("tau_cent_err_lo"),
        "frrss_err_hi_obs": res_frrss.get("tau_cent_err_hi"),
        "frrss_n_valid": res_frrss.get("n_valid_trials"),
        "circular_null_p99": round(float(np.percentile(nulls, 99)), 3),
        "p_false_alarm": round(float(np.mean(nulls >= rm)), 4),
        "injection": inj,
    }


def main():
    rng = np.random.default_rng(20261130)
    out = {}
    for slug, (name, z) in TARGETS.items():
        out[slug] = {"name": name, "z": z}
        for band in ("W1", "W2"):
            r = run(slug, band, rng)
            zc = 1.0 + z
            if r["frrss_tau_cent_med_obs"] is not None:
                r["frrss_tau_rest"] = round(r["frrss_tau_cent_med_obs"] / zc, 1)
                r["frrss_err_rest"] = [round(r["frrss_err_lo_obs"] / zc, 1), round(r["frrss_err_hi_obs"] / zc, 1)]
            out[slug][band] = r
            print(f"{name} {band}: r={r['r_max']} tau_obs(nom)={r['tau_cent_obs_nominal']} "
                  f"FR/RSS={r['frrss_tau_cent_med_obs']} (-{r['frrss_err_lo_obs']}/+{r['frrss_err_hi_obs']}) "
                  f"rest={r.get('frrss_tau_rest')} FAP={r['p_false_alarm']} inj={ {k: v['median'] for k, v in r['injection'].items()} }",
                  flush=True)
    p = OUT_DIR / "step14_detrended_w2_blazar.json"
    p.write_text(json.dumps(out, indent=2))
    print(f"Saved {p}")


if __name__ == "__main__":
    main()
