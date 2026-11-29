#!/usr/bin/env python3
"""
Step 9j: YEAR-SCALE CONTROL for the blind D4 search (same six 2025->2026 roll-locked pairs as step9).

Why: the step9i null used 1-2 day pairs, so it tests noise but not year-scale systematics (calibration drift,
detector or roll-dependent effects between 2025 and 2026). This control uses the SAME pairs as the real search
and asks two questions:

  (a) Stars: calibrator stars are constant sources. Their normalised 2026-minus-2025 residuals (after the same
      per-pair scale) should be N(0,1) in z if the error model is right. Any excess tail is a year-scale
      systematic that the galaxy search would also see.
  (b) Galaxies: the z-distribution of all 3,780 galaxies, and the number that pass the real search criteria,
      compared directly with the stars.

Same measurement, same QA (pair star-MAD > 0.06 mag excluded), same 3-sigma clip, same S/N>=5-in-one-epoch
prefilter, same criteria (n>=3, |SNR|>=4, |dm|>=0.12, >=75% sign agreement, f_mean>200 uJy) as step9_v2.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
import step9_v2_blind_d4_qa as s9  # noqa: E402

OUT = s9.OUT_DIR / "step9j_year_scale_control.json"
N_PAIRS_REAL = 7     # step9 selects 7 and excludes pair index 6 by QA
KEEP_PAIR_IDX = [0, 1, 2, 3, 4, 5]


def combine(df_mat, edf_mat, f25_mat, f26_mat, e25_mat, e26_mat, n_t):
    """Replicates step9_v2 per-target combination; returns per-target dict arrays."""
    z = np.full(n_t, np.nan)
    snr_arr = np.full(n_t, np.nan)
    dm_arr = np.full(n_t, np.nan)
    passed = np.zeros(n_t, dtype=bool)
    same_arr = np.full(n_t, np.nan)
    npair_arr = np.zeros(n_t, dtype=int)
    for gi in range(n_t):
        ok = np.isfinite(df_mat[:, gi]) & np.isfinite(edf_mat[:, gi]) & (edf_mat[:, gi] > 0)
        n_ok = int(np.sum(ok))
        if n_ok < 2:
            continue
        f25 = f25_mat[ok, gi]; f26 = f26_mat[ok, gi]
        e25 = e25_mat[ok, gi]; e26 = e26_mat[ok, gi]
        dfv = df_mat[ok, gi]; edf = edf_mat[ok, gi]
        if n_ok >= 3:
            med_df = float(np.median(dfv))
            mad_df = max(1.4826 * float(np.median(np.abs(dfv - med_df))), float(np.median(edf)))
            keep = np.abs(dfv - med_df) <= 3.0 * np.maximum(edf, mad_df)
            if int(np.sum(keep)) >= 2:
                f25, f26, e25, e26, dfv, edf = f25[keep], f26[keep], e25[keep], e26[keep], dfv[keep], edf[keep]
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
            -9.9 if mu_df > 0 else +9.9)
        same = float(np.mean(np.sign(dfv) == np.sign(mu_df)))
        snr_arr[gi] = snr; dm_arr[gi] = dm; same_arr[gi] = same; npair_arr[gi] = n_ok
        # Same as step9_v2 transient criteria (no flux cut; the f_mean>200 cut applies only to the population dm stats)
        if n_ok >= 3 and abs(snr) >= 4.0 and abs(dm) >= 0.12 and same >= 0.75:
            passed[gi] = True
    return snr_arr, dm_arr, same_arr, npair_arr, passed


def robust_stats(x):
    x = x[np.isfinite(x)]
    if x.size == 0:
        return {"n": 0}
    med = float(np.median(x))
    sig = 1.4826 * float(np.median(np.abs(x - med)))
    return {
        "n": int(x.size),
        "median": round(med, 3),
        "sigma_robust_MAD": round(sig, 3),
        "std": round(float(np.std(x)), 3),
        "frac_abs_gt_3": round(float(np.mean(np.abs(x) > 3.0)), 5),
        "n_abs_gt_3": int(np.sum(np.abs(x) > 3.0)),
        "n_abs_gt_4": int(np.sum(np.abs(x) >= 4.0)),
        "expected_abs_gt_3_gaussian": round(0.0027 * x.size, 2),
        "expected_abs_gt_4_gaussian": round(0.0000633 * x.size, 3),
    }


def main():
    t0 = time.time()
    s9.log("================ STEP 9j: YEAR-SCALE CONTROL (same 2025->2026 pairs as blind D4 search) ================")
    cat = json.loads((s9.OUT_DIR / "step8_cat_ndf.json").read_text())
    targets, stars = cat["targets"], cat["stars"]
    tgt_ra = np.array([t["ra"] for t in targets], dtype=float)
    tgt_dec = np.array([t["dec"] for t in targets], dtype=float)
    star_ra = np.array([x["ra"] for x in stars], dtype=float)
    star_dec = np.array([x["dec"] for x in stars], dtype=float)
    n_t = len(targets); n_s = len(stars)

    all_pairs = s9.select_matched_1yr_pairs(n_pairs=N_PAIRS_REAL)
    pairs = [all_pairs[i] for i in KEEP_PAIR_IDX if i < len(all_pairs)]
    n_p = len(pairs)
    s9.log(f"  pairs (same as real run, indices {KEEP_PAIR_IDX}): {n_p}")

    # galaxy matrices
    G = {k: np.full((n_p, n_t), np.nan, dtype=np.float32) for k in ("f25", "f26", "e25", "e26", "df", "edf")}
    # star matrices
    S = {k: np.full((n_p, n_s), np.nan, dtype=np.float32) for k in ("f25", "f26", "e25", "e26", "df", "edf")}
    pair_logs = []
    for pi, (e1, e2) in enumerate(pairs):
        p1 = s9.TMP_DIR / f"yr_p{pi}_2025_{e1.obs_id}.fits"
        p2 = s9.TMP_DIR / f"yr_p{pi}_2026_{e2.obs_id}.fits"
        tp = time.time()
        s9.download_s3_fits(e1.s3_key, p1)
        f25, e25, sf25, se25 = s9.measure_linear_flux_frame(p1, tgt_ra, tgt_dec, star_ra, star_dec)
        p1.unlink(missing_ok=True)
        s9.download_s3_fits(e2.s3_key, p2)
        f26, e26, sf26, se26 = s9.measure_linear_flux_frame(p2, tgt_ra, tgt_dec, star_ra, star_dec)
        p2.unlink(missing_ok=True)

        ok_s = np.isfinite(sf25) & np.isfinite(sf26) & (sf25 > 1000.0) & (sf26 > 1000.0)
        ratios = sf26[ok_s] / sf25[ok_s]
        med_r = float(np.median(ratios)) if ratios.size >= 10 else 1.0
        s_dm = -2.5 * np.log10(np.clip(ratios / med_r, 0.5, 2.0))
        s_mad = 1.4826 * float(np.median(np.abs(s_dm))) if s_dm.size else float("nan")
        qa_ok = bool(np.isfinite(s_mad) and s_mad <= 0.06)

        f26c, e26c = f26 / med_r, e26 / med_r
        sf26c, se26c = sf26 / med_r, se26 / med_r
        for mat, a, ea, b, eb, d_src in (
            (G, f25, e25, f26c, e26c, "g"),
            (S, sf25, se25, sf26c, se26c, "s"),
        ):
            both = np.isfinite(a) & np.isfinite(b) & (ea > 0) & (eb > 0)
            mat["f25"][pi, both] = a[both]; mat["e25"][pi, both] = ea[both]
            mat["f26"][pi, both] = b[both]; mat["e26"][pi, both] = eb[both]
            mat["df"][pi, both] = b[both] - a[both]
            mat["edf"][pi, both] = np.hypot(ea[both], eb[both])
        if not qa_ok:
            for mat in (G, S):
                mat["df"][pi, :] = np.nan; mat["edf"][pi, :] = np.nan
        pair_logs.append({"pair": pi + 1, "scale": round(med_r, 5), "star_mad_mag": round(s_mad, 4),
                          "qa_kept": qa_ok, "mjd_2025": round(e1.mjd, 2), "mjd_2026": round(e2.mjd, 2)})
        s9.log(f"  pair {pi+1}: scale={med_r:.5f} star_MAD={s_mad:.4f} qa_kept={qa_ok} ({time.time()-tp:.0f}s)")

    # ---- stars: normalised z-distribution + same criteria
    s_snr, s_dm, s_same, s_np, s_pass = combine(S["df"], S["edf"], S["f25"], S["f26"], S["e25"], S["e26"], n_s)
    # ---- galaxies: same criteria
    g_snr, g_dm, g_same, g_np, g_pass = combine(G["df"], G["edf"], G["f25"], G["f26"], G["e25"], G["e26"], n_t)

    # per-star pass list
    star_hits = []
    for si in np.where(s_pass)[0]:
        star_hits.append({"ra": round(float(star_ra[si]), 6), "dec": round(float(star_dec[si]), 6),
                          "snr": round(float(s_snr[si]), 2), "dm_mag": round(float(s_dm[si]), 3),
                          "n_pairs": int(s_np[si])})
    gal_hits = []
    for gi in np.where(g_pass)[0]:
        gal_hits.append({"designation": targets[gi]["designation"], "snr": round(float(g_snr[gi]), 2),
                         "dm_mag": round(float(g_dm[gi]), 3), "n_pairs": int(g_np[gi]),
                         "same_sign_frac": round(float(g_same[gi]), 2)})

    summary = {
        "elapsed_s": round(time.time() - t0, 1),
        "pairs": pair_logs,
        "n_pairs_qa_kept": int(sum(p["qa_kept"] for p in pair_logs)),
        "stars_snr_z_distribution": robust_stats(s_snr),
        "galaxies_snr_z_distribution": robust_stats(g_snr),
        "stars_passing_real_criteria": len(star_hits),
        "stars_passing_by_sign": {"positive": sum(1 for h in star_hits if h["snr"] > 0),
                                  "negative": sum(1 for h in star_hits if h["snr"] < 0)},
        "galaxies_passing_real_criteria": len(gal_hits),
        "galaxies_passing_by_sign": {"positive": sum(1 for h in gal_hits if h["snr"] > 0),
                                     "negative": sum(1 for h in gal_hits if h["snr"] < 0)},
        "star_hits": star_hits,
        "galaxy_hits": sorted(gal_hits, key=lambda h: -abs(h["snr"])),
        "note": ("Stars are constant sources, so their z-distribution after the per-pair scale is the year-scale "
                 "noise test. Galaxy hit count should reproduce the real blind run (7) if this pipeline matches step9_v2."),
    }
    OUT.write_text(json.dumps(summary, indent=2))
    s9.log(f"  stars: z sigma(MAD)={summary['stars_snr_z_distribution'].get('sigma_robust_MAD')} "
           f"|z|>=4 count={summary['stars_snr_z_distribution'].get('n_abs_gt_4')} "
           f"pass={len(star_hits)}")
    s9.log(f"  galaxies: z sigma(MAD)={summary['galaxies_snr_z_distribution'].get('sigma_robust_MAD')} "
           f"|z|>=4 count={summary['galaxies_snr_z_distribution'].get('n_abs_gt_4')} pass={len(gal_hits)}")
    s9.log(f"saved {OUT.name} ({summary['elapsed_s']} s)")


if __name__ == "__main__":
    main()
