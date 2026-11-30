#!/usr/bin/env python3
"""
Step 9t: FULL 6-DETECTOR (D1-D6, 0.75-5.0 um) ROLL-LOCKED (+365.25d) INDEPENDENT-DATE
MULTI-DETECTOR BLIND SEARCH & MULTI-BAND VERIFICATION.

Why this is decisive:
  1. SPHEREx observes 6 detectors on TWO independent dichroic focal planes:
       - Short-wavelength (SW): D1 (0.75-1.10 um), D2 (1.11-1.65 um), D3 (1.66-2.43 um)
       - Long-wavelength  (LW): D4 (2.42-3.80 um), D5 (3.82-4.43 um), D6 (4.44-4.98 um)
     Each detector has its own HgCdTe array, electronics, LVF, background, and PSF.
  2. Unlike step9s (unpaired exposures, where LVF/position scatter was 0.16 mag and stars had
     a 2.4x year-to-year tail), roll-locked +365.25d pairs return to the SAME (u, v, lambda)
     one year later (star MAD ~0.03 mag).
  3. Unlike step9n/step9o (which allowed multiple same-day pairs), we enforce AT MOST ONE PAIR
     PER 12-DAY WINDOW per detector — strictly independent dates across the 2025->2026 season.
  4. On EVERY frame we measure ALL 3,780 NDF galaxies + 4 named sources + 1,166 calibrator
     stars in BOTH 3x3 and 5x5 apertures simultaneously.
  5. We test BOTH:
       - Named candidates (2MASS J175556, RX J1747, RX J17584, and withdrawn control J180306)
         across all 6 detectors (true roll-locked 0.75-5.0 um difference SED + aperture stability),
       - A full 6-detector coherent blind search across all 3,780 galaxies vs all 1,166 stars.
"""
from __future__ import annotations

import json
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
from scipy import ndimage

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
import step9_v2_blind_d4_qa as s9  # noqa: E402
import step9n_rxj1747_more_pairs as s9n  # noqa: E402

OUT = s9.OUT_DIR / "step9t_multidetector_roll_locked.json"
ARR_OUT = s9.OUT_DIR / "step9t_summary_arrays.npz"
CACHE = s9.OUT_DIR / "step9t_cache"
CACHE.mkdir(parents=True, exist_ok=True)

DETECTORS = [1, 2, 3, 4, 5, 6]
DET_LABELS = {
    1: "D1 (0.75-1.10 um)",
    2: "D2 (1.11-1.65 um)",
    3: "D3 (1.66-2.43 um)",
    4: "D4 (2.42-3.80 um)",
    5: "D5 (3.82-4.43 um)",
    6: "D6 (4.44-4.98 um)",
}
MAX_PAIRS_PER_DET = 10
BIN_DAYS = 12.0
MAD_QA_MAG = 0.06
MAX_WORKERS = 4


