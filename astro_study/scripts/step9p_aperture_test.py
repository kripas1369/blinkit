#!/usr/bin/env python3
"""
Step 9p: APERTURE-DEPENDENCE TEST for the 24 matched 2025->2026 pairs (step9n selection).

Question: is the strongest candidate (2MASS J175556, and the other population hits) point-like?
A real nuclear change inside a compact AGN should give the same flux difference (uJy) in a 3x3 and a 5x5
aperture, because the nucleus is inside both. An extended-source or PSF/aperture systematic changes with
aperture size. So for each source and each pair we compare df(5x5) with df(3x3).

Method: identical to step9_v2 measurement, except the core half-width is a parameter
(half=1 -> 3x3, the blind search; half=2 -> 5x5). Background annulus unchanged (r = 4..9 px).
Sources: named candidates + the 5 population blind hits from step9o + calibrator stars (for the scale and
for a point-source control of the aperture ratio).
Output: per-source df3, df5 per pair, weighted mean ratio df5/df3, and the stars' ratio spread.
"""
from __future__ import annotations

import json
import math
import sys
import time

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
from scipy import ndimage

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
import step9_v2_blind_d4_qa as s9  # noqa: E402
import step9n_rxj1747_more_pairs as s9n  # noqa: E402
from backend.app import deep_field as df  # noqa: E402

OUT = s9.OUT_DIR / "step9p_aperture_test.json"
POP_HITS = ["J175504.85+662825.3", "J175553.36+675618.5", "J180259.20+673720.0", "J175451.48+670030.5"]


def measure_aperture(fits_path, ras, decs, star_ras, star_decs, half: int):
    """Same as step9_v2.measure_linear_flux_frame with a parameterised core half-width."""
    with fits.open(fits_path, memmap=False) as hdul:
        img = np.asarray(hdul["IMAGE"].data, dtype=np.float32)
        var = np.asarray(hdul["VARIANCE"].data, dtype=np.float32)
        flags = np.asarray(hdul["FLAGS"].data, dtype=np.uint32)
        img_hdr = hdul["IMAGE"].header
        flags_hdr = hdul["FLAGS"].header
        wcs = WCS(img_hdr)
    h, w = img.shape
    sig = np.sqrt(np.where(var > 0, var, np.nan)).astype(np.float32)
    bad_bits = df.bad_pixel_bitmask(flags_hdr, df.BAD_FLAG_NAMES)
    dil_bits = df.bad_pixel_bitmask(flags_hdr, df.DILATE_FLAG_NAMES)
    bad = ((flags & bad_bits) != 0) | (~np.isfinite(img)) | (~np.isfinite(sig)) | (sig <= 0)
    if dil_bits:
        hits = (flags & dil_bits) != 0
        bad = bad | ndimage.binary_dilation(hits, structure=np.ones((3, 3), dtype=bool))
    ay, ax = np.mgrid[-9:10, -9:10]
    r2 = ay * ay + ax * ax
    ann_sel = (r2 >= 16) & (r2 <= 81)
    ann_dy, ann_dx = ay[ann_sel], ax[ann_sel]

    def meas(rr, dd):
        n = len(rr)
        flx = np.full(n, np.nan)
        err = np.full(n, np.nan)
        xf, yf = wcs.world_to_pixel_values(rr, dd)
        xc = np.rint(xf).astype(np.int32)
        yc = np.rint(yf).astype(np.int32)
        m = half
        inside = np.isfinite(xf) & np.isfinite(yf) & (xc >= 14) & (xc < w - 14) & (yc >= 14) & (yc < h - 14)
        for i in np.where(inside)[0]:
            x0, y0 = int(xc[i]), int(yc[i])
            if np.any(bad[y0 - m:y0 + m + 1, x0 - m:x0 + m + 1]):
                continue
            core_i = img[y0 - m:y0 + m + 1, x0 - m:x0 + m + 1]
            core_s = sig[y0 - m:y0 + m + 1, x0 - m:x0 + m + 1]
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
            f_mjy = float(np.sum(core_i - sky))
            f_err = math.sqrt(float(np.sum(core_s * core_s)))
            e_err = mad * 3.0
            tot_err = math.hypot(max(f_err, e_err), (2 * m + 1) ** 2 * sky_err)
            flx[i] = f_mjy * s9.MJY_SR_TO_UJY
            err[i] = tot_err * s9.MJY_SR_TO_UJY
        return flx, err

    return meas(ras, decs), meas(star_ras, star_decs)


