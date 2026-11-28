#!/usr/bin/env python3
"""
Step 7b: Multi-Mission 0.35-5.0 um SED Physics, Dust Temperature Evolution,
         and Changing-Look AGN Accretion Timescales (t_light vs t_th vs t_visc).

Combines:
  - Euclid DR1 Deep uniform 9-band optical/NIR photometry (u, g, r, i, z, VIS, Y, J, H) + 0.1" morphology
  - ZTF DR23 high-state & low-state optical photometry (g, r, i)
  - AllWISE + NEOWISE-R + SPHEREx 16-year mid-IR light curves & 102-ch spectra
  - Step 7 ICCF dust reverberation lags (tau_rest, R_dust)

Outputs: scratch/gap_study/step7b_physics_table.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar

OUT_DIR = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")

C_KMS = 299792.458
H0 = 70.0
OM = 0.3
ZP_W1 = 309.540
ZP_W2 = 171.787


def lum_dist_cm(z: float) -> float:
    zz = np.linspace(0.0, z, 2000)
    ez = np.sqrt(OM * (1.0 + zz) ** 3 + (1.0 - OM))
    dc_mpc = (C_KMS / H0) * float(np.trapezoid(1.0 / ez, zz))
    return dc_mpc * (1.0 + z) * 3.085677581e24


def f_mjy_from_vega(mag: float, zp_jy: float) -> float:
    return zp_jy * 1e3 * (10.0 ** (-0.4 * mag))


def planck_T_from_ratio(f_w2_over_f_w1: float, z: float) -> float | None:
    if not (np.isfinite(f_w2_over_f_w1) and f_w2_over_f_w1 > 0.15):
        return None
    l1 = (3.3526 / (1.0 + z)) * 1e-6
    l2 = (4.6028 / (1.0 + z)) * 1e-6
    h, c, kb = 6.62607015e-34, 2.99792458e8, 1.380649e-23

    def ratio(T):
        x1 = (h * c) / (l1 * kb * T)
        x2 = (h * c) / (l2 * kb * T)
        b1 = (1.0 / l1**3) / np.expm1(x1)
        b2 = (1.0 / l2**3) / np.expm1(x2)
        return float(b2 / b1)

    res = minimize_scalar(lambda T: (ratio(T) - f_w2_over_f_w1) ** 2, bounds=(250.0, 3500.0), method="bounded")
    return float(res.x)


def disk_timescales(log_Mbh_solar: float, r_rg: float = 100.0, alpha: float = 0.05, h_over_r: float = 0.05) -> dict:
    """
    Standard Shakura-Sunyaev / Stern+2018 changing-look AGN accretion disk timescales
    at radius r_rg (in units of R_g = G M / c^2, typical optical ~5000A emitting radius ~50-150 R_g):
      - t_dyn  = (GM/r^3)^(-1/2) = (r/R_g)^(3/2) * (GM/c^3)
      - t_th   = t_dyn / alpha
      - t_front (heating/cooling front propagation, Stern+2018) = (h/r)^(-1) * t_th
      - t_visc = (h/r)^(-2) * t_th
    """
    M_g = (10.0 ** log_Mbh_solar) * 1.98847e33
    G = 6.67430e-8
    c = 2.99792458e10
    t_g = G * M_g / (c ** 3)  # seconds
    t_dyn_s = (r_rg ** 1.5) * t_g
    t_th_s = t_dyn_s / alpha
    t_front_s = t_th_s / h_over_r
    t_visc_s = t_th_s / (h_over_r ** 2)
    yr = 365.25 * 86400.0
    return {
        "r_rg": r_rg,
        "alpha": alpha,
        "h_over_r": h_over_r,
        "t_dyn_days": round(t_dyn_s / 86400.0, 1),
        "t_th_yr": round(t_th_s / yr, 2),
        "t_front_yr": round(t_front_s / yr, 1),
        "t_visc_yr": round(t_visc_s / yr, 0),
    }


def main():
    synth = json.loads((OUT_DIR / "step4_master_synthesis.json").read_text())
    euclid = json.loads((OUT_DIR / "step5_euclid_dr1.json").read_text())
    ztf = json.loads((OUT_DIR / "step5b_ztf_ps1.json").read_text())
    iccf = json.loads((OUT_DIR / "step7_dust_lag_iccf.json").read_text())
    neo = json.loads((OUT_DIR / "neowise_lcs.json").read_text())

    Z_BEST = {
        "ndf_j174727": (0.141965, "Euclid DR1 NISP (prob=1.000) & NED 0.1416"),
        "ndf_j180328": (0.134339, "Euclid DR1 NISP (prob=1.000) & NED 0.1360"),
        "ndf_j175824": (0.3261,   "NED spec-z (RX J17584+6531)"),
        "ndf_j175723": (1.6446,   "NED spec-z (7C 1757+6536)"),
        "ndf_j175445": (0.0873,   "NED spec-z (2MASX J17544579)"),
        "ndf_j174829": (0.1174,   "NED spec-z 0.1174 & Euclid NISP 0.1119 (prob=0.998)"),
        "ndf_j175905": (0.2767,   "NEW Euclid DR1 NISP spe_z=0.2767 (prob=0.809, phz=0.250)"),
    }

    rows = []
    for rec in synth:
        slug = rec["slug"]
        if slug not in Z_BEST:
            continue
        z, z_src = Z_BEST[slug]
        eu = euclid.get(slug, {})
        phz = eu.get("phz") or {}
        spe_cls = (eu.get("spe_class") or {}).get("spe_class")
        spe_z = (eu.get("spe_gal") or {}).get("spe_z")

        # Euclid uniform 9-band fluxes (uJy) -> AB mags
        eu_fluxes = {}
        for k_in, k_out in [
            ("flux_g_ext_decam_unif", "g_unif"),
            ("flux_r_ext_decam_unif", "r_unif"),
            ("flux_i_ext_decam_unif", "i_unif"),
            ("flux_z_ext_decam_unif", "z_unif"),
            ("flux_vis_unif", "VIS_unif"),
            ("flux_y_unif", "Y_unif"),
            ("flux_j_unif", "J_unif"),
            ("flux_h_unif", "H_unif"),
        ]:
            val = phz.get(k_in)
            try:
                f = float(val)
                if f > 0:
                    eu_fluxes[k_out] = {"flux_ujy": round(f, 2), "ab_mag": round(-2.5 * math.log10(f / 3631e6), 3)}
            except Exception:
                pass

        # Euclid morphology (semimajor axis in arcsec: Euclid VIS pixel = 0.10")
        try:
            a_arcsec = float(eu.get("semimajor_axis", "nan")) * 0.10
            ellip = float(eu.get("ellipticity", "nan"))
        except Exception:
            a_arcsec, ellip = float("nan"), float("nan")

        # Estimate pure variable mid-IR dust temperature T_dust,var from (F_high - F_low) in W1 & W2!
        desig = rec["designation"]
        neps = neo[desig]
        f1_all = np.array([f_mjy_from_vega(e["w1"], ZP_W1) for e in neps if e.get("w1") and e.get("w2")])
        f2_all = np.array([f_mjy_from_vega(e["w2"], ZP_W2) for e in neps if e.get("w1") and e.get("w2")])
        ord_f = np.argsort(f2_all)
        nq = max(3, len(ord_f) // 5)
        df1 = float(np.median(f1_all[ord_f[-nq:]]) - np.median(f1_all[ord_f[:nq]]))
        df2 = float(np.median(f2_all[ord_f[-nq:]]) - np.median(f2_all[ord_f[:nq]]))
        T_var_mir = planck_T_from_ratio(df2 / df1, z) if (df1 > 0 and df2 > 0) else None

        # Estimate host stellar mass & rough M_BH from Euclid H-band luminosity (rest ~1.3-1.5 um -> M/L_H ~ 0.8 Msun/Lsun)
        dl = lum_dist_cm(z)
        h_info = eu_fluxes.get("H_unif")
        log_Mstar = None
        log_Mbh_est = None
        if h_info:
            nu_H = 2.99792458e14 / 1.771  # Euclid H_E ~ 1.77 um
            nuLnu_H = 4.0 * math.pi * (dl ** 2) * nu_H * (h_info["flux_ujy"] * 1e-29)  # erg/s
            # Solar H-band nu L_nu ~ 1.3e33 erg/s (roughly 0.34 L_sun)
            L_H_lsun = nuLnu_H / 1.3e33
            # Account roughly for AGN contribution (upper bound on Mstar for bright QSOs)
            Mstar_est = 0.7 * L_H_lsun
            log_Mstar = round(math.log10(max(Mstar_est, 1e6)), 2)
            # Reines & Volonteri (2015) / Kormendy & Ho (2013) rough M_BH ~ 10^-3 M_star (for bulge-dominated AGN hosts)
            log_Mbh_est = round(log_Mstar - 2.9, 2)

        # Combine with ICCF physics
        ic = iccf.get(slug, {})
        phys = ic.get("physics", {})
        log_Lbol_var = phys.get("log10_Lbol_var_erg_s")
        log_Lbol_tot = phys.get("log10_Lbol_tot_erg_s")

        # Compute Eddington ratio lambda_Edd = L_bol / (1.26e38 * M_BH)
        edd_tot = None
        edd_var = None
        ts = None
        if log_Mbh_est is not None:
            L_edd = 1.26e38 * (10.0 ** log_Mbh_est)
            if log_Lbol_tot:
                edd_tot = round((10.0 ** log_Lbol_tot) / L_edd, 4)
            if log_Lbol_var:
                edd_var = round((10.0 ** log_Lbol_var) / L_edd, 4)
            ts = disk_timescales(log_Mbh_est, r_rg=100.0, alpha=0.05, h_over_r=0.05)

        # Color g-H (reddening / obscuration index!)
        g_minus_H = None
        if "g_unif" in eu_fluxes and "H_unif" in eu_fluxes:
            g_minus_H = round(eu_fluxes["g_unif"]["ab_mag"] - eu_fluxes["H_unif"]["ab_mag"], 3)

        row = {
            "slug": slug,
            "short_name": rec["short_name"],
            "z": z,
            "z_source": z_src,
            "euclid_spe_class": spe_cls,
            "euclid_a_arcsec": None if not math.isfinite(a_arcsec) else round(a_arcsec, 2),
            "euclid_ellip": None if not math.isfinite(ellip) else round(ellip, 3),
            "euclid_g_minus_H_ab": g_minus_H,
            "euclid_unif_sed": eu_fluxes,
            "T_dust_variable_MIR_rest_K": None if T_var_mir is None else round(T_var_mir, 0),
            "log_Mstar_H_upper": log_Mstar,
            "log_Mbh_rough": log_Mbh_est,
            "log_Lbol_tot": log_Lbol_tot,
            "log_Lbol_var": log_Lbol_var,
            "lambda_Edd_tot_rough": edd_tot,
            "lambda_Edd_var_rough": edd_var,
            "disk_timescales_100Rg": ts,
            "iccf_W1_rest_days": ic.get("iccf", {}).get("W1", {}).get("combined_neo_spherex", {}).get("tau_rest_days"),
            "iccf_W2_rest_days": ic.get("iccf", {}).get("W2", {}).get("combined_neo_spherex", {}).get("tau_rest_days"),
            "iccf_W1_rmax": ic.get("iccf", {}).get("W1", {}).get("combined_neo_spherex", {}).get("r_max_nom"),
            "color_var": ic.get("color_variability"),
        }
        rows.append(row)
        print(
            f"{slug:12s} ({rec['short_name']:18s}) z={z:.4f} | "
            f"a={row['euclid_a_arcsec']}\" e={row['euclid_ellip']} g-H={g_minus_H} | "
            f"T_var_MIR={row['T_dust_variable_MIR_rest_K']}K | "
            f"logM*~{log_Mstar} logMBH~{log_Mbh_est} logLbol={log_Lbol_tot} Edd~{edd_tot} | "
            f"t_th={ts['t_th_yr'] if ts else None}yr t_front={ts['t_front_yr'] if ts else None}yr t_visc={ts['t_visc_yr'] if ts else None}yr"
        )

    out_p = OUT_DIR / "step7b_physics_table.json"
    out_p.write_text(json.dumps(rows, indent=2))
    print(f"\nSaved {out_p}")


if __name__ == "__main__":
    main()
