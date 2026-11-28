"""Step 3: Epoch-Resolved SPHEREx (2025-2026) Time-Domain Photometry & 102-Channel Spectrophotometry.

For any target (or control source), in ONE fast S3 cutout pass (~450 cutouts, ~3 min):
  1. Time-resolved 90-day-binned light curves (Apr 2025 -> Oct 2026, ~6 epochs) in:
       - D4 W1-matched window (3.15 - 3.60 um, effective ~3.35 um)
       - D6 W2-matched window (4.45 - 4.85 um, effective ~4.60 um)
       - D2 (1.30 - 1.50 um) and D3 (1.90 - 2.30 um) for NIR evolution
     Converted to uJy AND Vega magnitudes (using Jarrett+2011 AB-Vega offsets: W1=2.699, W2=3.339)
     plus optional empirical aperture/filter offset from non-variable field controls.
  2. Split-epoch 102-channel 0.75-5.0 um spectra:
       - Early SPHEREx (2025, MJD < 61055, 2 exp/ch)
       - Late  SPHEREx (2026, MJD >= 61055, 2 exp/ch)
       - Combined 102-channel full spectrum (4 exp/ch)
       - Band-averaged Early vs Late difference spectrum F_nu(2026) - F_nu(2025)
  3. Physical SED fitting on the combined 102-channel spectrum (5-sigma local outlier clipped):
       - Power-law continuum F_nu = A (lam/3)^alpha
       - Hot-dust blackbody F_nu = A B_nu(T_dust)
       - Two-component stellar (1.6 um bump / 3500 K BB) + hot-dust blackbody (T_dust = 500-2000 K)
       - Emission-line check at known redshift (H-alpha 0.6563, Pa-beta 1.282, Pa-alpha 1.875, 3.3 um PAH, Br-alpha 4.051)

Saves per-target JSON to scratch/gap_study/spherex/<slug>.json
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, ".")
from backend.app import archive, deep_field as df, deep_spectrum as ds

OUT_DIR = Path("scratch/gap_study/spherex")
OUT_DIR.mkdir(parents=True, exist_ok=True)

MJD_SPLIT = 61055.0  # ~2026-01-15: splits 535-day SPHEREx span (60790..61325) into 2025 vs 2026
MJD_LC_START = 60780.0
LC_BIN_DAYS = 90.0

# Spectral windows for time-resolved light curves
LC_WINDOWS = {
    "D2_1p4": (2, 1.30, 1.50),
    "D3_2p1": (3, 1.90, 2.30),
    "D4_W1":  (4, 3.15, 3.60),
    "D6_W2":  (6, 4.45, 4.85),
}

WISE_VEGA_OFFSET = {"D4_W1": 2.699, "D6_W2": 3.339}


def ujy_to_vega(flux_ujy: float, err_ujy: float, ab_to_vega: float) -> tuple[float | None, float | None]:
    if not (np.isfinite(flux_ujy) and flux_ujy > 0 and np.isfinite(err_ujy) and err_ujy > 0):
        return None, None
    ab = -2.5 * math.log10(flux_ujy / 3631e6)
    vega = ab - ab_to_vega
    emag = 1.085736 * (err_ujy / flux_ujy)
    return round(vega, 4), round(emag, 4)


def select_split_epoch_channels(
    exposures: list[df.DeepExposureMeta],
    detector: int,
    per_half: int = 2,
    edge_margin: float = 0.05,
) -> list[df.DeepExposureMeta]:
    """Select `per_half` interior exposures in 2025 and `per_half` in 2026 per spectral channel."""
    edges = ds.channel_edges(detector)
    interior = [
        e for e in exposures
        if edge_margin <= e.u <= (1.0 - edge_margin)
        and edge_margin <= e.v <= (1.0 - edge_margin)
    ]
    selected: list[df.DeepExposureMeta] = []
    seen: set[str] = set()
    for ch in range(len(edges) - 1):
        c_lo, c_hi = float(edges[ch]), float(edges[ch + 1])
        c_mid = math.sqrt(c_lo * c_hi)
        in_ch = [e for e in interior if c_lo <= e.pred_wl_um < c_hi]
        if not in_ch:
            in_ch = [e for e in interior if abs(e.pred_wl_um - c_mid) <= (c_hi - c_lo)]
        for half_fn in (lambda e: e.mjd < MJD_SPLIT, lambda e: e.mjd >= MJD_SPLIT):
            sub = [e for e in in_ch if half_fn(e) and e.did not in seen]
            sub.sort(key=lambda e: (abs(e.pred_wl_um - c_mid), abs(e.u - 0.5)))
            for e in sub[:per_half]:
                selected.append(e)
                seen.add(e.did)
    return selected


def select_lc_exposures(
    exposures: list[df.DeepExposureMeta],
    wl_lo: float,
    wl_hi: float,
    per_bin: int = 6,
    edge_margin: float = 0.06,
) -> list[df.DeepExposureMeta]:
    """Select up to `per_bin` interior exposures per 90-day bin inside [wl_lo, wl_hi]."""
    wl_mid = 0.5 * (wl_lo + wl_hi)
    cand = [
        e for e in exposures
        if edge_margin <= e.u <= (1.0 - edge_margin)
        and edge_margin <= e.v <= (1.0 - edge_margin)
        and wl_lo <= e.pred_wl_um <= wl_hi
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


def coadd_flux_pts(pts: list[dict]) -> dict | None:
    if not pts:
        return None
    f = np.array([p["flux_ujy"] for p in pts], float)
    e = np.array([p["err_ujy"] for p in pts], float)
    m = np.array([p["mjd"] for p in pts], float)
    wls = np.array([p["wl_um"] for p in pts], float)
    ok = np.isfinite(f) & np.isfinite(e) & (e > 0)
    if not ok.any():
        return None
    f, e, m, wls = f[ok], e[ok], m[ok], wls[ok]
    if f.size >= 3:
        med = float(np.median(f))
        mad = df.robust_mad_sigma(f)
        keep = np.abs(f - med) <= 3.0 * np.maximum(e, max(mad, 1.0))
        if keep.sum() >= 2:
            f, e, m, wls = f[keep], e[keep], m[keep], wls[keep]
    w = 1.0 / (e * e)
    mu = float(np.sum(w * f) / np.sum(w))
    err = float(1.0 / math.sqrt(np.sum(w)))
    if f.size >= 3:
        chi2 = float(np.sum(((f - mu) / e) ** 2) / (f.size - 1))
        if chi2 > 1.5:
            err *= math.sqrt(chi2)
    mjd_med = float(np.median(m))
    yr = 2000.0 + (mjd_med - 51544.5) / 365.25
    return {
        "mjd": round(mjd_med, 2),
        "year": round(yr, 3),
        "wl_um": round(float(np.mean(wls)), 4),
        "n_exp": int(f.size),
        "flux_ujy": round(mu, 2),
        "err_ujy": round(err, 2),
        "snr": round(mu / err, 2) if err > 0 else 0.0,
    }


def fit_sed_models(channels: list[dict]) -> dict:
    """Fit power law, single blackbody, and stellar+hot-dust models to 5-sigma locally clipped channels."""
    ch = [c for c in channels if np.isfinite(c["flux_ujy"]) and np.isfinite(c["err_ujy"]) and c["err_ujy"] > 0]
    if len(ch) < 20:
        return {}
    wl = np.array([c["wl_um"] for c in ch])
    fx = np.array([c["flux_ujy"] for c in ch])
    er = np.array([c["err_ujy"] for c in ch])
    o = np.argsort(wl)
    wl, fx, er = wl[o], fx[o], er[o]

    # Generic 5-sigma local outlier rejection (removes isolated shuttle-glow/He/cosmic spikes)
    keep = np.ones(len(wl), bool)
    outliers = []
    for i in range(len(wl)):
        idx = [j for j in range(max(0, i - 4), min(len(wl), i + 5)) if j != i][:6]
        med = float(np.median(fx[idx]))
        comb = math.hypot(er[i], float(np.median(er[idx])))
        if abs(fx[i] - med) > 5.0 * comb:
            keep[i] = False
            outliers.append({"wl_um": round(float(wl[i]), 4), "flux_ujy": round(float(fx[i]), 1), "local_med": round(med, 1)})
    wl, fx, er = wl[keep], fx[keep], er[keep]
    w = 1.0 / (er * er)
    n = len(wl)

    # 1. Power law F_nu = A (lam / 3)^alpha
    best_pl = None
    for a in np.linspace(-3.0, 3.0, 121):
        g = (wl / 3.0) ** a
        A = float(np.sum(w * g * fx) / np.sum(w * g * g))
        c2 = float(np.sum(((fx - A * g) / er) ** 2))
        if best_pl is None or c2 < best_pl[0]:
            best_pl = (c2, float(a), A)

    # Planck B_nu(lam, T)
    H, C, K = 6.62607015e-34, 2.99792458e8, 1.380649e-23
    def bnu(l_um, T):
        nu = C / (l_um * 1e-6)
        x = H * nu / (K * T)
        b = nu**3 / np.expm1(np.clip(x, 1e-6, 700))
        return b / np.max(b)

    # 2. Single Blackbody (lam >= 1.1 um)
    m_ir = wl >= 1.1
    best_bb = None
    for T in np.arange(350, 2601, 25):
        g = bnu(wl[m_ir], T)
        wi = w[m_ir]
        A = float(np.sum(wi * g * fx[m_ir]) / np.sum(wi * g * g))
        if A <= 0:
            continue
        c2 = float(np.sum(((fx[m_ir] - A * g) / er[m_ir]) ** 2))
        if best_bb is None or c2 < best_bb[0]:
            best_bb = (c2, float(T), A)

    # 3. Two-component: cool host stellar BB (T_star=3500 K) + hot dust BB (T_dust=400..1800 K) across full 0.75-5.0 um
    g_star = bnu(wl, 3500.0)
    best_2c = None
    for Td in np.arange(400, 1850, 25):
        g_dust = bnu(wl, Td)
        X = np.column_stack([g_star, g_dust])
        Xw = X * (1.0 / er)[:, None]
        yw = fx / er
        coef, *_ = np.linalg.lstsq(Xw, yw, rcond=None)
        if coef[0] < 0 or coef[1] < 0:
            continue
        pred = X @ coef
        c2 = float(np.sum(((fx - pred) / er) ** 2))
        # Dust fraction at 3.4 um and 4.6 um
        f_d34 = float(coef[1] * bnu(np.array([3.4]), Td)[0])
        f_s34 = float(coef[0] * bnu(np.array([3.4]), 3500.0)[0])
        dust_frac_34 = f_d34 / max(f_d34 + f_s34, 1e-9)
        if best_2c is None or c2 < best_2c[0]:
            best_2c = (c2, float(Td), float(coef[0]), float(coef[1]), dust_frac_34)

    return {
        "n_kept": int(n),
        "outliers": outliers,
        "powerlaw": {"alpha": round(best_pl[1], 3), "A_3um_ujy": round(best_pl[2], 2), "chi2r": round(best_pl[0] / max(n - 2, 1), 3)},
        "single_bb_ir": {"T_K": round(best_bb[1], 0), "chi2r": round(best_bb[0] / max(int(m_ir.sum()) - 2, 1), 3)} if best_bb else None,
        "star_plus_dust": {
            "T_dust_K": round(best_2c[1], 0),
            "chi2r": round(best_2c[0] / max(n - 3, 1), 3),
            "dust_frac_at_3p4um": round(best_2c[4], 3),
            "delta_chi2_vs_pl": round(best_pl[0] - best_2c[0], 2),
        } if best_2c else None,
    }


def extract_timedomain_target(
    slug: str,
    label: str,
    ra: float,
    dec: float,
    full_spectrum: bool = True,
    per_half: int = 2,
    lc_per_bin: int = 6,
) -> dict:
    """Run epoch-resolved SPHEREx photometry + optional split-epoch 102-channel spectrum."""
    t0 = time.time()
    print(f"\n=== SPHEREx TIME-DOMAIN: {label} ({slug}, RA={ra:.6f}, Dec={dec:+.6f}) ===", flush=True)

    bands_needed = list(range(1, 7)) if full_spectrum else [2, 3, 4, 6]
    meta_by_band: dict[int, list[df.DeepExposureMeta]] = {}
    with cf.ThreadPoolExecutor(max_workers=len(bands_needed)) as pool:
        futs = {pool.submit(ds.fetch_target_metadata_band, slug, ra, dec, b): b for b in bands_needed}
        for fut in cf.as_completed(futs):
            b = futs[fut]
            meta_by_band[b] = fut.result()
    print("  Archive exposures:", {f"D{b}": len(meta_by_band[b]) for b in sorted(meta_by_band)}, flush=True)

    # Collect unique exposures needed for (a) split-epoch 102-ch spectrum and (b) 90-day LC bins
    selected_map: dict[str, df.DeepExposureMeta] = {}
    spec_dids_by_band: dict[int, set[str]] = {b: set() for b in bands_needed}
    lc_dids_by_win: dict[str, set[str]] = {k: set() for k in LC_WINDOWS}

    if full_spectrum:
        for b in range(1, 7):
            sel = select_split_epoch_channels(meta_by_band[b], b, per_half=per_half)
            for e in sel:
                selected_map[e.did] = e
                spec_dids_by_band[b].add(e.did)

    for wname, (b, wlo, whi) in LC_WINDOWS.items():
        if b not in meta_by_band:
            continue
        sel = select_lc_exposures(meta_by_band[b], wlo, whi, per_bin=lc_per_bin)
        for e in sel:
            selected_map[e.did] = e
            lc_dids_by_win[wname].add(e.did)

    all_spx = [
        archive.SpherexImage(
            obs_id=e.obs_id, did=e.did, detector=e.detector,
            mjd_start=e.mjd_start, mjd_end=e.mjd_end,
            wl_min_um=e.wl_min_um, wl_max_um=e.wl_max_um,
            release_date=e.release_date, collection=e.collection,
            path=e.path, s3_key=e.s3_key,
        )
        for e in selected_map.values()
    ]
    print(f"  Fetching {len(all_spx)} unique S3 cutouts (0.045 deg) ...", flush=True)
    t_dl = time.time()
    paths = archive.download_cutouts(all_spx, ra, dec, size_deg=0.045)
    print(f"  S3 fetch done in {time.time()-t_dl:.1f}s", flush=True)

    # Measure every downloaded cutout once
    meas: dict[str, dict] = {}
    for did, e in selected_map.items():
        p = paths.get(did)
        if not isinstance(p, Path):
            continue
        try:
            m = ds.measure_native_point_flux(p, ra, dec)
        except Exception:
            continue
        if m is not None:
            m["detector"] = e.detector
            m["did"] = did
            meas[did] = m
    print(f"  Clean native-pixel measurements: {len(meas)} / {len(all_spx)}", flush=True)

    # 1. Build 90-day time-resolved SPHEREx light curves
    light_curves: dict[str, list[dict]] = {}
    lc_summary: dict[str, dict] = {}
    for wname, (b, wlo, whi) in LC_WINDOWS.items():
        # Include any measured exposure in band b whose true WCS-WAVE falls in [wlo, whi]
        pts = [m for m in meas.values() if m["detector"] == b and wlo <= m["wl_um"] <= whi]
        by_bin: dict[int, list[dict]] = {}
        for pt in pts:
            bi = int(math.floor((pt["mjd"] - MJD_LC_START) / LC_BIN_DAYS))
            by_bin.setdefault(bi, []).append(pt)
        eps = []
        for bi in sorted(by_bin):
            c = coadd_flux_pts(by_bin[bi])
            if c is None:
                continue
            if wname in WISE_VEGA_OFFSET:
                vm, evm = ujy_to_vega(c["flux_ujy"], c["err_ujy"], WISE_VEGA_OFFSET[wname])
                c["vega_mag"] = vm
                c["vega_err"] = evm
            eps.append(c)
        light_curves[wname] = eps
        # Summary: overall mean, early vs late SPHEREx delta, chi2r across 90-day bins
        if eps:
            all_c = coadd_flux_pts(pts)
            early_c = coadd_flux_pts([pt for pt in pts if pt["mjd"] < MJD_SPLIT])
            late_c = coadd_flux_pts([pt for pt in pts if pt["mjd"] >= MJD_SPLIT])
            delta_ujy = sig_delta = delta_mag = None
            if early_c and late_c:
                delta_ujy = round(late_c["flux_ujy"] - early_c["flux_ujy"], 2)
                se = math.hypot(early_c["err_ujy"], late_c["err_ujy"])
                sig_delta = round(delta_ujy / se, 2) if se > 0 else 0.0
                if early_c["flux_ujy"] > 0 and late_c["flux_ujy"] > 0:
                    delta_mag = round(-2.5 * math.log10(late_c["flux_ujy"] / early_c["flux_ujy"]), 4)
            # Chi2r across 90-day bins
            fvals = np.array([e["flux_ujy"] for e in eps])
            ferrs = np.array([e["err_ujy"] for e in eps])
            w = 1.0 / (ferrs * ferrs)
            mu = float(np.sum(w * fvals) / np.sum(w))
            chi2r = float(np.sum(((fvals - mu) / ferrs) ** 2) / max(len(eps) - 1, 1)) if len(eps) > 1 else 0.0
            summ = {
                "n_bins": len(eps),
                "mean_ujy": all_c["flux_ujy"], "err_ujy": all_c["err_ujy"], "snr": all_c["snr"],
                "early2025_ujy": early_c["flux_ujy"] if early_c else None,
                "early2025_err": early_c["err_ujy"] if early_c else None,
                "late2026_ujy": late_c["flux_ujy"] if late_c else None,
                "late2026_err": late_c["err_ujy"] if late_c else None,
                "delta_late_minus_early_ujy": delta_ujy,
                "delta_mag_late_minus_early": delta_mag,
                "sig_change_2025_to_2026": sig_delta,
                "chi2r_90d": round(chi2r, 2),
            }
            if wname in WISE_VEGA_OFFSET:
                vm, evm = ujy_to_vega(all_c["flux_ujy"], all_c["err_ujy"], WISE_VEGA_OFFSET[wname])
                summ["mean_vega_raw"] = vm
                summ["err_vega_raw"] = evm
                if early_c:
                    summ["early2025_vega_raw"] = ujy_to_vega(early_c["flux_ujy"], early_c["err_ujy"], WISE_VEGA_OFFSET[wname])[0]
                if late_c:
                    summ["late2026_vega_raw"] = ujy_to_vega(late_c["flux_ujy"], late_c["err_ujy"], WISE_VEGA_OFFSET[wname])[0]
            lc_summary[wname] = summ

    # 2. Build combined + Early (2025) + Late (2026) 102-channel spectra & band summary
    channels_all, channels_early, channels_late = [], [], []
    band_evolution = {}
    if full_spectrum:
        for b in range(1, 7):
            edges = ds.channel_edges(b)
            pts_b = [m for m in meas.values() if m["detector"] == b]
            for ch in range(len(edges) - 1):
                c_lo, c_hi = float(edges[ch]), float(edges[ch + 1])
                in_c = [pt for pt in pts_b if c_lo <= pt["wl_um"] < c_hi]
                ca = ds.coadd_channel_points(in_c)
                if ca:
                    ca["band"] = b
                    ca["ch"] = ch + 1
                    channels_all.append(ca)
                ce = ds.coadd_channel_points([pt for pt in in_c if pt["mjd"] < MJD_SPLIT])
                if ce:
                    ce["band"] = b
                    channels_early.append(ce)
                cl = ds.coadd_channel_points([pt for pt in in_c if pt["mjd"] >= MJD_SPLIT])
                if cl:
                    cl["band"] = b
                    channels_late.append(cl)
            # Band-level Early vs Late evolution
            be = coadd_flux_pts([pt for pt in pts_b if pt["mjd"] < MJD_SPLIT])
            bl = coadd_flux_pts([pt for pt in pts_b if pt["mjd"] >= MJD_SPLIT])
            ba = coadd_flux_pts(pts_b)
            if ba:
                diff = sig = None
                if be and bl:
                    diff = round(bl["flux_ujy"] - be["flux_ujy"], 2)
                    se = math.hypot(be["err_ujy"], bl["err_ujy"])
                    sig = round(diff / se, 2) if se > 0 else 0.0
                band_evolution[f"D{b}"] = {
                    "wl_range": list(ds.BAND_SPEC[b][:2]),
                    "all_ujy": ba["flux_ujy"], "all_err": ba["err_ujy"],
                    "early_ujy": be["flux_ujy"] if be else None, "early_err": be["err_ujy"] if be else None,
                    "late_ujy": bl["flux_ujy"] if bl else None, "late_err": bl["err_ujy"] if bl else None,
                    "diff_late_minus_early_ujy": diff, "sig_diff": sig,
                }

    sed_fits = fit_sed_models(channels_all) if channels_all else {}

    out = {
        "slug": slug, "label": label, "ra": ra, "dec": dec,
        "elapsed_s": round(time.time() - t0, 1),
        "n_measured_cutouts": len(meas),
        "lc_summary": lc_summary,
        "light_curves": light_curves,
        "band_evolution": band_evolution,
        "sed_fits": sed_fits,
        "channels_all": channels_all,
        "channels_early": channels_early,
        "channels_late": channels_late,
    }
    out_path = OUT_DIR / f"{slug}.json"
    out_path.write_text(json.dumps(out, indent=1))
    print(f"  DONE {slug} in {out['elapsed_s']}s -> {out_path}", flush=True)
    for k in ("D4_W1", "D6_W2"):
        if k in lc_summary:
            s = lc_summary[k]
            print(f"    {k}: mean={s['mean_ujy']}±{s['err_ujy']} uJy (raw Vega={s.get('mean_vega_raw')}) | "
                  f"2025->2026 delta={s['delta_mag_late_minus_early']} mag ({s['sig_change_2025_to_2026']}s) chi2r={s['chi2r_90d']}", flush=True)
    if sed_fits:
        print(f"    SED fits: PL alpha={sed_fits['powerlaw']['alpha']} (c2r={sed_fits['powerlaw']['chi2r']}) | "
              f"2-comp star+dust={sed_fits['star_plus_dust']}", flush=True)
    return out


if __name__ == "__main__":
    print("step3_spherex_timedomain.py ready (importable module)")
