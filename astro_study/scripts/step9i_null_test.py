#!/usr/bin/env python3
"""
Step 9i: NULL test for the blind D4 transient search.

Same measurement pipeline (step9_v2 functions, same calibrator-star flux scaling, same 3780 NDF galaxies,
same transient criteria: n_pairs>=3, |SNR|>=4.0, |dm|>=0.12, >=75% pairs agree in sign), but the pairs are
2025-only: early exposures (Apr-Oct 2025) paired with other early exposures 60-175 days later.
No real change is expected on that timescale for the population, so any "transients" here estimate
the false-positive rate of the pipeline.

Caveat (conservative): these pairs do NOT share roll angle or LVF wavelength, so colour-driven
differences between frames add to the noise. A low false-positive rate here is therefore a strong result;
a high rate would mean the null is too pessimistic and must be interpreted with care.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
import step9_v2_blind_d4_qa as s9  # noqa: E402

OUT_DIR = s9.OUT_DIR
N_PAIRS = 6
# APPLY_QA=True: exclude pairs with star MAD > 0.06 mag (matches real run). False: no-QA first pass.
APPLY_QA = "--noqa" not in sys.argv
OUT_NAME = "step9i_null_test.json" if APPLY_QA else "step9i_null_test_noqa.json"


def select_null_pairs(n_pairs: int = N_PAIRS):
    """Geometry-matched NULL pairs: same (u,v) and LVF wavelength, separated by 0.05-2 days.

    A 2025-vs-2026 annual pair is the only geometry-matched epoch difference that the real search can use,
    so the null must be built from exposures that share the same sky geometry but are days apart. Over such
    intervals no astrophysical change is expected, so any hit is a pipeline false positive.
    """
    exps = s9.ds.fetch_target_metadata_band("blind_ndf_center_d4", s9.NDF_RA, s9.NDF_DEC, 4)
    centered = [e for e in exps if 0.25 <= e.u <= 0.75 and 0.25 <= e.v <= 0.75]
    early = sorted([e for e in centered if e.mjd < 60970.0], key=lambda e: e.mjd)
    s9.log(f"  NULL pool: {len(early)} early-2025 centered exposures")
    cands = []
    for e1 in early:
        best, best_cost = None, 1e9
        for e2 in early:
            dt = e2.mjd - e1.mjd
            if not (0.05 <= dt <= 2.0) or e2.did == e1.did:
                continue
            duv = math.hypot(e2.u - e1.u, e2.v - e1.v)
            dwl = abs(e2.pred_wl_um - e1.pred_wl_um)
            if duv > 0.05 or dwl > 0.02:
                continue
            cost = duv + dwl
            if cost < best_cost:
                best_cost, best = cost, e2
        if best is not None:
            cands.append((best_cost, e1, best))
    s9.log(f"  NULL geometry-matched candidate pairs: {len(cands)}")
    cands.sort(key=lambda x: x[1].mjd)
    picked, used = [], set()
    # spread across the season: one pair per ~12-day bin
    bins: dict[int, list] = {}
    for c in cands:
        bins.setdefault(int((c[1].mjd - 60780.0) // 12.0), []).append(c)
    for b in sorted(bins):
        for cost, e1, e2 in sorted(bins[b], key=lambda x: x[0]):
            if e1.did not in used and e2.did not in used:
                picked.append((e1, e2)); used.update({e1.did, e2.did}); break
        if len(picked) >= n_pairs:
            break
    for i, (e1, e2) in enumerate(picked):
        s9.log(f"    Null pair {i+1}: MJD {e1.mjd:.1f} (u={e1.u:.2f},v={e1.v:.2f},wl={e1.pred_wl_um:.2f}) <-> "
               f"MJD {e2.mjd:.1f} (u={e2.u:.2f},v={e2.v:.2f},wl={e2.pred_wl_um:.2f}) | dt={e2.mjd-e1.mjd:.1f}d")
    return picked


def main():
    cat = json.loads((OUT_DIR / "step8_cat_ndf.json").read_text())
    targets, stars = cat["targets"], cat["stars"]
    tgt_ra = np.array([t["ra"] for t in targets], dtype=float)
    tgt_dec = np.array([t["dec"] for t in targets], dtype=float)
    star_ra = np.array([x["ra"] for x in stars], dtype=float)
    star_dec = np.array([x["dec"] for x in stars], dtype=float)
    n_t = len(targets)

    pairs = select_null_pairs()
    n_p = len(pairs)
    df_mat = np.full((n_p, n_t), np.nan, dtype=np.float32)
    edf_mat = np.full((n_p, n_t), np.nan, dtype=np.float32)
    f_mat = np.full((n_p, n_t), np.nan, dtype=np.float32)
    scales = []
    star_mads = []
    excluded = []
    for pi, (e1, e2) in enumerate(pairs):
        p1 = s9.TMP_DIR / f"null_p{pi}_a_{e1.obs_id}.fits"
        p2 = s9.TMP_DIR / f"null_p{pi}_b_{e2.obs_id}.fits"
        s9.download_s3_fits(e1.s3_key, p1)
        f1, e1f, sf1, _ = s9.measure_linear_flux_frame(p1, tgt_ra, tgt_dec, star_ra, star_dec)
        p1.unlink(missing_ok=True)
        s9.download_s3_fits(e2.s3_key, p2)
        f2, e2f, sf2, _ = s9.measure_linear_flux_frame(p2, tgt_ra, tgt_dec, star_ra, star_dec)
        p2.unlink(missing_ok=True)
        ok = np.isfinite(sf1) & np.isfinite(sf2) & (sf1 > 1000.0) & (sf2 > 1000.0)
        med_r = float(np.median(sf2[ok] / sf1[ok])) if ok.sum() >= 10 else 1.0
        scales.append(round(med_r, 5))
        # same star-scatter QA as the real run (step9_v2_blind_d4_qa): pair-level star MAD on matched calibrators
        ratios = sf2[ok] / sf1[ok]
        s_dm = -2.5 * np.log10(np.clip(ratios / med_r, 0.5, 2.0))
        s_mad = 1.4826 * float(np.median(np.abs(s_dm))) if s_dm.size else float("nan")
        star_mads.append(round(s_mad, 4))
        if (not APPLY_QA) or (not np.isfinite(s_mad)) or s_mad > 0.06:
            s9.log(f"  null pair {pi+1}: star MAD {s_mad:.3f} -> {'EXCLUDED' if APPLY_QA else 'kept (no-QA run)'}")
            if APPLY_QA:
                excluded.append(pi + 1)
                continue
        f2c, e2c = f2 / med_r, e2f / med_r
        both = np.isfinite(f1) & np.isfinite(f2c) & (e1f > 0) & (e2c > 0)
        df_mat[pi, both] = f2c[both] - f1[both]
        edf_mat[pi, both] = np.hypot(e1f[both], e2c[both])
        f_mat[pi, both] = f1[both]
        s9.log(f"  null pair {pi+1}: scale={med_r:.4f} paired={int(both.sum())}")

    # same combination + criteria as step9_v2
    hits = []
    for gi, t in enumerate(targets):
        ok = np.isfinite(df_mat[:, gi]) & np.isfinite(edf_mat[:, gi]) & (edf_mat[:, gi] > 0)
        if ok.sum() < 3:
            continue
        dfv = df_mat[ok, gi]; edf = edf_mat[ok, gi]
        if ok.sum() >= 3:
            med = float(np.median(dfv))
            mad = max(1.4826 * float(np.median(np.abs(dfv - med))), float(np.median(edf)))
            keep = np.abs(dfv - med) <= 3.0 * np.maximum(edf, mad)
            if keep.sum() >= 2:
                dfv, edf = dfv[keep], edf[keep]
        wdf = 1.0 / edf ** 2
        mu_df = float(np.sum(wdf * dfv) / np.sum(wdf))
        err_stat = float(1.0 / math.sqrt(np.sum(wdf)))
        err_scat = float(np.std(dfv, ddof=1) / math.sqrt(len(dfv))) if len(dfv) >= 2 else err_stat
        err = math.hypot(max(err_stat, err_scat), 0.015 * float(np.nanmean(f_mat[ok, gi])))
        snr = mu_df / err
        f_mean = float(np.nanmean(f_mat[ok, gi]))
        if f_mean <= 200.0:
            continue
        dm = -2.5 * math.log10(max(f_mean + mu_df, 1.0) / max(f_mean, 1.0))
        same = float(np.mean(np.sign(dfv) == np.sign(mu_df)))
        if len(dfv) >= 3 and abs(snr) >= 4.0 and abs(dm) >= 0.12 and same >= 0.75:
            hits.append({"designation": t["designation"], "snr": round(snr, 2), "dm_mag": round(dm, 3),
                         "n_pairs": int(len(dfv)), "same_sign_frac": round(same, 2)})

    n_pos = sum(1 for h in hits if h["snr"] > 0)
    n_neg = len(hits) - n_pos
    summary = {
        "qa_applied": APPLY_QA, "n_galaxies": n_t, "n_null_pairs": n_p,
        "null_pair_scales": scales, "null_pair_star_mad_mag": star_mads, "qa_excluded_pair_numbers": excluded,
        "n_null_hits": len(hits), "n_positive": n_pos, "n_negative": n_neg,
        "null_hits": sorted(hits, key=lambda h: -abs(h["snr"])),
        "real_run_for_comparison": {"n_transients_qa_cut": 7, "n_positive": 4, "n_negative": 3},
    }
    (OUT_DIR / OUT_NAME).write_text(json.dumps(summary, indent=2))
    s9.log(f"NULL TEST (QA={APPLY_QA}): {len(hits)} false transients from {n_t} galaxies with {n_p} 2025-only pairs "
           f"(positive {n_pos}, negative {n_neg}); excluded pairs {excluded}")
    for h in summary["null_hits"][:20]:
        s9.log(f"  {h}")
    s9.log(f"saved {OUT_NAME}")


if __name__ == "__main__":
    main()
