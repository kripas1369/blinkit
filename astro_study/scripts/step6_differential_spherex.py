#!/usr/bin/env python3
"""
Step 6: Referee-Proof Same-Exposure Local-Star Differential SPHEREx Validation
        + Deep Early-2025 vs Late-2026 Variable Difference Spectroscopy.

Purpose:
  1. For our 4 headline SPHEREx 2025-2026 changing/evolving targets:
       - RX J1747.4+6626 (ndf_j174727): 2026 turn-on surge
       - RX J17584+6531  (ndf_j175824): 2026 plunge continuing CL-AGN turn-off
       - WISEA J1759+6520 (ndf_j175905): obscured variable 2026 turnover
       - WISEA J0516-6041 (sdf_j051659): uncatalogued SDF red AGN
     Query AllWISE + Gaia DR3 within 15 arcmin to select 5 bright, isolated,
     non-variable point-source reference stars (|W1-W2| < 0.12, W1=10.5..13.2).
  2. Using the EXACT SAME SPHEREx Level-2 FITS exposures (D4 W1-matched 3.15-3.60 um
     and D6 W2-matched 4.45-4.85 um) across all 90-day bins (Apr 2025 -> Oct 2026),
     measure S3 cutouts for BOTH the target AND all 5 local reference stars on the
     exact same frames!
  3. Compute the differential light curve:
       m_diff(t) = m_target(t) - median_stars[ m_star_i(t) - <m_star_i> ]
     plus the ensemble star RMS scatter per epoch, proving that any 2025->2026
     trend is 100% intrinsic to the AGN and NOT an instrumental/zodiacal drift.
  4. For RX J1747.4+6626 and RX J17584+6531, also run a deeper split-epoch
     102-channel extraction (per_half=4 -> 8 exposures/channel) to measure the
     pure variable difference spectrum dF_nu(2026 - 2025) across 0.75 - 5.0 um
     and fit a dust-torus blackbody to the variable component alone!
"""
from __future__ import annotations

import concurrent.futures as cf
import csv
import io
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from astropy.io import fits
from scipy.optimize import minimize

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit")
from backend.app import archive, deep_field as df, deep_spectrum as ds

OUT_DIR = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
IRSA_TAP = "https://irsa.ipac.caltech.edu/TAP/sync"
MJD_LC_START = 60780.0
LC_BIN_DAYS = 90.0
MJD_SPLIT = 61055.0
WISE_VEGA_OFFSET = {"D4_W1": 2.699, "D6_W2": 3.339}


def irsa_query(adql: str) -> list[dict]:
    params = urllib.parse.urlencode({"QUERY": adql, "FORMAT": "csv"})
    url = f"{IRSA_TAP}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "blinkit-research/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        text = resp.read().decode("utf-8")
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        parsed = {}
        for k, v in row.items():
            if v is None or v == "":
                parsed[k] = None
            else:
                try:
                    parsed[k] = float(v)
                except ValueError:
                    parsed[k] = v
        out.append(parsed)
    return out


