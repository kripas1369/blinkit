#!/usr/bin/env python3
"""
Step 15: Build the CORRECTED (cubic-detrended) lag summary used for all paper outputs.

For each target and band (W1, W2):
  - nominal detrended ICCF curve (lags -400..900 d, 10-d grid) -> plotted in Figures
  - FR/RSS centroid posterior (1,000 trials, from Step 14) -> tau_cent_med, errors
  - observed-frame -> rest-frame conversion with (1+z)
  - Lyu+2019 total-light prediction, using the PUBLISHED normalization:
        tau_W1 = 10^2.10 * (L_AGN,SED / 1e11 Lsun)^0.47 days  (rest frame)
    with L_AGN,SED approximated by 9 x L5100_total (Step 7 physics table; includes host).

Output: step15_detrended_summary.json, in the same schema as
step7_dust_lag_iccf.json['<slug>']['iccf'][band]['combined_neo_spherex'] so it can
replace those entries directly.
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
import step14_detrended_w2_blazar as s14  # noqa: E402

L_SUN_CGS = 3.828e33
C_PC_PER_DAY = s7.C_PC_PER_DAY


def main():
    frr = json.loads((OUT_DIR / "step14_detrended_w2_blazar.json").read_text())
    s7phys = json.loads((OUT_DIR / "step7b_physics_table.json").read_text())
    s7full = json.loads((OUT_DIR / "step7_dust_lag_iccf.json").read_text())
    out = {}
    for slug, (name, z) in s14.TARGETS.items():
        d_lc = {}
        for band in ("W1", "W2"):
            d = s14.load(slug, band)
            t0 = float(d["tg"].min())
            fg_r = s14.detrend(d["tg"], d["fg"], t0)
            f_r = s14.detrend(d["t"], d["f"], t0)
            r = s7.compute_iccf(d["tg"], fg_r, d["t"], f_r, s11.LAGS)
            tp, tc_nom, rm = s7.iccf_peak_and_cent(s11.LAGS, r)
            rec = frr[slug][band]
            tc = rec["frrss_tau_cent_med_obs"]
            elo, ehi = rec["frrss_err_lo_obs"], rec["frrss_err_hi_obs"]
            zc = 1.0 + z
            entry = {
                "method": "cubic-detrended (order 3), FR/RSS 1000 trials, NEOWISE+SPHEREx",
                "tau_cent_med": tc,
                "tau_cent_err_lo": elo,
                "tau_cent_err_hi": ehi,
                "tau_cent_nom_detrended": None if not np.isfinite(tc_nom) else round(float(tc_nom), 1),
                "r_max_nom": round(float(rm), 3),
                "p_false_alarm_circular": rec["p_false_alarm"],
                "tau_rest_days": round(tc / zc, 1) if tc is not None else None,
                "tau_rest_err_lo": round(elo / zc, 1) if elo is not None else None,
                "tau_rest_err_hi": round(ehi / zc, 1) if ehi is not None else None,
                "r_dust_pc": round(tc / zc * C_PC_PER_DAY, 4) if tc is not None else None,
                "r_dust_err_lo_pc": round(elo / zc * C_PC_PER_DAY, 4) if elo is not None else None,
                "r_dust_err_hi_pc": round(ehi / zc * C_PC_PER_DAY, 4) if ehi is not None else None,
                "iccf_lags": [float(x) for x in s11.LAGS[::2]],
                "iccf_r": [None if not np.isfinite(x) else round(float(x), 4) for x in r[::2]],
            }
            d_lc[band] = entry
        # Lyu+2019 total-light prediction (published normalization)
        phys = s7full[slug]["physics"]
        lbol_tot = 10.0 ** phys["log10_Lbol_tot_erg_s"] if phys.get("log10_Lbol_tot_erg_s") is not None else None
        pred_rest = (10.0 ** 2.10) * (lbol_tot / (1e11 * L_SUN_CGS)) ** 0.47 if lbol_tot else None
        out[slug] = {
            "name": name,
            "z": z,
            "lyu19_pred_tau_W1_rest_days_total_light": None if pred_rest is None else round(pred_rest, 1),
            "lyu19_pred_tau_W1_obs_days": None if pred_rest is None else round(pred_rest * zc, 1),
            "W1": d_lc["W1"],
            "W2": d_lc["W2"],
        }
        print(f"{name:32s} W1 rest={d_lc['W1']['tau_rest_days']} (-{d_lc['W1']['tau_rest_err_lo']}/+{d_lc['W1']['tau_rest_err_hi']}) "
              f"r={d_lc['W1']['r_max_nom']} FAP={d_lc['W1']['p_false_alarm_circular']} | "
              f"W2 rest={d_lc['W2']['tau_rest_days']} r={d_lc['W2']['r_max_nom']} FAP={d_lc['W2']['p_false_alarm_circular']} | "
              f"Lyu19 total-light pred={out[slug]['lyu19_pred_tau_W1_rest_days_total_light']} d", flush=True)

    p = OUT_DIR / "step15_detrended_summary.json"
    p.write_text(json.dumps(out, indent=2))
    print(f"Saved {p}")


if __name__ == "__main__":
    main()
