#!/usr/bin/env python3
"""
Step 11: Significance and robustness tests for the optical -> mid-IR dust lags (Step 7).

Re-uses the exact Step 7 ICCF code (compute_iccf, iccf_peak_and_cent, mag_to_mjy,
magerr_to_mjyerr, mjd_from_year) and the exact Step 7 light-curve construction, so
every test is directly comparable to the headline numbers.

Test A (empirical null, real data):
    Circularly shift the real ZTF g driver by a random offset (wrapping the 2018.3-2025.8
    span), keep the real NEOWISE+SPHEREx mid-IR light curve untouched, and record the
    global ICCF maximum r_max and its lag. This preserves both light-curve shapes,
    trends and sampling, and destroys only the physical link. The fraction of shifts
    with r_max >= r_obs is the empirical false-alarm probability for the observed peak.

Test B (injection-recovery with real sampling):
    Build mock mid-IR light curves that respond to the REAL ZTF driver with a known
    lag tau_inj (F_mir(t) = mean + A*(F_g(t - tau_inj) - mean_g) + stochastic term
    + observational noise at the real epochs and errors). Run the same nominal ICCF and
    measure the recovered centroid lag. This gives the bias and scatter of the pipeline
    for each target's real sampling, which is the honest uncertainty to quote.

Outputs: step11_lag_significance.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

OUT_DIR = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
sys.path.insert(0, str(OUT_DIR))
import step7_dust_lag_iccf as s7  # noqa: E402

ZP_NDF_W1 = -0.042  # identical to Step 7
LAGS = np.arange(-400.0, 905.0, 10.0)
TARGETS = {
    "ndf_j174727": ("RX J1747.4+6626", 0.141965),
    "ndf_j175824": ("RX J17584+6531", 0.3261),
    "ndf_j180328": ("QSO B1803+6737", 0.134339),
    "ndf_j175445": ("2MASX J17544579+6623498", 0.0873),
}
N_SHIFTS = 1000
N_INJ = 300
INJ_LAGS = [0.0, 100.0, 150.0, 200.0, 311.0, 400.0, 600.0]


def load_target(slug: str):
    """Rebuild the exact Step 7 W1 combined (NEOWISE + SPHEREx) and ZTF g series."""
    ztf = json.loads((OUT_DIR / "step5b_ztf_ps1.json").read_text())[slug]["ztf"]["bands"]
    neo_all = json.loads((OUT_DIR / "neowise_lcs.json").read_text())
    synth = json.loads((OUT_DIR / "step4_master_synthesis.json").read_text())
    desig = next(r["designation"] for r in synth if r["slug"] == slug)
    neo_eps = neo_all[desig]
    sph = json.loads((OUT_DIR / "spherex" / f"{slug}.json").read_text())

    g_eps = ztf["zg"]["epochs"]
    tg = np.array([s7.mjd_from_year(e["year"]) for e in g_eps], dtype=float)
    mg = np.array([e["mag"] for e in g_eps], dtype=float)
    eg = np.array([max(e["err"], 0.015) for e in g_eps], dtype=float)
    fg = s7.mag_to_mjy(mg, "zg")
    efg = s7.magerr_to_mjyerr(mg, eg, "zg")

    t_neo = np.array([e["mjd"] for e in neo_eps if e["year"] >= 2017.0 and e.get("w1") is not None], dtype=float)
    m_neo = np.array([e["w1"] for e in neo_eps if e["year"] >= 2017.0 and e.get("w1") is not None], dtype=float)
    e_neo = np.array([max(e.get("ew1") or 0.02, 0.02) for e in neo_eps if e["year"] >= 2017.0 and e.get("w1") is not None], dtype=float)
    sph_eps = sph["light_curves"]["D4_W1"]
    t_sph = np.array([e["mjd"] for e in sph_eps if e.get("vega_mag") is not None], dtype=float)
    m_sph = np.array([e["vega_mag"] - ZP_NDF_W1 for e in sph_eps if e.get("vega_mag") is not None], dtype=float)
    e_sph = np.array([max(e.get("vega_err") or 0.03, 0.03) for e in sph_eps if e.get("vega_mag") is not None], dtype=float)

    t_all = np.concatenate([t_neo, t_sph])
    m_all = np.concatenate([m_neo, m_sph])
    e_all = np.concatenate([e_neo, e_sph])
    o = np.argsort(t_all)
    t_all, m_all, e_all = t_all[o], m_all[o], e_all[o]
    f_all = s7.mag_to_mjy(m_all, "W1")
    ef_all = s7.magerr_to_mjyerr(m_all, e_all, "W1")
    return dict(tg=tg, fg=fg, efg=efg, t=t_all, f=f_all, ef=ef_all)


def nominal_iccf(t1, y1, t2, y2):
    r = s7.compute_iccf(t1, y1, t2, y2, LAGS)
    tp, tc, rm = s7.iccf_peak_and_cent(LAGS, r)
    return tp, tc, rm


def test_null_circular_shift(d: dict, rng: np.random.Generator):
    tg, fg = d["tg"], d["fg"]
    span = tg[-1] - tg[0]
    t_obs = d["t"]
    f_obs, ef_obs = d["f"], d["ef"]
    tp_obs, tc_obs, rm_obs = nominal_iccf(tg, fg, t_obs, f_obs)
    rmaxes, cents = [], []
    for _ in range(N_SHIFTS):
        s = rng.uniform(0.0, span)  # full circular shift of the optical driver
        t_wrap = tg[0] + np.mod(tg - tg[0] + s, span)
        o = np.argsort(t_wrap)
        _, tc, rm = nominal_iccf(t_wrap[o], fg[o], t_obs, f_obs)
        if np.isfinite(rm):
            rmaxes.append(rm)
            cents.append(tc)
    rmaxes = np.asarray(rmaxes)
    p_fa = float(np.mean(rmaxes >= rm_obs))
    return {
        "r_max_obs": round(float(rm_obs), 3),
        "tau_cent_obs_nominal": None if not np.isfinite(tc_obs) else round(float(tc_obs), 1),
        "null_r_max_median": round(float(np.median(rmaxes)), 3),
        "null_r_max_p95": round(float(np.percentile(rmaxes, 95)), 3),
        "null_r_max_p99": round(float(np.percentile(rmaxes, 99)), 3),
        "p_false_alarm_rmax": round(p_fa, 4),
        "n_null": int(len(rmaxes)),
    }


def mock_mir(d: dict, tau_inj: float, rng: np.random.Generator, kind: str):
    """kind='lagged': respond to real ZTF driver with lag tau_inj; 'null': independent."""
    tg, fg, t, f, ef = d["tg"], d["fg"], d["t"], d["f"], d["ef"]
    mean_f = float(np.mean(f))
    std_g = float(np.std(fg))
    std_f = float(np.std(f))
    A = std_f / std_g  # flux-to-flux response of unit amplitude (1:1 variance match)
    if kind == "lagged":
        drv = np.interp(t - tau_inj, tg, fg)
        resp = A * (drv - np.mean(fg))
        # stochastic, intrinsically uncorrelated mid-IR component: 30% of the observed rms
        eta = rng.normal(0.0, 0.3 * std_f, size=len(t))
        base = mean_f + resp + eta
    else:
        # independent smooth stochastic process with the same rms and a 150-d timescale
        base = mean_f + _ou_on_times(t, 150.0, std_f, rng)
    return base + rng.normal(0.0, ef)


def _ou_on_times(t: np.ndarray, tau_d: float, sigma: float, rng: np.random.Generator) -> np.ndarray:
    """Exact Ornstein-Uhlenbeck (DRW) sampling at irregular times."""
    o = np.argsort(t)
    ts = t[o]
    x = np.empty_like(ts)
    x[0] = rng.normal(0.0, sigma)
    for i in range(1, len(ts)):
        dt = ts[i] - ts[i - 1]
        a = np.exp(-dt / tau_d)
        x[i] = a * x[i - 1] + sigma * np.sqrt(max(1.0 - a * a, 0.0)) * rng.normal()
    out = np.empty_like(x)
    out[o] = x
    return out


def test_injection(d: dict, rng: np.random.Generator):
    res = {}
    for tau_inj in INJ_LAGS:
        cents, rms = [], []
        for _ in range(N_INJ):
            fm = mock_mir(d, tau_inj, rng, "lagged")
            _, tc, rm = nominal_iccf(d["tg"], d["fg"], d["t"], fm)
            if np.isfinite(tc):
                cents.append(tc)
                rms.append(rm)
        cents = np.asarray(cents)
        rms = np.asarray(rms)
        res[str(int(tau_inj))] = {
            "n": int(len(cents)),
            "tau_rec_median": round(float(np.median(cents)), 1),
            "tau_rec_p16": round(float(np.percentile(cents, 15.865)), 1),
            "tau_rec_p84": round(float(np.percentile(cents, 84.135)), 1),
            "frac_within_50d": round(float(np.mean(np.abs(cents - tau_inj) <= 50.0)), 3),
            "r_max_median": round(float(np.median(rms)), 3),
        }
    return res


def test_null_mock(d: dict, rng: np.random.Generator):
    rmaxes = []
    for _ in range(N_INJ):
        fm = mock_mir(d, 0.0, rng, "null")
        _, _, rm = nominal_iccf(d["tg"], d["fg"], d["t"], fm)
        if np.isfinite(rm):
            rmaxes.append(rm)
    rmaxes = np.asarray(rmaxes)
    return {
        "null_mock_r_max_p95": round(float(np.percentile(rmaxes, 95)), 3),
        "null_mock_r_max_p99": round(float(np.percentile(rmaxes, 99)), 3),
    }


def main():
    rng = np.random.default_rng(20261128)
    out = {}
    for slug, (name, z) in TARGETS.items():
        print(f"\n=== {name} ({slug}) z={z} ===", flush=True)
        d = load_target(slug)
        print(f"  ZTF g epochs={len(d['tg'])}, mid-IR epochs={len(d['t'])}, "
              f"mid-IR rms={np.std(d['f']):.1f} mJy, optical rms={np.std(d['fg']):.1f} mJy", flush=True)
        a = test_null_circular_shift(d, rng)
        print(f"  [A] real-data null: r_obs={a['r_max_obs']}, null median={a['null_r_max_median']}, "
              f"null p99={a['null_r_max_p99']}, false-alarm p={a['p_false_alarm_rmax']}", flush=True)
        b = test_injection(d, rng)
        for k, v in b.items():
            print(f"  [B] inject tau={k:>4s} d -> recovered {v['tau_rec_median']} "
                  f"(16-84: {v['tau_rec_p16']}–{v['tau_rec_p84']}), within ±50 d: {v['frac_within_50d']}", flush=True)
        c = test_null_mock(d, rng)
        print(f"  [C] mock-DRW null r_max p95={c['null_mock_r_max_p95']}, p99={c['null_mock_r_max_p99']}", flush=True)
        out[slug] = {"name": name, "z": z, "A_real_null": a, "B_injection": b, "C_mock_null": c}

    out_p = OUT_DIR / "step11_lag_significance.json"
    out_p.write_text(json.dumps(out, indent=2))
    print(f"\nSaved {out_p}")


if __name__ == "__main__":
    main()