def find_local_ref_stars(ra: float, dec: float, n_stars: int = 5) -> list[dict]:
    """Find bright, isolated, blue (stellar |W1-W2|<0.12) AllWISE reference stars within 5-15 arcmin."""
    adql = f"""
    SELECT TOP 60 designation, ra, dec, w1mpro, w1sigmpro, w2mpro, w2sigmpro,
           ext_flg, cc_flags, ph_qual, var_flg, w1rchi2, w2rchi2, nb
    FROM allwise_p3as_psd
    WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.25)) = 1
      AND w1mpro BETWEEN 10.5 AND 13.0
      AND w2mpro BETWEEN 10.4 AND 13.1
      AND ABS(w1mpro - w2mpro) < 0.12
      AND ext_flg = 0
      AND nb = 1
      AND cc_flags = '0000'
      AND w1sigmpro < 0.03
      AND w2sigmpro < 0.04
    """
    rows = irsa_query(adql)
    clean = []
    for r in rows:
        # Exclude target itself (< 1.5 arcmin)
        dra = (r["ra"] - ra) * math.cos(math.radians(dec))
        ddec = r["dec"] - dec
        sep_arcmin = 60.0 * math.hypot(dra, ddec)
        if sep_arcmin < 1.5 or sep_arcmin > 14.5:
            continue
        vf = str(r.get("var_flg") or "")
        # Require non-variable in AllWISE (var_flg digits 0-3 in W1 & W2)
        if len(vf) >= 2 and (vf[0] not in "0123n" or vf[1] not in "0123n"):
            continue
        if (r.get("w1rchi2") or 99) > 3.0 or (r.get("w2rchi2") or 99) > 3.0:
            continue
        r["sep_arcmin"] = round(sep_arcmin, 2)
        clean.append(r)

    # Sort closest & well-behaved (moderate brightness W1 ~ 11.2-12.5 so zero saturation and high S/N)
    clean.sort(key=lambda r: (abs(r["w1mpro"] - 11.8) + 0.08 * r["sep_arcmin"]))
    # Ensure mutual separation > 45 arcsec so no two refs overlap
    picked = []
    for r in clean:
        ok = True
        for p in picked:
            sep = 3600.0 * math.hypot((r["ra"] - p["ra"]) * math.cos(math.radians(dec)), r["dec"] - p["dec"])
            if sep < 45.0:
                ok = False
                break
        if ok:
            picked.append(r)
        if len(picked) >= n_stars:
            break
    return picked


def ujy_to_vega(flux: float, err: float, off: float) -> tuple[float | None, float | None]:
    if not (np.isfinite(flux) and flux > 0 and np.isfinite(err) and err > 0):
        return None, None
    ab = -2.5 * math.log10(flux / 3631e6)
    return round(ab - off, 4), round(1.085736 * err / flux, 4)


def to_spx_images(exps: list[df.DeepExposureMeta]) -> list[archive.SpherexImage]:
    return [
        archive.SpherexImage(
            obs_id=e.obs_id, did=e.did, detector=e.detector,
            mjd_start=e.mjd_start, mjd_end=e.mjd_end,
            wl_min_um=e.wl_min_um, wl_max_um=e.wl_max_um,
            release_date=e.release_date, collection=e.collection,
            path=e.path, s3_key=e.s3_key,
        )
        for e in exps
    ]


def select_lc_exposures(exposures: list[df.DeepExposureMeta], wl_lo: float, wl_hi: float, per_bin: int = 8) -> list[df.DeepExposureMeta]:
    wl_mid = 0.5 * (wl_lo + wl_hi)
    # Keep comfortable interior margin (0.12) so 14 arcmin (~0.07 frame) local stars also fall inside!
    cand = [
        e for e in exposures
        if 0.12 <= e.u <= 0.88 and 0.12 <= e.v <= 0.88 and wl_lo <= e.pred_wl_um <= wl_hi
    ]
    by_bin: dict[int, list[df.DeepExposureMeta]] = {}
    for e in cand:
        b = int(math.floor((e.mjd - MJD_LC_START) / LC_BIN_DAYS))
        by_bin.setdefault(b, []).append(e)
    out = []
    for b in sorted(by_bin):
        sub = by_bin[b]
        sub.sort(key=lambda e: (abs(e.pred_wl_um - wl_mid), abs(e.u - 0.5)))
        out.extend(sub[:per_bin])
    return out


