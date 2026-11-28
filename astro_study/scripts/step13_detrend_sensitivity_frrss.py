#!/usr/bin/env python3
"""
Step 13: (a) Sensitivity of the detrended W1 lag to the polynomial order (2, 3, 4),
and (b) FR/RSS (Peterson+1998) uncertainties on the detrended W1 lags, using the exact
Step 7 run_fr_rss routine. Outputs: step13_detrend_sensitivity_frrss.json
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

ORDERS = [2, 3, 4]
FRRSS_TRIALS = 1000
FRRSS_TARGETS = ["ndf_j174727", "ndf_j175824"]


def detrend(t, y, t0, deg):
    x = (t - t0) / 365.25
    coef = np.polyfit(x, y, deg)
    return y - np.polyval(coef, x)


def main():
    out = {}
    for slug, (name, z) in s11.TARGETS.items():
        d = s11.load_target(slug)
        t0 = float(np.min(d["tg"]))
        sens = {}
        for deg in ORDERS:
            fg_r = detrend(d["tg"], d["fg"], t0, deg)
            f_r = detrend(d["t"], d["f"], t0, deg)
            r = s7.compute_iccf(d["tg"], fg_r, d["t"], f_r, s11.LAGS)
            tp, tc, rm = s7.iccf_peak_and_cent(s11.LAGS, r)
            sens[f"deg{deg}"] = {
                "r_max": round(float(rm), 3),
                "tau_cent_obs": round(float(tc), 1),
                "tau_rest": round(float(tc) / (1.0 + z), 1),
            }
        print(f"{name}: " + " | ".join(f"{k}: r={v['r_max']} tau_obs={v['tau_cent_obs']}" for k, v in sens.items()), flush=True)

        frrss = None
        if slug in FRRSS_TARGETS:
            fg_r = detrend(d["tg"], d["fg"], t0, 3)
            f_r = detrend(d["t"], d["f"], t0, 3)
            res = s7.run_fr_rss(d["tg"], fg_r, d["efg"], d["t"], f_r, d["ef"], s11.LAGS,
                                n_trials=FRRSS_TRIALS, seed=7)
            frrss = {
                "tau_cent_nom_obs": res.get("tau_cent_nom"),
                "tau_cent_med_obs": res.get("tau_cent_med"),
                "err_lo_obs": res.get("tau_cent_err_lo"),
                "err_hi_obs": res.get("tau_cent_err_hi"),
                "r_max_nom": res.get("r_max_nom"),
                "p_positive_lag": res.get("p_positive_lag"),
                "n_valid": res.get("n_valid_trials"),
            }
            print(f"   FR/RSS detrended W1: {frrss}", flush=True)
        out[slug] = {"name": name, "z": z, "order_sensitivity": sens, "frrss_detrended_W1": frrss}

    p = OUT_DIR / "step13_detrend_sensitivity_frrss.json"
    p.write_text(json.dumps(out, indent=2))
    print(f"Saved {p}")


if __name__ == "__main__":
    main()