def select_indep_pairs(exps, bin_days=BIN_DAYS, max_pairs=MAX_PAIRS_PER_DET):
    """Select strictly independent-date roll-locked +365.25d pairs (at most 1 per bin_days)."""
    e25 = [e for e in exps if e.mjd < 61055.0]
    e26 = [e for e in exps if e.mjd >= 61055.0]
    cands = []
    for a in e25:
        for b in e26:
            dt = b.mjd - a.mjd
            if abs(dt - 365.25) > 15.0:
                continue
            duv = math.hypot(a.u - b.u, a.v - b.v)
            dwl = abs(a.pred_wl_um - b.pred_wl_um)
            if duv <= 0.05 and dwl <= 0.025:
                cands.append((duv + 2.0 * dwl + 0.001 * abs(dt - 365.25), a, b))
    cands.sort(key=lambda x: x[0])
    used_bins, used_a, used_b = set(), set(), set()
    out = []
    for _, a, b in cands:
        if a.obs_id in used_a or b.obs_id in used_b:
            continue
        bn = int(a.mjd // bin_days)
        if bn in used_bins:
            continue
        used_bins.add(bn)
        used_a.add(a.obs_id)
        used_b.add(b.obs_id)
        out.append((a, b))
        if len(out) >= max_pairs:
            break
    out.sort(key=lambda p: p[0].mjd)
    return out


def measure_frame_dual_aperture(
    fits_path: Path,
    tgt_ra: np.ndarray,
    tgt_dec: np.ndarray,
    star_ra: np.ndarray,
    star_dec: np.ndarray,
):
    """Measure BOTH 3x3 (half=1) and 5x5 (half=2) apertures on one SPHEREx L2 frame."""
    with fits.open(fits_path, memmap=False) as hdul:
        img = np.asarray(hdul["IMAGE"].data, dtype=np.float32)
        var = np.asarray(hdul["VARIANCE"].data, dtype=np.float32)
        flags = np.asarray(hdul["FLAGS"].data, dtype=np.uint32)
        img_hdr = hdul["IMAGE"].header
        flags_hdr = hdul["FLAGS"].header
        wcs = WCS(img_hdr)

    h, w = img.shape
    sig = np.sqrt(np.where(var > 0, var, np.nan)).astype(np.float32)
    bad_bits = s9.df.bad_pixel_bitmask(flags_hdr, s9.df.BAD_FLAG_NAMES)
    dil_bits = s9.df.bad_pixel_bitmask(flags_hdr, s9.df.DILATE_FLAG_NAMES)
    bad = ((flags & bad_bits) != 0) | (~np.isfinite(img)) | (~np.isfinite(sig)) | (sig <= 0)
    if dil_bits:
        hits = (flags & dil_bits) != 0
        bad = bad | ndimage.binary_dilation(hits, structure=np.ones((3, 3), dtype=bool))

    ay, ax = np.mgrid[-9:10, -9:10]
    r2 = ay * ay + ax * ax
    ann_sel = (r2 >= 16) & (r2 <= 81)
    ann_dy, ann_dx = ay[ann_sel], ax[ann_sel]
    conv = float(s9.MJY_SR_TO_UJY)

    def meas(ras: np.ndarray, decs: np.ndarray):
        n = len(ras)
        f3 = np.full(n, np.nan, dtype=np.float32)
        e3 = np.full(n, np.nan, dtype=np.float32)
        f5 = np.full(n, np.nan, dtype=np.float32)
        e5 = np.full(n, np.nan, dtype=np.float32)
        xf, yf = wcs.world_to_pixel_values(ras, decs)
        xc = np.rint(xf).astype(np.int32)
        yc = np.rint(yf).astype(np.int32)
        inside = np.isfinite(xf) & np.isfinite(yf) & (xc >= 14) & (xc < w - 14) & (yc >= 14) & (yc < h - 14)
        for i in np.where(inside)[0]:
            x0, y0 = int(xc[i]), int(yc[i])
            if np.any(bad[y0 - 1:y0 + 2, x0 - 1:x0 + 2]):
                continue
            yy = y0 + ann_dy
            xx = x0 + ann_dx
            ok_a = ~bad[yy, xx]
            if int(np.sum(ok_a)) < 25:
                continue
            av = img[yy[ok_a], xx[ok_a]]
            med = float(np.median(av))
            mad = 1.4826 * float(np.median(np.abs(av - med)))
            if mad > 0:
                av2 = av[np.abs(av - med) <= 3.0 * mad]
                if av2.size >= 20:
                    av = av2
                    med = float(np.median(av))
                    mad = 1.4826 * float(np.median(np.abs(av - med)))
            sky = med
            sky_err = mad / math.sqrt(max(av.size, 1))

            c3_i = img[y0 - 1:y0 + 2, x0 - 1:x0 + 2]
            c3_s = sig[y0 - 1:y0 + 2, x0 - 1:x0 + 2]
            f3[i] = float(np.sum(c3_i - sky)) * conv
            e3[i] = math.hypot(max(math.sqrt(float(np.sum(c3_s * c3_s))), mad * 3.0), 9.0 * sky_err) * conv

            if not np.any(bad[y0 - 2:y0 + 3, x0 - 2:x0 + 3]):
                c5_i = img[y0 - 2:y0 + 3, x0 - 2:x0 + 3]
                c5_s = sig[y0 - 2:y0 + 3, x0 - 2:x0 + 3]
                f5[i] = float(np.sum(c5_i - sky)) * conv
                e5[i] = math.hypot(max(math.sqrt(float(np.sum(c5_s * c5_s))), mad * 5.0), 25.0 * sky_err) * conv
        return f3, e3, f5, e5

    tf3, te3, tf5, te5 = meas(tgt_ra, tgt_dec)
    sf3, se3, sf5, se5 = meas(star_ra, star_dec)
    return tf3, te3, tf5, te5, sf3, se3, sf5, se5


def process_one_pair(det, pi, e1, e2, tgt_ra, tgt_dec, star_ra, star_dec):
    cpath = CACHE / f"d{det}_p{pi:02d}_{e1.obs_id}_{e2.obs_id}.npz"
    if cpath.exists():
        return det, pi, str(cpath), "cached"
    tp = time.time()
    p1 = s9.TMP_DIR / f"t9_d{det}_p{pi}_a_{e1.obs_id}.fits"
    p2 = s9.TMP_DIR / f"t9_d{det}_p{pi}_b_{e2.obs_id}.fits"
    try:
        s9.download_s3_fits(e1.s3_key, p1)
        a_res = measure_frame_dual_aperture(p1, tgt_ra, tgt_dec, star_ra, star_dec)
        p1.unlink(missing_ok=True)
        s9.download_s3_fits(e2.s3_key, p2)
        b_res = measure_frame_dual_aperture(p2, tgt_ra, tgt_dec, star_ra, star_dec)
        p2.unlink(missing_ok=True)
    except Exception as exc:  # noqa: BLE001
        p1.unlink(missing_ok=True)
        p2.unlink(missing_ok=True)
        return det, pi, None, f"ERROR: {exc}"

    tf3_1, te3_1, tf5_1, te5_1, sf3_1, se3_1, sf5_1, se5_1 = a_res
    tf3_2, te3_2, tf5_2, te5_2, sf3_2, se3_2, sf5_2, se5_2 = b_res

    def cal_scale(s1, se1, s2, se2):
        ok = (
            np.isfinite(s1) & np.isfinite(s2) & np.isfinite(se1) & np.isfinite(se2)
            & (se1 > 0) & (se2 > 0) & (s1 > 0) & (s2 > 0)
            & ((s1 / se1) >= 10.0) & ((s2 / se2) >= 10.0)
        )
        if int(ok.sum()) < 15:
            return float("nan"), float("nan"), int(ok.sum())
        ratios = s2[ok] / s1[ok]
        med_r = float(np.median(ratios))
        s_dm = -2.5 * np.log10(np.clip(ratios / med_r, 0.5, 2.0))
        s_mad = 1.4826 * float(np.median(np.abs(s_dm)))
        return med_r, s_mad, int(ok.sum())

    sc3, mad3, ns3 = cal_scale(sf3_1, se3_1, sf3_2, se3_2)
    sc5, mad5, ns5 = cal_scale(sf5_1, se5_1, sf5_2, se5_2)

    np.savez(
        cpath,
        det=np.int32(det),
        pi=np.int32(pi),
        mjd1=np.float64(e1.mjd),
        mjd2=np.float64(e2.mjd),
        wl1=np.float64(e1.pred_wl_um),
        wl2=np.float64(e2.pred_wl_um),
        sc3=np.float64(sc3),
        mad3=np.float64(mad3),
        ns3=np.int32(ns3),
        sc5=np.float64(sc5),
        mad5=np.float64(mad5),
        ns5=np.int32(ns5),
        tf3_1=tf3_1, te3_1=te3_1, tf3_2=tf3_2, te3_2=te3_2,
        tf5_1=tf5_1, te5_1=te5_1, tf5_2=tf5_2, te5_2=te5_2,
        sf3_1=sf3_1, se3_1=se3_1, sf3_2=sf3_2, se3_2=se3_2,
        sf5_1=sf5_1, se5_1=se5_1, sf5_2=sf5_2, se5_2=se5_2,
    )
    return det, pi, str(cpath), f"sc3={sc3:.4f} mad3={mad3:.4f} n*={ns3} ({time.time()-tp:.0f}s)"


def combine_detailed(df_mat, edf_mat, f25_mat, f26_mat, e25_mat, e26_mat, df5_mat, n_t):
    """Exact step9_v2/step9j per-target combination, plus mu_df, err_tot, mu25, mu26, and df5/df3."""
    snr_arr = np.full(n_t, np.nan)
    dm_arr = np.full(n_t, np.nan)
    mu_df_arr = np.full(n_t, np.nan)
    err_df_arr = np.full(n_t, np.nan)
    mu25_arr = np.full(n_t, np.nan)
    mu26_arr = np.full(n_t, np.nan)
    same_arr = np.full(n_t, np.nan)
    npair_arr = np.zeros(n_t, dtype=int)
    passed = np.zeros(n_t, dtype=bool)
    ap_ratio = np.full(n_t, np.nan)
    mu_df5_arr = np.full(n_t, np.nan)

    for gi in range(n_t):
        ok = np.isfinite(df_mat[:, gi]) & np.isfinite(edf_mat[:, gi]) & (edf_mat[:, gi] > 0)
        n_ok = int(np.sum(ok))
        if n_ok < 2:
            continue
        f25 = f25_mat[ok, gi]; f26 = f26_mat[ok, gi]
        e25 = e25_mat[ok, gi]; e26 = e26_mat[ok, gi]
        dfv = df_mat[ok, gi]; edf = edf_mat[ok, gi]
        df5v = df5_mat[ok, gi]
        if n_ok >= 3:
            med_df = float(np.median(dfv))
            mad_df = max(1.4826 * float(np.median(np.abs(dfv - med_df))), float(np.median(edf)))
            keep = np.abs(dfv - med_df) <= 3.0 * np.maximum(edf, mad_df)
            if int(np.sum(keep)) >= 2:
                f25, f26, e25, e26, dfv, edf, df5v = (
                    f25[keep], f26[keep], e25[keep], e26[keep], dfv[keep], edf[keep], df5v[keep]
                )
                n_ok = int(len(dfv))
        w25 = 1.0 / (e25 ** 2); w26 = 1.0 / (e26 ** 2); wdf = 1.0 / (edf ** 2)
        mu25 = float(np.sum(w25 * f25) / np.sum(w25)); err25 = float(1.0 / math.sqrt(np.sum(w25)))
        mu26 = float(np.sum(w26 * f26) / np.sum(w26)); err26 = float(1.0 / math.sqrt(np.sum(w26)))
        mu_df = float(np.sum(wdf * dfv) / np.sum(wdf))
        err_df_stat = float(1.0 / math.sqrt(np.sum(wdf)))
        err_df_scat = float(np.std(dfv, ddof=1) / math.sqrt(n_ok)) if n_ok >= 2 else err_df_stat
        err_df = max(err_df_stat, err_df_scat)
        f_mean = 0.5 * (mu25 + mu26)
        if max(mu25 / max(err25, 1e-6), mu26 / max(err26, 1e-6)) < 5.0 or f_mean <= 0:
            continue
        err_df_tot = math.hypot(err_df, 0.015 * f_mean)
        snr = mu_df / err_df_tot
        dm = -2.5 * math.log10(max(mu26, 1.0) / max(mu25, 1.0)) if (mu25 > 0 and mu26 > 0) else (
            -9.9 if mu_df > 0 else +9.9
        )
        same = float(np.mean(np.sign(dfv) == np.sign(mu_df)))
        snr_arr[gi] = snr
        dm_arr[gi] = dm
        mu_df_arr[gi] = mu_df
        err_df_arr[gi] = err_df_tot
        mu25_arr[gi] = mu25
        mu26_arr[gi] = mu26
        same_arr[gi] = same
        npair_arr[gi] = n_ok
        ok5 = np.isfinite(df5v)
        if int(ok5.sum()) >= 2:
            m5 = float(np.median(df5v[ok5]))
            mu_df5_arr[gi] = m5
            if abs(mu_df) > 1e-6:
                ap_ratio[gi] = m5 / mu_df
        if n_ok >= 3 and abs(snr) >= 4.0 and abs(dm) >= 0.12 and same >= 0.75:
            passed[gi] = True
    return {
        "snr": snr_arr, "dm": dm_arr, "mu_df": mu_df_arr, "err_df": err_df_arr,
        "mu25": mu25_arr, "mu26": mu26_arr, "same": same_arr, "n_pairs": npair_arr,
        "passed": passed, "ap_ratio": ap_ratio, "mu_df5": mu_df5_arr,
    }


def robust_sigma(x):
    x = x[np.isfinite(x)]
    return float(1.4826 * np.median(np.abs(x - np.median(x)))) if x.size else float("nan")


def main():
    t0 = time.time()
    s9.log("================ STEP 9t: 6-DETECTOR (D1-D6) ROLL-LOCKED INDEPENDENT-DATE TEST ================")
    cat = json.loads((s9.OUT_DIR / "step8_cat_ndf.json").read_text())
    targets, stars = cat["targets"], cat["stars"]
    n_gal = len(targets)
    named = s9n.NAMED
    tgt_ra = np.concatenate([np.array([t["ra"] for t in targets], float), np.array([x[1] for x in named], float)])
    tgt_dec = np.concatenate([np.array([t["dec"] for t in targets], float), np.array([x[2] for x in named], float)])
    star_ra = np.array([x["ra"] for x in stars], float)
    star_dec = np.array([x["dec"] for x in stars], float)
    n_t, n_s = len(tgt_ra), len(star_ra)

    tasks = []
    pairs_by_det = {}
    for det in DETECTORS:
        exps = s9.ds.fetch_target_metadata_band(f"blind_ndf_center_d{det}", s9.NDF_RA, s9.NDF_DEC, det)
        pairs = select_indep_pairs(exps, bin_days=BIN_DAYS, max_pairs=MAX_PAIRS_PER_DET)
        pairs_by_det[det] = pairs
        s9.log(f"  D{det}: {len(pairs)} independent pairs selected")
        for pi, (e1, e2) in enumerate(pairs):
            tasks.append((det, pi, e1, e2))

    cached_paths = {d: {} for d in DETECTORS}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {
            ex.submit(process_one_pair, det, pi, e1, e2, tgt_ra, tgt_dec, star_ra, star_dec): (det, pi)
            for det, pi, e1, e2 in tasks
        }
        done = 0
        for fut in as_completed(futs):
            done += 1
            det, pi, cpath, status = fut.result()
            if cpath:
                cached_paths[det][pi] = Path(cpath)
            s9.log(f"  [{done}/{len(tasks)}] D{det} p{pi+1}: {status}")

    # ---- Per-detector combination ----
    det_summary = {}
    G_snr = np.full((6, n_t), np.nan)
    G_zcal = np.full((6, n_t), np.nan)
    G_dm = np.full((6, n_t), np.nan)
    G_df = np.full((6, n_t), np.nan)
    G_edf = np.full((6, n_t), np.nan)
    G_ap = np.full((6, n_t), np.nan)
    G_np = np.zeros((6, n_t), dtype=int)
    G_pass = np.zeros((6, n_t), dtype=bool)
    G_mu25 = np.full((6, n_t), np.nan)
    G_mu26 = np.full((6, n_t), np.nan)

    S_snr = np.full((6, n_s), np.nan)
    S_zcal = np.full((6, n_s), np.nan)
    S_dm = np.full((6, n_s), np.nan)
    S_ap = np.full((6, n_s), np.nan)
    S_pass = np.zeros((6, n_s), dtype=bool)

    for di, det in enumerate(DETECTORS):
        cpaths = [cached_paths[det][pi] for pi in sorted(cached_paths[det])]
        n_p = len(cpaths)
        G_m = {k: np.full((n_p, n_t), np.nan) for k in ("f1", "e1", "f2", "e2", "df", "edf", "df5")}
        S_m = {k: np.full((n_p, n_s), np.nan) for k in ("f1", "e1", "f2", "e2", "df", "edf", "df5")}
        pair_meta = []
        for idx, cp in enumerate(cpaths):
            z = np.load(cp)
            sc3 = float(z["sc3"]); mad3 = float(z["mad3"])
            sc5 = float(z["sc5"]); mad5 = float(z["mad5"])
            qa_ok = bool(np.isfinite(sc3) and np.isfinite(mad3) and mad3 <= MAD_QA_MAG)
            pair_meta.append({
                "mjd_2025": round(float(z["mjd1"]), 2),
                "mjd_2026": round(float(z["mjd2"]), 2),
                "wl_um": round(0.5 * (float(z["wl1"]) + float(z["wl2"])), 3),
                "scale3": round(sc3, 5) if np.isfinite(sc3) else None,
                "star_mad3": round(mad3, 4) if np.isfinite(mad3) else None,
                "star_mad5": round(mad5, 4) if np.isfinite(mad5) else None,
                "n_cal_stars": int(z["ns3"]),
                "qa_kept": qa_ok,
            })
            if not qa_ok:
                continue
            for mat, pfx in ((G_m, "t"), (S_m, "s")):
                a = z[f"{pfx}f3_1"].astype(float); ea = z[f"{pfx}e3_1"].astype(float)
                b = z[f"{pfx}f3_2"].astype(float) / sc3; eb = z[f"{pfx}e3_2"].astype(float) / sc3
                both = np.isfinite(a) & np.isfinite(b) & (ea > 0) & (eb > 0)
                mat["f1"][idx, both] = a[both]; mat["e1"][idx, both] = ea[both]
                mat["f2"][idx, both] = b[both]; mat["e2"][idx, both] = eb[both]
                mat["df"][idx, both] = b[both] - a[both]
                mat["edf"][idx, both] = np.hypot(ea[both], eb[both])
                if np.isfinite(sc5) and sc5 > 0:
                    a5 = z[f"{pfx}f5_1"].astype(float); b5 = z[f"{pfx}f5_2"].astype(float) / sc5
                    ok5 = np.isfinite(a5) & np.isfinite(b5)
                    mat["df5"][idx, ok5] = b5[ok5] - a5[ok5]

        gres = combine_detailed(G_m["df"], G_m["edf"], G_m["f1"], G_m["f2"], G_m["e1"], G_m["e2"], G_m["df5"], n_t)
        sres = combine_detailed(S_m["df"], S_m["edf"], S_m["f1"], S_m["f2"], S_m["e1"], S_m["e2"], S_m["df5"], n_s)

        sig_star = robust_sigma(sres["snr"])
        cal_fac = max(1.0, sig_star) if np.isfinite(sig_star) else 1.0

        G_snr[di] = gres["snr"]; G_zcal[di] = gres["snr"] / cal_fac
        G_dm[di] = gres["dm"]; G_df[di] = gres["mu_df"]; G_edf[di] = gres["err_df"]
        G_ap[di] = gres["ap_ratio"]; G_np[di] = gres["n_pairs"]; G_pass[di] = gres["passed"]
        G_mu25[di] = gres["mu25"]; G_mu26[di] = gres["mu26"]

        S_snr[di] = sres["snr"]; S_zcal[di] = sres["snr"] / cal_fac
        S_dm[di] = sres["dm"]; S_ap[di] = sres["ap_ratio"]; S_pass[di] = sres["passed"]

        det_summary[f"D{det}"] = {
            "label": DET_LABELS[det],
            "n_pairs_measured": n_p,
            "n_pairs_qa_kept": int(sum(1 for p in pair_meta if p["qa_kept"])),
            "median_star_mad3_kept": round(float(np.median([p["star_mad3"] for p in pair_meta if p["qa_kept"]])), 4)
            if any(p["qa_kept"] for p in pair_meta) else None,
            "star_snr_robust_sigma": round(sig_star, 3) if np.isfinite(sig_star) else None,
            "cal_factor_used": round(cal_fac, 3),
            "galaxies_scanned": int(np.sum(np.isfinite(G_snr[di, :n_gal]))),
            "galaxy_blind_hits": int(G_pass[di, :n_gal].sum()),
            "stars_scanned": int(np.sum(np.isfinite(S_snr[di]))),
            "star_blind_hits": int(S_pass[di].sum()),
            "pairs": pair_meta,
        }
        s9.log(f"  D{det} summary: qa={det_summary[f'D{det}']['n_pairs_qa_kept']}/{n_p}, "
               f"star_sig={sig_star:.2f}, gal_hits={det_summary[f'D{det}']['galaxy_blind_hits']}, "
               f"star_hits={det_summary[f'D{det}']['star_blind_hits']}")

    # ---- Multi-detector coherent statistics (all 3,780 galaxies vs all 1,166 stars) ----
    def multi_det_metrics(Z_mat, DM_mat, AP_mat):
        n_obj = Z_mat.shape[1]
        n_cov = np.sum(np.isfinite(Z_mat), axis=0)
        z_sum = np.nansum(Z_mat, axis=0)
        with np.errstate(invalid="ignore", divide="ignore"):
            z_coh = np.where(n_cov >= 3, z_sum / np.sqrt(n_cov), np.nan)
        sgn = np.sign(z_coh)
        n_same_sig2 = np.zeros(n_obj, dtype=int)
        n_same_sig3 = np.zeros(n_obj, dtype=int)
        sw_lw_agree = np.zeros(n_obj, dtype=bool)
        med_ap = np.full(n_obj, np.nan)
        for i in range(n_obj):
            if not np.isfinite(z_coh[i]) or sgn[i] == 0:
                continue
            zi = Z_mat[:, i]
            same_s = np.isfinite(zi) & (np.sign(zi) == sgn[i])
            n_same_sig2[i] = int(np.sum(same_s & (np.abs(zi) >= 2.0)))
            n_same_sig3[i] = int(np.sum(same_s & (np.abs(zi) >= 3.0)))
            sw_ok = bool(np.any(same_s[:3] & (np.abs(zi[:3]) >= 2.0)))
            lw_ok = bool(np.any(same_s[3:] & (np.abs(zi[3:]) >= 2.0)))
            sw_lw_agree[i] = sw_ok and lw_ok
            sig_ap = AP_mat[same_s & (np.abs(zi) >= 2.0), i]
            sig_ap = sig_ap[np.isfinite(sig_ap)]
            if sig_ap.size:
                med_ap[i] = float(np.median(sig_ap))
        return z_coh, n_cov, n_same_sig2, n_same_sig3, sw_lw_agree, med_ap

    g_zcoh, g_ncov, g_ns2, g_ns3, g_swlw, g_apmed = multi_det_metrics(G_zcal, G_dm, G_ap)
    s_zcoh, s_ncov, s_ns2, s_ns3, s_swlw, s_apmed = multi_det_metrics(S_zcal, S_dm, S_ap)

    # Multi-detector coherent hit definition:
    # |Z_coh| >= 4.0, >= 3 detectors with |z_cal| >= 2.0 same sign, BOTH SW & LW focal planes agree!
    g_multi_hit = (np.abs(g_zcoh[:n_gal]) >= 4.0) & (g_ns2[:n_gal] >= 3) & g_swlw[:n_gal]
    s_multi_hit = (np.abs(s_zcoh) >= 4.0) & (s_ns2 >= 3) & s_swlw

    pop_abs = np.abs(g_zcoh[:n_gal][np.isfinite(g_zcoh[:n_gal])])
    star_abs = np.abs(s_zcoh[np.isfinite(s_zcoh)])

    def build_obj_report(gi, name, extra=None):
        rec = {
            "name": name,
            "Z_coh_6det": round(float(g_zcoh[gi]), 3) if np.isfinite(g_zcoh[gi]) else None,
            "n_det_covered": int(g_ncov[gi]),
            "n_det_same_sign_ge2s": int(g_ns2[gi]),
            "n_det_same_sign_ge3s": int(g_ns3[gi]),
            "sw_and_lw_focal_planes_agree": bool(g_swlw[gi]),
            "median_ap_ratio_df5_df3_sig_dets": round(float(g_apmed[gi]), 3) if np.isfinite(g_apmed[gi]) else None,
            "rank_among_3780_galaxies": int(np.sum(pop_abs >= abs(g_zcoh[gi]))) if np.isfinite(g_zcoh[gi]) else None,
            "n_stars_with_abs_Zcoh_ge_this": int(np.sum(star_abs >= abs(g_zcoh[gi]))) if np.isfinite(g_zcoh[gi]) else None,
            "per_detector": {},
        }
        if extra:
            rec.update(extra)
        for di, det in enumerate(DETECTORS):
            rec["per_detector"][f"D{det}"] = {
                "n_pairs": int(G_np[di, gi]),
                "mu25_ujy": round(float(G_mu25[di, gi]), 1) if np.isfinite(G_mu25[di, gi]) else None,
                "mu26_ujy": round(float(G_mu26[di, gi]), 1) if np.isfinite(G_mu26[di, gi]) else None,
                "df_ujy": round(float(G_df[di, gi]), 1) if np.isfinite(G_df[di, gi]) else None,
                "err_ujy": round(float(G_edf[di, gi]), 1) if np.isfinite(G_edf[di, gi]) else None,
                "dm_mag": round(float(G_dm[di, gi]), 3) if np.isfinite(G_dm[di, gi]) else None,
                "snr_raw": round(float(G_snr[di, gi]), 2) if np.isfinite(G_snr[di, gi]) else None,
                "z_cal": round(float(G_zcal[di, gi]), 2) if np.isfinite(G_zcal[di, gi]) else None,
                "ap_ratio_df5_df3": round(float(G_ap[di, gi]), 3) if np.isfinite(G_ap[di, gi]) else None,
                "passes_single_det": bool(G_pass[di, gi]),
            }
        return rec

    named_reports = {}
    for k, (name, ra, dec) in enumerate(named):
        named_reports[name] = build_obj_report(n_gal + k, name, {"ra": ra, "dec": dec})

    top_idx = np.argsort(-np.where(np.isfinite(g_zcoh[:n_gal]), np.abs(g_zcoh[:n_gal]), -1.0))[:20]
    top_galaxies = [
        build_obj_report(int(i), targets[int(i)]["designation"], {
            "ra": targets[int(i)]["ra"], "dec": targets[int(i)]["dec"],
            "w1": targets[int(i)].get("w1"), "w1w2": targets[int(i)].get("w1w2"),
            "passes_multi_det_swlw": bool(g_multi_hit[int(i)]),
        })
        for i in top_idx if np.isfinite(g_zcoh[int(i)])
    ]

    top_star_idx = np.argsort(-np.where(np.isfinite(s_zcoh), np.abs(s_zcoh), -1.0))[:10]
    top_stars = [
        {
            "idx": int(i),
            "Z_coh_6det": round(float(s_zcoh[int(i)]), 3),
            "n_det_covered": int(s_ncov[int(i)]),
            "n_det_same_sign_ge2s": int(s_ns2[int(i)]),
            "sw_and_lw_agree": bool(s_swlw[int(i)]),
            "z_cal_D1_to_D6": [round(float(S_zcal[d, int(i)]), 2) if np.isfinite(S_zcal[d, int(i)]) else None for d in range(6)],
        }
        for i in top_star_idx if np.isfinite(s_zcoh[int(i)])
    ]

    summary = {
        "elapsed_s": round(time.time() - t0, 1),
        "design": {
            "detectors": DETECTORS,
            "max_pairs_per_det": MAX_PAIRS_PER_DET,
            "min_pair_spacing_days": BIN_DAYS,
            "qa_star_mad_cut_mag": MAD_QA_MAG,
            "multi_det_hit_rule": "|Z_coh| >= 4.0 AND >=3 detectors with |z_cal|>=2.0 same sign AND both SW (D1-D3) & LW (D4-D6) focal planes agree",
        },
        "per_detector": det_summary,
        "multi_detector_population": {
            "galaxies_with_ge3_det": int(pop_abs.size),
            "stars_with_ge3_det": int(star_abs.size),
            "galaxy_Zcoh_robust_sigma": round(robust_sigma(g_zcoh[:n_gal]), 3),
            "star_Zcoh_robust_sigma": round(robust_sigma(s_zcoh), 3),
            "galaxy_max_abs_Zcoh": round(float(np.max(pop_abs)), 3) if pop_abs.size else None,
            "star_max_abs_Zcoh": round(float(np.max(star_abs)), 3) if star_abs.size else None,
            "galaxy_multi_det_swlw_hits": int(g_multi_hit.sum()),
            "star_multi_det_swlw_hits": int(s_multi_hit.sum()),
            "expected_galaxy_hits_from_stars": round(float(s_multi_hit.sum()) / max(1, star_abs.size) * pop_abs.size, 2),
        },
        "named_sources": named_reports,
        "top20_galaxies_by_abs_Zcoh": top_galaxies,
        "top10_stars_by_abs_Zcoh": top_stars,
    }
    OUT.write_text(json.dumps(summary, indent=2))
    np.savez(
        ARR_OUT,
        G_snr=G_snr, G_zcal=G_zcal, G_dm=G_dm, G_df=G_df, G_edf=G_edf, G_ap=G_ap, G_np=G_np,
        G_mu25=G_mu25, G_mu26=G_mu26, G_pass=G_pass,
        S_snr=S_snr, S_zcal=S_zcal, S_dm=S_dm, S_ap=S_ap, S_pass=S_pass,
        g_zcoh=g_zcoh, s_zcoh=s_zcoh, g_swlw=g_swlw, s_swlw=s_swlw,
    )
    s9.log(f"saved {OUT.name} ({summary['elapsed_s']} s)")
    s9.log(f"  MULTI-DET SW+LW HITS: galaxies={int(g_multi_hit.sum())}/{pop_abs.size}, "
           f"stars={int(s_multi_hit.sum())}/{star_abs.size}, "
           f"star_max|Zcoh|={summary['multi_detector_population']['star_max_abs_Zcoh']}")
    for name, rec in named_reports.items():
        zlist = [rec["per_detector"][f"D{d}"]["z_cal"] for d in DETECTORS]
        s9.log(f"  {name}: Z_coh={rec['Z_coh_6det']} (rank {rec['rank_among_3780_galaxies']}/3780, "
               f"SW+LW={rec['sw_and_lw_focal_planes_agree']}, ap={rec['median_ap_ratio_df5_df3_sig_dets']}) D1-6={zlist}")


if __name__ == "__main__":
    main()