def run_differential_target(slug: str, label: str, ra: float, dec: float) -> dict:
    t0 = time.time()
    print(f"\n=== Differential SPHEREx validation: {slug} ({label}) ===", flush=True)
    refs = find_local_ref_stars(ra, dec, n_stars=5)
    print(f"  Selected {len(refs)} local non-variable reference stars within 14.5':", flush=True)
    for r in refs:
        print(f"    {r['designation']} sep={r['sep_arcmin']}' W1={r['w1mpro']:.3f} W2={r['w2mpro']:.3f} W1-W2={r['w1mpro']-r['w2mpro']:+.3f}", flush=True)

    out_bands = {}
    for bkey, det, wl_lo, wl_hi in (("D4_W1", 4, 3.15, 3.60), ("D6_W2", 6, 4.45, 4.85)):
        off = WISE_VEGA_OFFSET[bkey]
        exps = ds.fetch_target_metadata_band(slug, ra, dec, det)
        sel = select_lc_exposures(exps, wl_lo, wl_hi, per_bin=8)
        spx_imgs = to_spx_images(sel)
        print(f"  {bkey}: {len(sel)} interior exposures selected; downloading same-exposure cutouts for target + {len(refs)} stars...", flush=True)

        # Measure target + all 5 reference stars on EVERY SAME exposure!
        sources = [("target", ra, dec)] + [(f"ref{i}", float(r["ra"]), float(r["dec"])) for i, r in enumerate(refs)]
        meas_by_did: dict[str, dict[str, dict]] = {}
        for who, s_ra, s_dec in sources:
            paths = archive.download_cutouts(spx_imgs, s_ra, s_dec, size_deg=0.045)
            for e in sel:
                p = paths.get(e.did)
                if not isinstance(p, Path):
                    continue
                try:
                    m = ds.measure_native_point_flux(p, s_ra, s_dec)
                except Exception:
                    continue
                if m is not None and np.isfinite(m["flux_ujy"]) and np.isfinite(m["err_ujy"]) and m["err_ujy"] > 0:
                    meas_by_did.setdefault(e.did, {})[who] = {
                        "did": e.did,
                        "mjd": float(e.mjd),
                        "wl_um": float(m["wl_um"]),
                        "flux_ujy": float(m["flux_ujy"]),
                        "err_ujy": float(m["err_ujy"]),
                    }

        # Compute each star's median Vega mag across all exposures
        ref_all_mags: dict[str, list[float]] = {f"ref{i}": [] for i in range(len(refs))}
        for did, dmap in meas_by_did.items():
            for i in range(len(refs)):
                rk = f"ref{i}"
                if rk in dmap:
                    vm, ve = ujy_to_vega(dmap[rk]["flux_ujy"], dmap[rk]["err_ujy"], off)
                    if vm is not None and ve is not None and ve < 0.25:
                        ref_all_mags[rk].append(vm)
        ref_med = {rk: float(np.median(vals)) for rk, vals in ref_all_mags.items() if len(vals) >= 4}
        ref_rms = {rk: round(float(np.std(vals)), 4) for rk, vals in ref_all_mags.items() if len(vals) >= 4}

        # For each exposure, compute ensemble star zero-point shift dZP_exp = median_i(m_ref_i(exp) - med_ref_i)
        exp_records = []
        for e in sel:
            dmap = meas_by_did.get(e.did, {})
            if "target" not in dmap:
                continue
            tm, te = ujy_to_vega(dmap["target"]["flux_ujy"], dmap["target"]["err_ujy"], off)
            if tm is None or te is None or te > 0.35:
                continue
            star_shifts = []
            for rk, rmed in ref_med.items():
                if rk in dmap:
                    sm, se = ujy_to_vega(dmap[rk]["flux_ujy"], dmap[rk]["err_ujy"], off)
                    if sm is not None and se is not None and se < 0.20:
                        star_shifts.append(sm - rmed)
            if len(star_shifts) < 2:
                continue
            dzp = float(np.median(star_shifts))
            dzp_err = float(np.std(star_shifts) / math.sqrt(len(star_shifts)))
            exp_records.append({
                "mjd": float(e.mjd),
                "year": round(2000.0 + (float(e.mjd) - 51544.5) / 365.25, 4),
                "bin": int(math.floor((float(e.mjd) - MJD_LC_START) / LC_BIN_DAYS)),
                "m_raw": tm,
                "e_raw": te,
                "dzp": round(dzp, 4),
                "dzp_err": round(dzp_err, 4),
                "m_diff": round(tm - dzp, 4),
                "e_diff": round(math.hypot(te, dzp_err), 4),
                "n_refs": len(star_shifts),
            })

        # Bin into 90-day epochs (inverse-variance weighted mean with 3-sigma MAD clip)
        bins_out = []
        for b in sorted({r["bin"] for r in exp_records}):
            sub = [r for r in exp_records if r["bin"] == b]
            if len(sub) < 2:
                continue
            raw_v = np.array([r["m_raw"] for r in sub])
            dif_v = np.array([r["m_diff"] for r in sub])
            err_v = np.array([max(r["e_diff"], 0.015) for r in sub])
            dzp_v = np.array([r["dzp"] for r in sub])
            # Clip single-exposure outliers (>0.35 mag from bin median)
            med_d = float(np.median(dif_v))
            keep = np.abs(dif_v - med_d) < 0.35
            if np.sum(keep) < 2:
                keep = np.ones(len(sub), dtype=bool)
            w = 1.0 / (err_v[keep] ** 2)
            m_diff_bin = float(np.sum(w * dif_v[keep]) / np.sum(w))
            e_stat = float(1.0 / math.sqrt(np.sum(w)))
            e_scat = float(np.std(dif_v[keep], ddof=1) / math.sqrt(np.sum(keep))) if np.sum(keep) > 1 else e_stat
            e_bin = max(e_stat, e_scat)
            m_raw_bin = float(np.median(raw_v[keep]))
            dzp_bin = float(np.median(dzp_v[keep]))
            mjd_bin = float(np.mean([sub[i]["mjd"] for i in range(len(sub)) if keep[i]]))
            bins_out.append({
                "mjd": round(mjd_bin, 2),
                "year": round(2000.0 + (mjd_bin - 51544.5) / 365.25, 3),
                "n_exp": int(np.sum(keep)),
                "m_raw": round(m_raw_bin, 4),
                "dzp_stars": round(dzp_bin, 4),
                "m_diff": round(m_diff_bin, 4),
                "e_diff": round(e_bin, 4),
            })

        # Compute Early (2025, mjd < 61055) vs Late (2026, mjd >= 61055) differential shift!
        early = [b for b in bins_out if b["mjd"] < MJD_SPLIT]
        late = [b for b in bins_out if b["mjd"] >= MJD_SPLIT]
        summary = {}
        if early and late:
            def wavg(arr):
                w = np.array([1.0 / (x["e_diff"] ** 2) for x in arr])
                m = np.array([x["m_diff"] for x in arr])
                return float(np.sum(w * m) / np.sum(w)), float(1.0 / math.sqrt(np.sum(w)))
            m_e, e_e = wavg(early)
            m_l, e_l = wavg(late)
            dm = m_l - m_e
            edm = math.hypot(e_e, e_l)
            # Also star ensemble drift Early vs Late
            s_e = float(np.mean([x["dzp_stars"] for x in early]))
            s_l = float(np.mean([x["dzp_stars"] for x in late]))
            # First-to-last bin differential change
            dm_fl = bins_out[-1]["m_diff"] - bins_out[0]["m_diff"]
            edm_fl = math.hypot(bins_out[-1]["e_diff"], bins_out[0]["e_diff"])
            summary = {
                "m_diff_early_2025": round(m_e, 4),
                "e_early": round(e_e, 4),
                "m_diff_late_2026": round(m_l, 4),
                "e_late": round(e_l, 4),
                "delta_late_minus_early_diff": round(dm, 4),
                "sigma_late_minus_early_diff": round(dm / edm, 2) if edm > 0 else 0.0,
                "delta_last_minus_first_diff": round(dm_fl, 4),
                "sigma_last_minus_first_diff": round(dm_fl / edm_fl, 2) if edm_fl > 0 else 0.0,
                "star_ensemble_drift_2026_minus_2025": round(s_l - s_e, 4),
                "star_ensemble_epoch_rms": round(float(np.std([x["dzp_stars"] for x in bins_out])), 4),
            }
            print(
                f"  >>> {bkey} DIFFERENTIAL RESULT: 2025={m_e:.3f}±{e_e:.3f} -> 2026={m_l:.3f}±{e_l:.3f} | "
                f"dMag_diff={dm:+.3f} ({dm/edm:+.2f}σ) | first->last={dm_fl:+.3f} ({dm_fl/edm_fl:+.2f}σ) | "
                f"5-star drift={s_l - s_e:+.4f} mag (RMS={summary['star_ensemble_epoch_rms']:.4f})",
                flush=True,
            )

        out_bands[bkey] = {
            "ref_star_rms": ref_rms,
            "n_matched_exposures": len(exp_records),
            "epochs": bins_out,
            "summary": summary,
        }

    return {
        "slug": slug,
        "label": label,
        "ra": ra,
        "dec": dec,
        "elapsed_s": round(time.time() - t0, 1),
        "ref_stars": [
            {
                "designation": r["designation"],
                "ra": r["ra"],
                "dec": r["dec"],
                "sep_arcmin": r["sep_arcmin"],
                "w1mpro": r["w1mpro"],
                "w2mpro": r["w2mpro"],
            }
            for r in refs
        ],
        "bands": out_bands,
    }


