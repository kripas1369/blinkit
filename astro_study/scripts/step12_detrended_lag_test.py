#!/usr/bin/env python3
"""
Step 12: Detrended ICCF test for the optical -> mid-IR dust lags.

Step 11 showed that a mock built from the optical driver at ZERO lag already gives
r_max ~ 0.96, the same as the real data. The high peak is therefore driven by the shared
secular trend (both series fade 2018-2024 and rise after 2024), not by reverberation.

Here both the ZTF g driver and the W1 mid-IR light curve are detrended with a low-order
polynomial in time (order 3, fit separately per series, in flux units), and then:
  (1) the nominal ICCF is computed on the residuals (real data),
  (2) a circular-shift empirical null is built on the residuals,
  (3) injection-recovery is run on mocks driven by the detrended optical residuals.

Outputs: step12_detrended_lag_test.json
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

DEG = 3
N_SHIFTS = 1000
N_INJ = 300
INJ_LAGS = [0.0, 100.0, 150.0, 200.0, 300.0, 400.0]
TARGETS = s11.TARGETS


def detrend(t: np.ndarray, y: np.ndarray, ref_t0: float) -> np.ndarray:
    x = (t - ref_t0) / 365.25
    coef = np.polyfit(x, y, DEG)
    return y - np.polyval(coef, x)


def nominal(t1, y1, t2, y2):
    r = s7.compute_iccf(t1, y1, t2, y2, s11.LAGS)
    tp, tc, rm = s7.iccf_peak_and_cent(s11.LAGS, r)
    return tp, tc, rm, r


def run_target(slug: str, rng: np.random.Generator):
    d = s11.load_target(slug)
    t0 = float(np.min(d["tg"]))
    tg, fg = d["tg"], d["fg"]
    t, f, ef = d["t"], d["f"], d["ef"]

    fg_r = detrend(tg, fg, t0)
    f_r = detrend(t, f, t0)

    tp, tc, rm, r_curve = nominal(tg, fg_r, t, f_r)
    # Also report the peak restricted to physical positive lags (MIR lags optical)
    pos = s11.LAGS > 0
    rpos = r_curve[pos]
    if np.any(np.isfinite(rpos)):
        i = int(np.nanargmax(rpos))
        tau_pos, r_pos = float(s11.LAGS[pos][i]), float(rpos[i])
    else:
        tau_pos, r_pos = float("nan"), float("nan")

    span = tg[-1] - tg[0]
    null_r = []
    for _ in range(N_SHIFTS):
        s = rng.uniform(0.0, span)
        t_wrap = tg[0] + np.mod(tg - tg[0] + s, span)
        o = np.argsort(t_wrap)
        # Detrend the shifted driver with the same polynomial so only timing changes
        fg_s = detrend(t_wrap[o], fg[o], t0)
        _, _, rm_s, _ = nominal(t_wrap[o], fg_s, t, f_r)
        if np.isfinite(rm_s):
            null_r.append(rm_s)
    null_r = np.asarray(null_r)

    inj = {}
    for tau_inj in INJ_LAGS:
        cents, rms = [], []
        std_g, std_f = float(np.std(fg_r)), float(np.std(f_r))
        A = std_f / std_g
        for _ in range(N_INJ):
            drv = np.interp(t - tau_inj, tg, fg_r)
            mock = A * drv + rng.normal(0.0, 0.3 * std_f, size=len(t)) + rng.normal(0.0, ef)
            _, tc_m, rm_m, _ = nominal(tg, fg_r, t, mock)
            if np.isfinite(tc_m):
                cents.append(tc_m)
                rms.append(rm_m)
        cents = np.asarray(cents)
        inj[str(int(tau_inj))] = {
            "tau_rec_median": round(float(np.median(cents)), 1),
            "tau_rec_p16": round(float(np.percentile(cents, 15.865)), 1),
            "tau_rec_p84": round(float(np.percentile(cents, 84.135)), 1),
            "r_max_median": round(float(np.median(rms)), 3),
        }

    return {
        "name": s11.TARGETS[slug][0],
        "z": s11.TARGETS[slug][1],
        "detrended_r_max": round(float(rm), 3),
        "detrended_tau_cent_obs": None if not np.isfinite(tc) else round(float(tc), 1),
        "detrended_tau_peak_obs": None if not np.isfinite(tp) else round(float(tp), 1),
        "positive_lag_peak": None if not np.isfinite(tau_pos) else {"tau": round(tau_pos, 1), "r": round(r_pos, 3)},
        "circular_null_r_max_median": round(float(np.median(null_r)), 3),
        "circular_null_r_max_p95": round(float(np.percentile(null_r, 95)), 3),
        "circular_null_r_max_p99": round(float(np.percentile(null_r, 99)), 3),
        "p_false_alarm_detrended": round(float(np.mean(null_r >= rm)), 4),
        "injection_detrended": inj,
        "iccf_lags": [float(x) for x in s11.LAGS[::2]],
        "iccf_r": [None if not np.isfinite(x) else round(float(x), 4) for x in r_curve[::2]],
    }


def main():
    rng = np.random.default_rng(20261129)
    out = {}
    for slug in TARGETS:
        print(f"\n=== {TARGETS[slug][0]} ({slug}) detrended (order {DEG}) ===", flush=True)
        res = run_target(slug, rng)
        out[slug] = res
        print(f"  detrended ICCF: r_max={res['detrended_r_max']} tau_cent={res['detrended_tau_cent_obs']} "
              f"(positive-lag peak {res['positive_lag_peak']})", flush=True)
        print(f"  circular null r_max median={res['circular_null_r_max_median']} "
              f"p95={res['circular_null_r_max_p95']} p99={res['circular_null_r_max_p99']} "
              f"-> false-alarm p={res['p_false_alarm_detrended']}", flush=True)
        for k, v in res["injection_detrended"].items():
            print(f"  inject {k:>4s} d -> recovered {v['tau_rec_median']} "
                  f"(16-84: {v['tau_rec_p16']}–{v['tau_rec_p84']}), mock r_max={v['r_max_median']}", flush=True)

    out_p = OUT_DIR / "step12_detrended_lag_test.json"
    out_p.write_text(json.dumps(out, indent=2))
    print(f"\nSaved {out_p}")


if __name__ == "__main__":
    main()
