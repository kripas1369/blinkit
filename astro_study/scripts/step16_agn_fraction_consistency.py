#!/usr/bin/env python3
"""
Step 16: Self-consistency of the Lyu+2019 dust-lag relation with each target's own optical variability.

For each CL-AGN, the measured rest-frame W1/W2 lag tau is inverted through the published Lyu+2019 relation
    log tau_W1 = 2.10 + 0.47 * log(L_SED / 1e11 Lsun),   L_SED = 9 * L_5100
    log tau_W2 = 2.20 + 0.45 * log(L_SED / 1e11 Lsun)
(1e11 Lsun = 10^44.583 erg/s) to give the implied AGN share f = L_5100,AGN / L_5100,total_highstate.

Physical bracket (high-state epoch used by step 7):
    L_var  = 4 pi d^2 nu F_var,   F_var = F_high - F_low  (AGN variable part)
    L_tot  = high-state total 5100 A light (host included)
    The AGN high-state light must satisfy L_var <= L_AGN <= L_tot, so f must lie in [L_var/L_tot, 1].
A lag-implied f below L_var/L_tot means the lag is too short for the observed variability amplitude.

Inputs : step7_dust_lag_iccf.json (physics: log10_L5100_tot/var), step15_detrended_summary.json (lags).
Outputs: step16_agn_fraction_consistency.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

OUT_DIR = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
N_MC = 40000
SEED = 42
LOG_1E11_LSUN = 44.583  # erg/s


def lyu_intercept_slope(band: str) -> tuple[float, float]:
    return (2.10, 0.47) if band == "W1" else (2.20, 0.45)


def run():
    s7 = json.loads((OUT_DIR / "step7_dust_lag_iccf.json").read_text())
    s15 = json.loads((OUT_DIR / "step15_detrended_summary.json").read_text())
    rng = np.random.default_rng(SEED)
    results = {}
    for slug in ("ndf_j174727", "ndf_j175824"):
        ph = s7[slug]["physics"]
        l_tot = float(ph["log10_L5100_tot_erg_s"])
        l_var = float(ph["log10_L5100_var_erg_s"])
        bracket_lo = 10 ** (l_var - l_tot)  # L_var / L_tot
        results[slug] = {"log10_L5100_tot": l_tot, "log10_L5100_var": l_var,
                         "L_var_over_L_tot": round(bracket_lo, 3), "bands": {}}
        for band in ("W1", "W2"):
            a, b = lyu_intercept_slope(band)
            c = s15[slug][band]
            tau, lo, hi = c["tau_rest_days"], c["tau_rest_err_lo"], c["tau_rest_err_hi"]
            # asymmetric-error Monte Carlo of the measured rest-frame lag
            z = rng.standard_normal(N_MC)
            tau_mc = np.clip(np.where(z < 0, tau + z * lo, tau + z * hi), 1.0, None)
            log_l_sed_tot = l_tot + np.log10(9.0) - LOG_1E11_LSUN
            pred_tot = 10 ** (a + b * log_l_sed_tot)
            # lag-implied AGN share f: log10 f = (log10 tau - a)/b - log10(L_SED,tot/1e11)
            log_f = (np.log10(tau_mc) - a) / b - log_l_sed_tot
            f = 10 ** log_f
            p16, p50, p84 = np.percentile(f, [16, 50, 84])
            frac_consistent = float(np.mean(f >= bracket_lo))
            results[slug]["bands"][band] = {
                "tau_rest_days": tau, "tau_err_lo": lo, "tau_err_hi": hi,
                "pred_tot_days": round(float(pred_tot), 1),
                "f_implied_median": round(float(p50), 3),
                "f_implied_16": round(float(p16), 3),
                "f_implied_84": round(float(p84), 3),
                "f_allowed_range": [round(bracket_lo, 3), 1.0],
                "fraction_of_MC_consistent_with_bracket": round(frac_consistent, 3),
            }
    out = OUT_DIR / "step16_agn_fraction_consistency.json"
    out.write_text(json.dumps(results, indent=2))
    for slug, r in results.items():
        print(slug, "L_var/L_tot =", r["L_var_over_L_tot"])
        for band, b in r["bands"].items():
            print(f"  {band}: tau={b['tau_rest_days']} pred_tot={b['pred_tot_days']} "
                  f"f_implied={b['f_implied_median']} (+{b['f_implied_84']-b['f_implied_median']:.2f}/"
                  f"-{b['f_implied_median']-b['f_implied_16']:.2f}) allowed>={r['L_var_over_L_tot']} "
                  f"MC-consistent={b['fraction_of_MC_consistent_with_bracket']}")
    print("saved", out)


if __name__ == "__main__":
    run()