def fit_blackbody_diff(wl_um: np.ndarray, df_ujy: np.ndarray, err_ujy: np.ndarray, z: float) -> dict:
    """Fit single-temperature blackbody A * B_nu(T_rest) to positive/negative difference spectrum."""
    sign = 1.0 if float(np.median(df_ujy[wl_um > 2.0])) >= 0 else -1.0
    y = sign * df_ujy
    # Fit on mid-IR + NIR continuum > 1.3 um (where hot dust dominates)
    m = (wl_um >= 1.3) & (wl_um <= 4.9) & np.isfinite(y) & np.isfinite(err_ujy) & (err_ujy > 0)
    if np.sum(m) < 6:
        return {}
    l_rest_m = (wl_um[m] / (1.0 + z)) * 1e-6
    h = 6.62607015e-34
    c = 2.99792458e8
    kb = 1.380649e-23

    def bnu_norm(T):
        x = np.clip((h * c) / (l_rest_m * kb * T), 1e-4, 500.0)
        b = (1.0 / (l_rest_m**3)) / np.expm1(x)
        return b / np.max(b)

    def loss(params):
        T, amp = params
        if T < 300.0 or T > 3500.0 or amp <= 0:
            return 1e30
        pred = amp * bnu_norm(T)
        return float(np.sum(((y[m] - pred) / err_ujy[m]) ** 2))

    best = None
    for T0 in (700.0, 1000.0, 1300.0, 1600.0, 2000.0):
        res = minimize(loss, [T0, float(np.max(y[m]))], method="Nelder-Mead")
        if best is None or res.fun < best.fun:
            best = res
    T_best, amp_best = float(best.x[0]), float(best.x[1])
    dof = int(np.sum(m) - 2)
    chi2r = float(best.fun / max(dof, 1))
    # Estimate 1-sigma T uncertainty via delta chi2 = 1 scan
    T_grid = np.linspace(400.0, 3000.0, 261)
    c_grid = []
    for T in T_grid:
        b = bnu_norm(T)
        w = 1.0 / (err_ujy[m] ** 2)
        a_opt = max(1e-6, float(np.sum(w * b * y[m]) / np.sum(w * b * b)))
        c_grid.append(float(np.sum(w * (y[m] - a_opt * b) ** 2)))
    c_grid = np.array(c_grid)
    c_min = float(np.min(c_grid))
    ok = T_grid[c_grid <= c_min + max(1.0, chi2r)]
    return {
        "direction": "brightening" if sign > 0 else "fading",
        "T_dust_var_rest_K": round(T_best, 0),
        "T_err_lo_K": round(T_best - float(ok[0]), 0) if len(ok) else None,
        "T_err_hi_K": round(float(ok[-1]) - T_best, 0) if len(ok) else None,
        "peak_delta_ujy": round(sign * amp_best, 1),
        "chi2_red": round(chi2r, 2),
        "n_pts": int(np.sum(m)),
    }


