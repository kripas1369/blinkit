#!/usr/bin/env python3
"""
Step 9i: NULL test for the blind D4 transient search (geometry-matched, 1-2 day pairs).

Rewritten to use EXACTLY the real pipeline's combination and criteria (step9j.combine, which mirrors
step9_v2): same measurement, same star-based per-pair scale, same star-MAD QA (> 0.06 mag excluded),
same 3-sigma clip, same S/N>=5-in-one-epoch prefilter, same transient criteria (n>=3, |SNR|>=4,
|dm|>=0.12, >=75% sign agreement). No extra flux cut.

Null pairs share (u, v) and LVF wavelength and are 0.05-2 days apart, so no real change is expected.
Any hit is a pipeline false positive.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
import step9_v2_blind_d4_qa as s9  # noqa: E402
import step9j_year_scale_control as s9j  # noqa: E402

OUT_DIR = s9.OUT_DIR
N_PAIRS = 6
OUT_NAME = "step9i_null_test.json"


def select_null_pairs(n_pairs: int = N_PAIRS):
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
        s9.log(f"    Null pair {i+1}: MJD {e1.mjd:.1f} <-> MJD {e2.mjd:.1f} | dt={e2.mjd-e1.mjd:.1f}d")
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
    M = {k: np.full((n_p, n_t), np.nan, dtype=np.float64) for k in ("f1", "e1", "f2", "e2", "df", "edf")}
    n_s = len(stars)
    SM = {k: np.full((n_p, n_s), np.nan, dtype=np.float64) for k in ("f1", "e1", "f2", "e2", "df", "edf")}
    scales, star_mads, excluded = [], [], []
    for pi, (e1, e2) in enumerate(pairs):
        p1 = s9.TMP_DIR / f"null2_p{pi}_a_{e1.obs_id}.fits"
        p2 = s9.TMP_DIR / f"null2_p{pi}_b_{e2.obs_id}.fits"
        s9.download_s3_fits(e1.s3_key, p1)
        f1, e1f, sf1, se1 = s9.measure_linear_flux_frame(p1, tgt_ra, tgt_dec, star_ra, star_dec)
        p1.unlink(missing_ok=True)
        s9.download_s3_fits(e2.s3_key, p2)
        f2, e2f, sf2, se2 = s9.measure_linear_flux_frame(p2, tgt_ra, tgt_dec, star_ra, star_dec)
        p2.unlink(missing_ok=True)
        ok = np.isfinite(sf1) & np.isfinite(sf2) & (sf1 > 1000.0) & (sf2 > 1000.0)
        ratios = sf2[ok] / sf1[ok]
        med_r = float(np.median(ratios)) if ratios.size >= 10 else 1.0
        s_dm = -2.5 * np.log10(np.clip(ratios / med_r, 0.5, 2.0))
        s_mad = 1.4826 * float(np.median(np.abs(s_dm))) if s_dm.size else float("nan")
        scales.append(round(med_r, 5)); star_mads.append(round(s_mad, 4))
        qa_bad = (not np.isfinite(s_mad)) or s_mad > 0.06
        if qa_bad:
            excluded.append(pi + 1)
            s9.log(f"  null pair {pi+1}: star MAD {s_mad:.3f} -> EXCLUDED")
            continue
        f2c, e2c = f2 / med_r, e2f / med_r
        sf2c, se2c = sf2 / med_r, se2 / med_r
        sboth = np.isfinite(sf1) & np.isfinite(sf2c) & (se1 > 0) & (se2c > 0)
        SM["f1"][pi, sboth] = sf1[sboth]; SM["e1"][pi, sboth] = se1[sboth]
        SM["f2"][pi, sboth] = sf2c[sboth]; SM["e2"][pi, sboth] = se2c[sboth]
        SM["df"][pi, sboth] = sf2c[sboth] - sf1[sboth]
        SM["edf"][pi, sboth] = np.hypot(se1[sboth], se2c[sboth])
        both = np.isfinite(f1) & np.isfinite(f2c) & (e1f > 0) & (e2c > 0)
        M["f1"][pi, both] = f1[both]; M["e1"][pi, both] = e1f[both]
        M["f2"][pi, both] = f2c[both]; M["e2"][pi, both] = e2c[both]
        M["df"][pi, both] = f2c[both] - f1[both]
        M["edf"][pi, both] = np.hypot(e1f[both], e2c[both])
        s9.log(f"  null pair {pi+1}: scale={med_r:.4f} star_MAD={s_mad:.3f} paired={int(both.sum())}")

    snr, dm, same, npair, passed = s9j.combine(M["df"], M["edf"], M["f1"], M["f2"], M["e1"], M["e2"], n_t)
    # SAME criteria applied to calibrator stars (constant sources) as a within-run control
    s_snr, s_dm, s_same, s_np, s_pass = s9j.combine(SM["df"], SM["edf"], SM["f1"], SM["f2"], SM["e1"], SM["e2"], n_s)
    star_hits = [{"ra": round(float(star_ra[i]), 6), "dec": round(float(star_dec[i]), 6),
                  "snr": round(float(s_snr[i]), 2), "dm_mag": round(float(s_dm[i]), 3), "n_pairs": int(s_np[i])}
                 for i in np.where(s_pass)[0]]
    s9.log(f"  STAR control on the same null pairs: {len(star_hits)} hits from {n_s} stars")
    hits = []
    for gi in np.where(passed)[0]:
        hits.append({"designation": targets[gi]["designation"], "snr": round(float(snr[gi]), 2),
                     "dm_mag": round(float(dm[gi]), 3), "n_pairs": int(npair[gi]),
                     "same_sign_frac": round(float(same[gi]), 2)})
    n_pos = sum(1 for h in hits if h["snr"] > 0)
    summary = {
        "method": "step9j.combine (identical to step9_v2 transient criteria; no flux cut)",
        "n_galaxies": n_t, "n_null_pairs_requested": n_p,
        "null_pair_scales": scales, "null_pair_star_mad_mag": star_mads,
        "qa_excluded_pair_numbers": excluded,
        "n_null_hits": len(hits), "n_positive": n_pos, "n_negative": len(hits) - n_pos,
        "null_hits": sorted(hits, key=lambda h: -abs(h["snr"])),
        "real_run_for_comparison": {"n_transients_qa_cut": 7, "n_positive": 4, "n_negative": 3},
        "star_control_null_pairs": {"n_stars": int(n_s), "n_hits": len(star_hits), "hits": star_hits},
    }
    (OUT_DIR / OUT_NAME).write_text(json.dumps(summary, indent=2))
    s9.log(f"NULL TEST (fixed criteria): {len(hits)} hits from {n_t} galaxies with {n_p} pairs "
           f"(positive {n_pos}, negative {len(hits)-n_pos}); excluded pairs {excluded}")
    for h in summary["null_hits"]:
        s9.log(f"  {h}")
    s9.log(f"saved {OUT_NAME}")


if __name__ == "__main__":
    main()