def main():
    t0 = time.time()
    s9.log("================ STEP 9p: APERTURE TEST (3x3 vs 5x5) ON 24 MATCHED PAIRS ================")
    cat = json.loads((s9.OUT_DIR / "step8_cat_ndf.json").read_text())
    targets, stars = cat["targets"], cat["stars"]
    by_name = {t["designation"]: t for t in targets}
    sources = [(n, ra, dec) for n, ra, dec in s9n.NAMED]
    for d in POP_HITS:
        t = by_name[d]
        sources.append((d, t["ra"], t["dec"]))
    src_ra = np.array([x[1] for x in sources], float)
    src_dec = np.array([x[2] for x in sources], float)
    star_ra = np.array([x["ra"] for x in stars], float)
    star_dec = np.array([x["dec"] for x in stars], float)

    exps = s9.ds.fetch_target_metadata_band("blind_ndf_center_d4", s9.NDF_RA, s9.NDF_DEC, 4)
    pairs = s9n.select_all_matched(exps, 24)

    per_pair = []
    for pi, (e1, e2) in enumerate(pairs):
        tp = time.time()
        p1 = s9.TMP_DIR / f"ap_{pi}_a_{e1.obs_id}.fits"
        p2 = s9.TMP_DIR / f"ap_{pi}_b_{e2.obs_id}.fits"
        try:
            s9.download_s3_fits(e1.s3_key, p1)
            a1_s, a1_c = measure_aperture(p1, src_ra, src_dec, star_ra, star_dec, 1)
            a2_s, a2_c = measure_aperture(p1, src_ra, src_dec, star_ra, star_dec, 2)
            p1.unlink(missing_ok=True)
            s9.download_s3_fits(e2.s3_key, p2)
            b1_s, b1_c = measure_aperture(p2, src_ra, src_dec, star_ra, star_dec, 1)
            b2_s, b2_c = measure_aperture(p2, src_ra, src_dec, star_ra, star_dec, 2)
            p2.unlink(missing_ok=True)
        except Exception as exc:  # noqa: BLE001
            s9.log(f"  pair {pi+1}: ERROR {exc}")
            continue
        f1_3, e1_3 = a1_s; f2_3, e2_3 = b1_s
        f1_5, e1_5 = a2_s; f2_5, e2_5 = b2_s
        s1, se1 = a1_c; s2, se2 = b1_c
        s1_5, se1_5 = a2_c; s2_5, se2_5 = b2_c
        ok = np.isfinite(s1) & np.isfinite(s2) & (s1 > 1000.0) & (s2 > 1000.0)
        ratios = s2[ok] / s1[ok]
        med_r = float(np.median(ratios)) if ratios.size >= 10 else float("nan")
        s_dm = -2.5 * np.log10(np.clip(ratios / med_r, 0.5, 2.0))
        s_mad = 1.4826 * float(np.median(np.abs(s_dm))) if s_dm.size else float("nan")
        qa_ok = bool(np.isfinite(s_mad) and s_mad <= 0.06)
        ok5 = np.isfinite(s1_5) & np.isfinite(s2_5) & (s1_5 > 1000.0) & (s2_5 > 1000.0)
        r5 = s2_5[ok5] / s1_5[ok5]
        med5 = float(np.median(r5)) if r5.size >= 10 else float("nan")
        d5 = -2.5 * np.log10(np.clip(r5 / med5, 0.5, 2.0))
        s_mad5 = 1.4826 * float(np.median(np.abs(d5))) if d5.size else float("nan")
        src_out = []
        for k, (name, _, _) in enumerate(sources):
            ok_k3 = np.isfinite(f1_3[k]) and np.isfinite(f2_3[k])
            ok_k5 = np.isfinite(f1_5[k]) and np.isfinite(f2_5[k])
            src_out.append({
                "name": name,
                "df3": float(f2_3[k] / med_r - f1_3[k]) if ok_k3 else None,
                "edf3": float(math.hypot(e1_3[k], e2_3[k] / med_r)) if ok_k3 else None,
                "df5": float(f2_5[k] / med5 - f1_5[k]) if ok_k5 else None,
                "edf5": float(math.hypot(e1_5[k], e2_5[k] / med5)) if ok_k5 else None,
            })
        per_pair.append({"pair": pi + 1, "mjd_2025": round(e1.mjd, 2), "mjd_2026": round(e2.mjd, 2),
                         "scale3": round(med_r, 5), "scale5": round(med5, 5),
                         "star_mad3": round(s_mad, 4), "star_mad5": round(s_mad5, 4),
                         "qa_kept": qa_ok, "sources": src_out,
                         "star_df_ratio_5_over_3_mad": None})
        s9.log(f"  pair {pi+1}/{len(pairs)} star_MAD3={s_mad:.3f} star_MAD5={s_mad5:.3f} qa={qa_ok} ({time.time()-tp:.0f}s)")
        (s9.OUT_DIR / "step9p_checkpoint.json").write_text(json.dumps(per_pair, indent=1))

    # Per-source aperture comparison over QA-kept pairs
    per_src = {}
    for k, (name, _, _) in enumerate(sources):
        rows = [p["sources"][k] for p in per_pair if p["qa_kept"] and p["sources"][k]["df3"] is not None
                and p["sources"][k]["df5"] is not None]
        if len(rows) < 3:
            per_src[name] = {"n_pairs": len(rows)}
            continue
        df3 = np.array([r["df3"] for r in rows]); df5 = np.array([r["df5"] for r in rows])
        e3 = np.array([r["edf3"] for r in rows]); e5 = np.array([r["edf5"] for r in rows])
        ratio = df5 / df3
        w3 = 1 / e3 ** 2; w5 = 1 / e5 ** 2
        mu3 = float(np.sum(w3 * df3) / np.sum(w3)); mu5 = float(np.sum(w5 * df5) / np.sum(w5))
        err3 = float(1 / math.sqrt(np.sum(w3))); err5 = float(1 / math.sqrt(np.sum(w5)))
        per_src[name] = {
            "n_pairs": len(rows),
            "mean_df3_ujy": round(mu3, 1), "snr3": round(mu3 / err3, 2),
            "mean_df5_ujy": round(mu5, 1), "snr5": round(mu5 / err5, 2),
            "median_ratio_df5_over_df3": round(float(np.median(ratio)), 3),
            "ratio_spread_mad": round(1.4826 * float(np.median(np.abs(ratio - np.median(ratio)))), 3),
        }
    # Star-based control of the aperture ratio: stars are point sources (should match exactly)
    star_ratio_mad = [p["star_mad3"] for p in per_pair if p["qa_kept"]]
    out = {"elapsed_s": round(time.time() - t0, 1), "n_pairs": len(pairs),
           "n_qa_kept": int(sum(p["qa_kept"] for p in per_pair)),
           "per_source": per_src, "per_pair": per_pair,
           "note": ("A compact nuclear change should give df5 close to df3 (nucleus inside both apertures); an "
                    "extended-source or PSF systematic should not. Median df5/df3 near 1 with small spread = point-like.")}
    OUT.write_text(json.dumps(out, indent=2))
    s9.log(f"saved {OUT.name} ({out['elapsed_s']} s)")
    for name, rec in per_src.items():
        s9.log(f"  {name}: {rec}")


if __name__ == "__main__":
    main()