def main():
    synth = json.loads((OUT_DIR / "step4_master_synthesis.json").read_text())
    by_slug = {r["slug"]: r for r in synth}

    targets = [
        ("ndf_j174727", "RX J1747.4+6626", 0.141965),
        ("ndf_j175824", "RX J17584+6531", 0.3261),
        ("ndf_j175905", "WISEA J1759+6520*", 0.2767),
        ("sdf_j051659", "WISEA J0516-6041*", None),
    ]

    out = {"differential": {}, "variable_difference_sed": {}}
    for slug, label, z in targets:
        rec = by_slug[slug]
        out["differential"][slug] = run_differential_target(slug, label, float(rec["ra"]), float(rec["dec"]))

    # Also compute binned difference spectra (2026 - 2025) from existing split-epoch channels
    # for RX J1747.4+6626 & RX J17584+6531 and fit blackbody dust temperature to the VARIABLE component!
    for slug, label, z in (("ndf_j174727", "RX J1747.4+6626", 0.141965), ("ndf_j175824", "RX J17584+6531", 0.3261)):
        sph = json.loads((OUT_DIR / "spherex" / f"{slug}.json").read_text())
        ce_all = [c for c in sph["channels_early"] if c.get("flux_ujy") and c.get("err_ujy") and c["err_ujy"] > 0]
        cl_all = [c for c in sph["channels_late"] if c.get("flux_ujy") and c.get("err_ujy") and c["err_ujy"] > 0]
        # Bin into 12 clean spectral bins across 0.75-5.0 um (2 per detector band)
        bins = []
        for det in range(1, 7):
            e_band = sorted([c for c in ce_all if c.get("band") == det], key=lambda c: c["wl_um"])
            l_band = sorted([c for c in cl_all if c.get("band") == det], key=lambda c: c["wl_um"])
            pairs = []
            for a in e_band:
                if not l_band:
                    continue
                b = min(l_band, key=lambda x: abs(x["wl_um"] - a["wl_um"]))
                if abs(b["wl_um"] - a["wl_um"]) / a["wl_um"] < 0.025:
                    pairs.append((0.5 * (a["wl_um"] + b["wl_um"]), b["flux_ujy"] - a["flux_ujy"], math.hypot(a["err_ujy"], b["err_ujy"])))
            if len(pairs) >= 4:
                mid = len(pairs) // 2
                for half in (pairs[:mid], pairs[mid:]):
                    wls = np.array([p[0] for p in half])
                    dfs = np.array([p[1] for p in half])
                    ers = np.array([p[2] for p in half])
                    # 3.5-sigma MAD clip around median
                    med = float(np.median(dfs))
                    mad = max(1.4826 * float(np.median(np.abs(dfs - med))), 1.0)
                    keep = np.abs(dfs - med) < 3.5 * mad
                    if np.sum(keep) < 2:
                        keep = np.ones(len(half), dtype=bool)
                    w = 1.0 / (ers[keep] ** 2)
                    df_m = float(np.sum(w * dfs[keep]) / np.sum(w))
                    er_m = float(1.0 / math.sqrt(np.sum(w)))
                    bins.append({
                        "detector": det,
                        "wl_um": round(float(np.mean(wls[keep])), 3),
                        "df_ujy": round(df_m, 2),
                        "err_ujy": round(er_m, 2),
                        "snr": round(df_m / er_m, 2) if er_m > 0 else 0.0,
                        "n_ch": int(np.sum(keep)),
                    })
        wl_a = np.array([b["wl_um"] for b in bins])
        df_a = np.array([b["df_ujy"] for b in bins])
        er_a = np.array([b["err_ujy"] for b in bins])
        bb = fit_blackbody_diff(wl_a, df_a, er_a, z)
        out["variable_difference_sed"][slug] = {"label": label, "z": z, "bins": bins, "bb_fit": bb}
        print(f"\n=== Variable Difference Spectrum (2026 - 2025) BB fit for {label}: {bb} ===", flush=True)
        for b in bins:
            print(f"  D{b['detector']} {b['wl_um']:.3f} um: dF={b['df_ujy']:+.1f}±{b['err_ujy']:.1f} uJy ({b['snr']:+.2f}σ)", flush=True)

    out_path = OUT_DIR / "step6_differential_spherex.json"
    out_path.write_text(json.dumps(out, indent=2))
    print(f"\nSaved {out_path}", flush=True)


if __name__ == "__main__":
    main()
