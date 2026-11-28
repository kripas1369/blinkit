#!/usr/bin/env python3
"""
Step 7: Optical-to-Mid-IR Dust Reverberation Time-Lag Analysis (ICCF + FR/RSS),
Color-Variability Physics (Accretion Disk vs Dust Extinction), and R_dust - L_AGN Scaling.

Combines:
  - ZTF DR23/IRSA optical g, r, i light curves (2018.3 - 2025.8, ~1,200-2,500 obs/target)
  - NEOWISE-R W1 (3.35 um) & W2 (4.60 um) light curves (2014.0 - 2024.6)
  - SPHEREx DR1/QR3 D4 (3.35 um) & D6 (4.60 um) light curves (2025.4 - 2026.8)

Computes:
  1. Interpolated Cross-Correlation Function (ICCF) between ZTF g/r flux and
     NEOWISE+SPHEREx W1/W2 flux (both NEOWISE-only and NEOWISE+SPHEREx combined).
  2. 2,000-trial Flux Randomization / Random Subset Selection (FR/RSS; Peterson+1998)
     posterior distributions for tau_peak and tau_cent (observed & rest-frame days).
  3. Dust-torus inner radius R_dust = c * tau_rest (pc) vs Minezaki+2019 & Lyu+2019
     dust sublimation radius scaling relations.
  4. Optical color-variability slope (dF_g / dF_r, dm_g / dm_r) and comparison against
     Cardelli+1989 R_V=3.1 dust extinction vs intrinsic bluer-when-brighter disk change.
  5. Mid-IR blackbody dust temperature evolution T_dust(t) across 2010-2026.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar

OUT_DIR = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")

# Cosmology: flat LCDM H0=70, Om=0.3
C_KMS = 299792.458
H0 = 70.0
OM = 0.3
C_PC_PER_DAY = 0.000839481  # c in parsecs per day (1 pc = 1191.21 light-days)

# Effective wavelengths (um) and zero-points (Jy)
ZP_JY = {
    "zg": 3631.0,  # AB
    "zr": 3631.0,
    "zi": 3631.0,
    "W1": 309.540,  # Vega (Jarrett+2011)
    "W2": 171.787,  # Vega
}
LAM_UM = {"zg": 0.4722, "zr": 0.6339, "zi": 0.7886, "W1": 3.3526, "W2": 4.6028}


def lum_dist_cm(z: float) -> float:
    if z is None or z <= 0:
        return float("nan")
    zz = np.linspace(0.0, z, 2000)
    ez = np.sqrt(OM * (1.0 + zz) ** 3 + (1.0 - OM))
    dc_mpc = (C_KMS / H0) * float(np.trapezoid(1.0 / ez, zz))
    dl_mpc = dc_mpc * (1.0 + z)
    return dl_mpc * 3.085677581e24


def mag_to_mjy(mag: np.ndarray, band: str) -> np.ndarray:
    return ZP_JY[band] * 1e3 * (10.0 ** (-0.4 * np.asarray(mag, dtype=float)))


def magerr_to_mjyerr(mag: np.ndarray, err: np.ndarray, band: str) -> np.ndarray:
    f = mag_to_mjy(mag, band)
    return f * (0.4 * math.log(10.0)) * np.asarray(err, dtype=float)


def mjd_from_year(year: float) -> float:
    # Matches our convention: year = 2000.0 + (mjd - 51544.5) / 365.25
    return 51544.5 + (year - 2000.0) * 365.25


def compute_iccf(
    t1: np.ndarray,
    y1: np.ndarray,
    t2: np.ndarray,
    y2: np.ndarray,
    lags: np.ndarray,
    min_overlap: int = 8,
) -> np.ndarray:
    """
    Symmetric Gaskell & Peterson (1987) / White & Peterson (1994) ICCF:
    Positive lag tau > 0 means series 2 (MIR) LAGS behind series 1 (optical):
    y2(t) correlates with y1(t - tau).
    """
    r_vals = np.full(len(lags), np.nan, dtype=float)
    t1_min, t1_max = float(t1[0]), float(t1[-1])
    t2_min, t2_max = float(t2[0]), float(t2[-1])

    for i, tau in enumerate(lags):
        # Direction A: interpolate series 1 onto (t2 - tau)
        m2 = (t2 - tau >= t1_min) & (t2 - tau <= t1_max)
        r_a = np.nan
        if np.sum(m2) >= min_overlap:
            x = np.interp(t2[m2] - tau, t1, y1)
            y = y2[m2]
            sx, sy = np.std(x), np.std(y)
            if sx > 0 and sy > 0:
                r_a = float(np.corrcoef(x, y)[0, 1])

        # Direction B: interpolate series 2 onto (t1 + tau)
        m1 = (t1 + tau >= t2_min) & (t1 + tau <= t2_max)
        r_b = np.nan
        if np.sum(m1) >= min_overlap:
            x = y1[m1]
            y = np.interp(t1[m1] + tau, t2, y2)
            sx, sy = np.std(x), np.std(y)
            if sx > 0 and sy > 0:
                r_b = float(np.corrcoef(x, y)[0, 1])

        if np.isfinite(r_a) and np.isfinite(r_b):
            r_vals[i] = 0.5 * (r_a + r_b)
        elif np.isfinite(r_a):
            r_vals[i] = r_a
        elif np.isfinite(r_b):
            r_vals[i] = r_b
    return r_vals


def iccf_peak_and_cent(lags: np.ndarray, r: np.ndarray, thresh_frac: float = 0.8):
    valid = np.isfinite(r)
    if not np.any(valid):
        return np.nan, np.nan, np.nan
    idx = int(np.nanargmax(r))
    r_max = float(r[idx])
    tau_peak = float(lags[idx])
    if r_max <= 0.1:
        return tau_peak, np.nan, r_max
    # Contiguous peak region above thresh_frac * r_max around idx
    thr = thresh_frac * r_max
    lo = idx
    while lo > 0 and np.isfinite(r[lo - 1]) and r[lo - 1] >= thr:
        lo -= 1
    hi = idx
    while hi < len(r) - 1 and np.isfinite(r[hi + 1]) and r[hi + 1] >= thr:
        hi += 1
    sl = slice(lo, hi + 1)
    w = r[sl]
    tau_cent = float(np.sum(lags[sl] * w) / np.sum(w))
    return tau_peak, tau_cent, r_max


def run_fr_rss(
    t1: np.ndarray,
    y1: np.ndarray,
    e1: np.ndarray,
    t2: np.ndarray,
    y2: np.ndarray,
    e2: np.ndarray,
    lags: np.ndarray,
    n_trials: int = 2000,
    seed: int = 42,
) -> dict:
    rng = np.random.default_rng(seed)
    r_nom = compute_iccf(t1, y1, t2, y2, lags)
    tp_nom, tc_nom, rmax_nom = iccf_peak_and_cent(lags, r_nom)

    peaks = []
    cents = []
    rmaxes = []
    n1, n2 = len(t1), len(t2)
    for _ in range(n_trials):
        # Random Subset Selection (bootstrap unique indices)
        i1 = np.unique(rng.integers(0, n1, size=n1))
        i2 = np.unique(rng.integers(0, n2, size=n2))
        if len(i1) < 8 or len(i2) < 8:
            continue
        # Flux Randomization
        yy1 = y1[i1] + rng.normal(0.0, e1[i1])
        yy2 = y2[i2] + rng.normal(0.0, e2[i2])
        r = compute_iccf(t1[i1], yy1, t2[i2], yy2, lags)
        tp, tc, rm = iccf_peak_and_cent(lags, r)
        if np.isfinite(tc) and rm > 0.35:
            peaks.append(tp)
            cents.append(tc)
            rmaxes.append(rm)

    cents_arr = np.asarray(cents, dtype=float)
    peaks_arr = np.asarray(peaks, dtype=float)
    if len(cents_arr) < 50:
        return {
            "tau_peak_nom": None if not np.isfinite(tp_nom) else round(tp_nom, 1),
            "tau_cent_nom": None if not np.isfinite(tc_nom) else round(tc_nom, 1),
            "r_max_nom": None if not np.isfinite(rmax_nom) else round(rmax_nom, 3),
            "n_valid_trials": int(len(cents_arr)),
            "iccf_lags": [float(x) for x in lags[::2]],
            "iccf_r": [None if not np.isfinite(x) else round(float(x), 4) for x in r_nom[::2]],
        }

    p16, p50, p84 = np.percentile(cents_arr, [15.865, 50.0, 84.135])
    pp16, pp50, pp84 = np.percentile(peaks_arr, [15.865, 50.0, 84.135])
    return {
        "tau_peak_nom": round(tp_nom, 1),
        "tau_cent_nom": round(tc_nom, 1),
        "r_max_nom": round(rmax_nom, 3),
        "tau_cent_med": round(float(p50), 1),
        "tau_cent_err_lo": round(float(p50 - p16), 1),
        "tau_cent_err_hi": round(float(p84 - p50), 1),
        "tau_peak_med": round(float(pp50), 1),
        "tau_peak_err_lo": round(float(pp50 - pp16), 1),
        "tau_peak_err_hi": round(float(pp84 - pp50), 1),
        "p_positive_lag": round(float(np.mean(cents_arr > 0.0)), 4),
        "n_valid_trials": int(len(cents_arr)),
        "iccf_lags": [float(x) for x in lags[::2]],
        "iccf_r": [None if not np.isfinite(x) else round(float(x), 4) for x in r_nom[::2]],
    }


def planck_color_temp(w1_w2_vega: float, z: float) -> float:
    """
    Estimate rest-frame single-temperature blackbody dust temperature T_dust (K)
    from observed-frame W1 - W2 Vega color (after subtracting host if needed).
    Observed ratio F_nu(W2)/F_nu(W1) = (171.787/309.540) * 10^(0.4*(W1-W2)).
    """
    obs_ratio = (ZP_JY["W2"] / ZP_JY["W1"]) * (10.0 ** (0.4 * w1_w2_vega))
    # Rest wavelengths in meters
    l1 = (LAM_UM["W1"] / (1.0 + z)) * 1e-6
    l2 = (LAM_UM["W2"] / (1.0 + z)) * 1e-6
    h = 6.62607015e-34
    c = 2.99792458e8
    kb = 1.380649e-23

    def f_ratio(T: float) -> float:
        x1 = (h * c) / (l1 * kb * T)
        x2 = (h * c) / (l2 * kb * T)
        # B_nu ~ nu^3 / (exp(x) - 1)
        b1 = (1.0 / l1**3) / np.expm1(x1)
        b2 = (1.0 / l2**3) / np.expm1(x2)
        return float(b2 / b1)

    res = minimize_scalar(lambda T: (f_ratio(T) - obs_ratio) ** 2, bounds=(250.0, 3500.0), method="bounded")
    return float(res.x)


def main():
    synth = json.loads((OUT_DIR / "step4_master_synthesis.json").read_text())
    ztf_data = json.loads((OUT_DIR / "step5b_ztf_ps1.json").read_text())
    neo_data = json.loads((OUT_DIR / "neowise_lcs.json").read_text())

    # Empirical SPHEREx-to-NEOWISE zero-point offset measured on our NDF control star
    ZP_NDF_W1 = -0.042
    ZP_NDF_W2 = -0.039

    # Target redshifts (prefer Euclid/NED spec-z)
    Z_MAP = {
        "ndf_j174727": 0.141965,  # Euclid DR1 NISP spe_z (prob=1.000) & NED 0.1416
        "ndf_j180328": 0.134339,  # Euclid DR1 NISP spe_z (prob=1.000) & NED 0.1360
        "ndf_j175824": 0.3261,    # NED spec-z (RX J17584+6531)
        "ndf_j175723": 1.6446,    # NED spec-z (7C 1757+6536 BL Lac)
        "ndf_j175445": 0.0873,    # NED spec-z (2MASX J17544579)
        "ndf_j174829": 0.1174,    # NED spec-z (WISEA J1748+6554*)
        "ndf_j175905": None,      # Unknown redshift!
    }

    lags = np.arange(-400.0, 905.0, 10.0)
    results = {}

    for rec in synth:
        slug = rec["slug"]
        if slug not in ztf_data:
            continue
        z = Z_MAP.get(slug)
        short = rec["short_name"]
        z_bands = ztf_data[slug]["ztf"]["bands"]

        # Load ZTF g & r 90-day binned epochs
        g_eps = z_bands.get("zg", {}).get("epochs", [])
        r_eps = z_bands.get("zr", {}).get("epochs", [])
        tg = np.array([mjd_from_year(e["year"]) for e in g_eps], dtype=float)
        mg = np.array([e["mag"] for e in g_eps], dtype=float)
        eg = np.array([max(e["err"], 0.015) for e in g_eps], dtype=float)
        fg = mag_to_mjy(mg, "zg")
        efg = magerr_to_mjyerr(mg, eg, "zg")

        tr = np.array([mjd_from_year(e["year"]) for e in r_eps], dtype=float)
        mr = np.array([e["mag"] for e in r_eps], dtype=float)
        er = np.array([max(e["err"], 0.015) for e in r_eps], dtype=float)
        fr = mag_to_mjy(mr, "zr")
        efr = magerr_to_mjyerr(mr, er, "zr")

        # Color-variability test: match g & r epochs within 30 days
        g_match, r_match, fg_m, fr_m = [], [], [], []
        for i, tgi in enumerate(tg):
            j = int(np.argmin(np.abs(tr - tgi)))
            if abs(tr[j] - tgi) < 30.0:
                g_match.append(mg[i])
                r_match.append(mr[j])
                fg_m.append(fg[i])
                fr_m.append(fr[j])
        g_match = np.array(g_match)
        r_match = np.array(r_match)
        fg_m = np.array(fg_m)
        fr_m = np.array(fr_m)

        # Linear slope dm_g / dm_r (total least squares / orthogonal regression or binned delta)
        # Also flux-flux slope dF_g / dF_r (measures pure variable component color!)
        color_stats = {}
        if len(g_match) >= 8:
            # Brightest 20% vs faintest 20% in g
            n_q = max(3, len(g_match) // 5)
            ord_g = np.argsort(g_match)
            hi_idx = ord_g[:n_q]
            lo_idx = ord_g[-n_q:]
            dmg = float(np.median(g_match[lo_idx]) - np.median(g_match[hi_idx]))
            dmr = float(np.median(r_match[lo_idx]) - np.median(r_match[hi_idx]))
            d_gr = dmg - dmr  # positive => bluer when brighter!
            dfg = float(np.median(fg_m[hi_idx]) - np.median(fg_m[lo_idx]))
            dfr = float(np.median(fr_m[hi_idx]) - np.median(fr_m[lo_idx]))
            # Variable component color (g - r)_var = -2.5 log10(dFg / dFr)
            gr_var = float(-2.5 * math.log10(dfg / dfr)) if (dfg > 0 and dfr > 0) else None
            # Optical spectral index alpha_nu of variable component (F_nu ~ nu^alpha)
            alpha_var = (
                float(math.log(dfg / dfr) / math.log(LAM_UM["zr"] / LAM_UM["zg"]))
                if (dfg > 0 and dfr > 0)
                else None
            )
            # Compare dm_g / dm_r vs CCM89 R_V=3.1 dust extinction (A_g/A_r = 1.40)
            ratio_dm = (dmg / dmr) if abs(dmr) > 0.02 else None
            # Correlation of (g - r) with g (positive => bluer when brighter)
            gr_col = g_match - r_match
            r_bwb = float(np.corrcoef(g_match, gr_col)[0, 1]) if np.std(g_match) > 0 else 0.0
            color_stats = {
                "n_paired_epochs": int(len(g_match)),
                "delta_g_hi_to_lo": round(dmg, 3),
                "delta_r_hi_to_lo": round(dmr, 3),
                "delta_g_minus_r": round(d_gr, 3),
                "dm_g_over_dm_r": None if ratio_dm is None else round(ratio_dm, 3),
                "r_bluer_when_brighter": round(r_bwb, 3),
                "var_component_g_minus_r": None if gr_var is None else round(gr_var, 3),
                "var_component_alpha_nu": None if alpha_var is None else round(alpha_var, 3),
                "high_state_g": round(float(np.median(g_match[hi_idx])), 3),
                "low_state_g": round(float(np.median(g_match[lo_idx])), 3),
                "high_state_g_minus_r": round(float(np.median(gr_col[hi_idx])), 3),
                "low_state_g_minus_r": round(float(np.median(gr_col[lo_idx])), 3),
            }

        # Load NEOWISE + SPHEREx W1 & W2 light curves (2017.0 onwards to overlap ZTF cleanly)
        desig = rec["designation"]
        neo_eps = neo_data[desig]
        sph = json.loads((OUT_DIR / "spherex" / f"{slug}.json").read_text())

        iccf_out = {}
        for band, dkey, zp in (("W1", "D4_W1", ZP_NDF_W1), ("W2", "D6_W2", ZP_NDF_W2)):
            m_key = "w1" if band == "W1" else "w2"
            e_key = "ew1" if band == "W1" else "ew2"

            # 1) NEOWISE-only (year >= 2017.0)
            t_neo = np.array([e["mjd"] for e in neo_eps if e["year"] >= 2017.0 and e.get(m_key) is not None], dtype=float)
            m_neo = np.array([e[m_key] for e in neo_eps if e["year"] >= 2017.0 and e.get(m_key) is not None], dtype=float)
            e_neo = np.array([max(e.get(e_key) or 0.02, 0.02) for e in neo_eps if e["year"] >= 2017.0 and e.get(m_key) is not None], dtype=float)

            # 2) NEOWISE + SPHEREx (ZP-corrected to NEOWISE scale)
            sph_eps = sph["light_curves"][dkey]
            t_sph = np.array([e["mjd"] for e in sph_eps if e.get("vega_mag") is not None], dtype=float)
            m_sph = np.array([e["vega_mag"] - zp for e in sph_eps if e.get("vega_mag") is not None], dtype=float)
            e_sph = np.array([max(e.get("vega_err") or 0.03, 0.03) for e in sph_eps if e.get("vega_mag") is not None], dtype=float)

            t_all = np.concatenate([t_neo, t_sph])
            m_all = np.concatenate([m_neo, m_sph])
            e_all = np.concatenate([e_neo, e_sph])
            ord_a = np.argsort(t_all)
            t_all, m_all, e_all = t_all[ord_a], m_all[ord_a], e_all[ord_a]

            f_neo = mag_to_mjy(m_neo, band)
            ef_neo = magerr_to_mjyerr(m_neo, e_neo, band)
            f_all = mag_to_mjy(m_all, band)
            ef_all = magerr_to_mjyerr(m_all, e_all, band)

            # Run ICCF + FR/RSS: ZTF g -> NEOWISE+SPHEREx
            res_comb = run_fr_rss(tg, fg, efg, t_all, f_all, ef_all, lags, n_trials=2000, seed=42)
            res_neo = run_fr_rss(tg, fg, efg, t_neo, f_neo, ef_neo, lags, n_trials=1000, seed=43)

            # Add rest-frame lag & R_dust if z known
            if z is not None and res_comb.get("tau_cent_med") is not None:
                tau_rest = res_comb["tau_cent_med"] / (1.0 + z)
                err_lo = res_comb["tau_cent_err_lo"] / (1.0 + z)
                err_hi = res_comb["tau_cent_err_hi"] / (1.0 + z)
                res_comb["tau_rest_days"] = round(tau_rest, 1)
                res_comb["tau_rest_err_lo"] = round(err_lo, 1)
                res_comb["tau_rest_err_hi"] = round(err_hi, 1)
                res_comb["r_dust_pc"] = round(tau_rest * C_PC_PER_DAY, 4)
                res_comb["r_dust_err_lo_pc"] = round(err_lo * C_PC_PER_DAY, 4)
                res_comb["r_dust_err_hi_pc"] = round(err_hi * C_PC_PER_DAY, 4)

            iccf_out[band] = {"combined_neo_spherex": res_comb, "neowise_only": res_neo}

        # Luminosity & Minezaki+2019 / Lyu+2019 expected R_dust
        phys = {"z": z}
        if z is not None and len(fg_m) >= 5:
            dl = lum_dist_cm(z)
            # Variable optical AGN luminosity (subtract low-state host floor)
            n_q = max(3, len(fg_m) // 5)
            f_hi_g = float(np.median(np.sort(fg_m)[-n_q:]))  # mJy
            f_lo_g = float(np.median(np.sort(fg_m)[:n_q]))
            f_hi_r = float(np.median(np.sort(fr_m)[-n_q:]))
            f_lo_r = float(np.median(np.sort(fr_m)[:n_q]))
            # Approximate rest-frame 5100 A luminosity from observed g/r interpolation
            lam_5100_obs = 0.5100 * (1.0 + z)
            # Total high-state nu L_nu at ~5100A rest
            f_tot_mjy = float(np.interp(lam_5100_obs, [LAM_UM["zg"], LAM_UM["zr"]], [f_hi_g, f_hi_r]))
            f_var_mjy = max(0.0, float(np.interp(lam_5100_obs, [LAM_UM["zg"], LAM_UM["zr"]], [f_hi_g - f_lo_g, f_hi_r - f_lo_r])))
            nu_obs = 2.99792458e14 / lam_5100_obs  # Hz
            # nu L_nu = 4 pi d_L^2 * nu_obs * F_nu_obs (exact relativistic invariant!)
            L5100_tot = 4.0 * math.pi * (dl**2) * nu_obs * (f_tot_mjy * 1e-26)
            L5100_var = 4.0 * math.pi * (dl**2) * nu_obs * (f_var_mjy * 1e-26)
            Lbol_tot = 9.0 * L5100_tot  # Kaspi+2000 / Richards+2006 BC_5100 ~ 9
            Lbol_var = 9.0 * L5100_var

            # Also W1 high-state luminosity & blackbody dust temperature
            w1_vals = [e["w1"] for e in neo_eps if e.get("w1") is not None]
            w2_vals = [e["w2"] for e in neo_eps if e.get("w2") is not None]
            w1w2_hi = float(np.percentile([e["w1"] - e["w2"] for e in neo_eps if e.get("w1") and e.get("w2")], 90))
            w1w2_lo = float(np.percentile([e["w1"] - e["w2"] for e in neo_eps if e.get("w1") and e.get("w2")], 10))
            T_hi = planck_color_temp(w1w2_hi, z)
            T_lo = planck_color_temp(w1w2_lo, z)

            # Minezaki+2019 K-band / W1 dust lag scaling:
            # log10(tau_K / days) = 2.09 + 0.50 * log10(L_5100 / 10^44 erg/s) (Koshida+2014 / Minezaki+2019)
            # And W1/W2 lags are ~1.5-2.0x K-band lag (Lyu+2019: log(tau_W1) ~ 2.30 + 0.5*log(L44), tau_W2 ~ 1.25*tau_W1)
            logL44_var = math.log10(L5100_var / 1e44) if L5100_var > 0 else float("nan")
            logL44_tot = math.log10(L5100_tot / 1e44) if L5100_tot > 0 else float("nan")
            tau_W1_pred_var = 10.0 ** (2.30 + 0.5 * logL44_var) if np.isfinite(logL44_var) else None
            tau_W1_pred_tot = 10.0 ** (2.30 + 0.5 * logL44_tot) if np.isfinite(logL44_tot) else None
            tau_W2_pred_tot = (1.25 * tau_W1_pred_tot) if tau_W1_pred_tot else None

            # Estimate dust sublimation radius for silicate/graphite grains (Barvainis 1987):
            # R_sub = 0.4 * (L_bol / 10^45)^0.5 pc (for T_sub = 1500 K)
            R_sub_tot_pc = 0.4 * math.sqrt(Lbol_tot / 1e45)
            R_sub_var_pc = 0.4 * math.sqrt(Lbol_var / 1e45) if Lbol_var > 0 else None

            phys.update({
                "log10_L5100_tot_erg_s": round(math.log10(L5100_tot), 3),
                "log10_L5100_var_erg_s": round(math.log10(L5100_var), 3) if L5100_var > 0 else None,
                "log10_Lbol_tot_erg_s": round(math.log10(Lbol_tot), 3),
                "log10_Lbol_var_erg_s": round(math.log10(Lbol_var), 3) if Lbol_var > 0 else None,
                "tau_W1_Lyu19_pred_days_tot": round(tau_W1_pred_tot, 1) if tau_W1_pred_tot else None,
                "tau_W2_Lyu19_pred_days_tot": round(tau_W2_pred_tot, 1) if tau_W2_pred_tot else None,
                "tau_W1_Lyu19_pred_days_var": round(tau_W1_pred_var, 1) if tau_W1_pred_var else None,
                "R_sub_1500K_tot_pc": round(R_sub_tot_pc, 4),
                "R_sub_1500K_var_pc": round(R_sub_var_pc, 4) if R_sub_var_pc else None,
                "w1_w2_p90": round(w1w2_hi, 3),
                "w1_w2_p10": round(w1w2_lo, 3),
                "T_bb_p90_K": round(T_hi, 0),
                "T_bb_p10_K": round(T_lo, 0),
            })

        results[slug] = {
            "short_name": short,
            "z": z,
            "color_variability": color_stats,
            "iccf": iccf_out,
            "physics": phys,
        }

        w1c = iccf_out["W1"]["combined_neo_spherex"]
        w2c = iccf_out["W2"]["combined_neo_spherex"]
        print(
            f"{slug:12s} ({short:18s}) z={str(z):8s} | "
            f"dg={color_stats.get('delta_g_hi_to_lo')} dr={color_stats.get('delta_r_hi_to_lo')} "
            f"dg/dr={color_stats.get('dm_g_over_dm_r')} r_bwb={color_stats.get('r_bluer_when_brighter')} "
            f"alpha_var={color_stats.get('var_component_alpha_nu')} | "
            f"W1_lag={w1c.get('tau_cent_med')}(-{w1c.get('tau_cent_err_lo')}/+{w1c.get('tau_cent_err_hi')})d [r={w1c.get('r_max_nom')}, rest={w1c.get('tau_rest_days')}d, R={w1c.get('r_dust_pc')}pc] | "
            f"W2_lag={w2c.get('tau_cent_med')}(-{w2c.get('tau_cent_err_lo')}/+{w2c.get('tau_cent_err_hi')})d [r={w2c.get('r_max_nom')}, rest={w2c.get('tau_rest_days')}d, R={w2c.get('r_dust_pc')}pc] | "
            f"Lyu19_W1_pred={phys.get('tau_W1_Lyu19_pred_days_tot')}d"
        )

    out_path = OUT_DIR / "step7_dust_lag_iccf.json"
    out_path.write_text(json.dumps(results, indent=2))
    print(f"\nSaved {out_path}")


if __name__ == "__main__":
    main()
