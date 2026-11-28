#!/usr/bin/env python3
"""
Step 9d: Extend the Roll-Locked (+365.25d) Zero-Bias Full-Frame SPHEREx D4
         Blind Transient Engine to the South Deep Field (SDF, R=1.0 deg, 3.14 deg^2, 2,740 galaxies)
         so our blind post-NEOWISE 2025->2026 survey spans the FULL 10.2 deg^2 (NDF + SDF)!
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit")
sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
from backend.app import deep_field as df, deep_spectrum as ds
import step9_blind_d4_1yr_matched_roll_hunt as s9

OUT_DIR = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
TMP_DIR = Path("/tmp/spx_blind_d4_sdf")
TMP_DIR.mkdir(parents=True, exist_ok=True)
SDF_RA, SDF_DEC = 78.46601, -60.40548


def select_sdf_pairs(n_pairs: int = 6):
    exps = ds.fetch_target_metadata_band("blind_sdf_center_d4", SDF_RA, SDF_DEC, 4)
    centered = [e for e in exps if 0.22 <= e.u <= 0.78 and 0.22 <= e.v <= 0.78]
    early = [e for e in centered if e.mjd < 60970.0]
    late = [e for e in centered if e.mjd >= 61150.0]
    s9.log(f"  SDF D4 centered pool: {len(early)} Early-2025, {len(late)} Late-2026")
    candidates = []
    for e1 in early:
        best, best_cost = None, 1e9
        for e2 in late:
            dt = e2.mjd - e1.mjd
            if not (340.0 <= dt <= 395.0):
                continue
            duv = math.hypot(e2.u - e1.u, e2.v - e1.v)
            cost = abs(dt - 365.25) / 15.0 + duv * 8.0
            if cost < best_cost:
                best_cost, best = cost, e2
        if best is not None and best_cost < 2.5:
            candidates.append((best_cost, e1, best))
    candidates.sort(key=lambda x: x[1].mjd)
    by_bin = {}
    for item in candidates:
        b = int((item[1].mjd - 60780.0) // 18.0)
        by_bin.setdefault(b, []).append(item)
    picked, used = [], set()
    for b in sorted(by_bin):
        for cost, e1, e2 in sorted(by_bin[b], key=lambda x: x[0]):
            if e2.did not in used:
                picked.append((e1, e2))
                used.add(e2.did)
                break
        if len(picked) >= n_pairs:
            break
    s9.log(f"  Selected {len(picked)} matched 1-year roll-locked SDF D4 pairs:")
    for i, (e1, e2) in enumerate(picked):
        s9.log(f"    Pair {i+1}: 2025 MJD={e1.mjd:.1f} (u={e1.u:.2f},v={e1.v:.2f},wl={e1.pred_wl_um:.2f}) <-> 2026 MJD={e2.mjd:.1f} (u={e2.u:.2f},v={e2.v:.2f},wl={e2.pred_wl_um:.2f}) | dt={e2.mjd-e1.mjd:.1f}d")
    return picked


def main():
    t0 = time.time()
    s9.log("================ STEP 9d: SDF ROLL-LOCKED (+365d) ZERO-BIAS FULL-FIELD D4 BLIND HUNT ================")
    cat = json.loads((OUT_DIR / "step8_cat_sdf.json").read_text())
    targets, stars = cat["targets"], cat["stars"]
    s9.log(f"  Loaded SDF catalog: {len(targets)} clean extragalactic galaxies, {len(stars)} calibrator stars")

    tgt_ra = np.array([t["ra"] for t in targets], float)
    tgt_dec = np.array([t["dec"] for t in targets], float)
    star_ra = np.array([s["ra"] for s in stars], float)
    star_dec = np.array([s["dec"] for s in stars], float)

    pairs = select_sdf_pairs(n_pairs=6)
    n_p, n_t = len(pairs), len(targets)
    f25_mat = np.full((n_p, n_t), np.nan, np.float32)
    e25_mat = np.full((n_p, n_t), np.nan, np.float32)
    f26_mat = np.full((n_p, n_t), np.nan, np.float32)
    e26_mat = np.full((n_p, n_t), np.nan, np.float32)
    df_mat = np.full((n_p, n_t), np.nan, np.float32)
    edf_mat = np.full((n_p, n_t), np.nan, np.float32)

    pair_logs = []
    for pi, (e1, e2) in enumerate(pairs):
        p1 = TMP_DIR / f"p{pi}_2025.fits"
        p2 = TMP_DIR / f"p{pi}_2026.fits"
        tp0 = time.time()
        try:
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
            s_rms = 1.4826 * float(np.median(np.abs(s_dm)))
            if s_rms > 0.08:
                s9.log(f"  Pair [{pi+1}/{n_p}] SKIPPED (high star_MAD={s_rms:.4f} mag -> roll/pointing mismatch)")
                continue

            f26_cal = f26 / med_r
            e26_cal = e26 / med_r
            both = np.isfinite(f25) & np.isfinite(f26_cal) & (e25 > 0) & (e26_cal > 0)
            f25_mat[pi, both], e25_mat[pi, both] = f25[both], e25[both]
            f26_mat[pi, both], e26_mat[pi, both] = f26_cal[both], e26_cal[both]
            df_mat[pi, both] = f26_cal[both] - f25[both]
            edf_mat[pi, both] = np.hypot(e25[both], e26_cal[both])
            s9.log(
                f"  Pair [{pi+1}/{n_p}] {e1.mjd:.0f}->{e2.mjd:.0f} ({time.time()-tp0:.1f}s) | "
                f"scale={med_r:.4f} (n_stars={int(ratios.size)}, star_MAD={s_rms:.4f} mag) | "
                f"paired_galaxies={int(np.sum(both))}/{n_t}"
            )
            pair_logs.append({
                "mjd_2025": round(e1.mjd, 2), "mjd_2026": round(e2.mjd, 2),
                "scale_26_over_25": round(med_r, 5), "n_cal_stars": int(ratios.size),
                "star_mad_mag": round(s_rms, 4), "n_paired_galaxies": int(np.sum(both)),
            })
        except Exception as exc:
            s9.log(f"  Pair [{pi+1}/{n_p}] ERROR: {exc}")
            p1.unlink(missing_ok=True)
            p2.unlink(missing_ok=True)

    n_scanned, n_bright = 0, 0
    all_dm, transients = [], []
    for gi, t in enumerate(targets):
        ok = np.isfinite(df_mat[:, gi]) & np.isfinite(edf_mat[:, gi]) & (edf_mat[:, gi] > 0)
        n_ok = int(np.sum(ok))
        if n_ok < 2:
            continue
        n_scanned += 1
        f25, f26 = f25_mat[ok, gi], f26_mat[ok, gi]
        e25, e26 = e25_mat[ok, gi], e26_mat[ok, gi]
        dfv, edf = df_mat[ok, gi], edf_mat[ok, gi]
        if n_ok >= 3:
            med_df = float(np.median(dfv))
            mad_df = max(1.4826 * float(np.median(np.abs(dfv - med_df))), float(np.median(edf)))
            keep = np.abs(dfv - med_df) <= 3.0 * np.maximum(edf, mad_df)
            if int(np.sum(keep)) >= 2:
                f25, f26, e25, e26, dfv, edf = f25[keep], f26[keep], e25[keep], e26[keep], dfv[keep], edf[keep]
                n_ok = int(len(dfv))
        w25, w26, wdf = 1.0 / (e25 ** 2), 1.0 / (e26 ** 2), 1.0 / (edf ** 2)
        mu25, err25 = float(np.sum(w25 * f25) / np.sum(w25)), float(1.0 / math.sqrt(np.sum(w25)))
        mu26, err26 = float(np.sum(w26 * f26) / np.sum(w26)), float(1.0 / math.sqrt(np.sum(w26)))
        mu_df = float(np.sum(wdf * dfv) / np.sum(wdf))
        err_df = max(float(1.0 / math.sqrt(np.sum(wdf))), float(np.std(dfv, ddof=1) / math.sqrt(n_ok)) if n_ok >= 2 else 0.0)
        f_mean = 0.5 * (mu25 + mu26)
        if max(mu25 / max(err25, 1e-6), mu26 / max(err26, 1e-6)) < 5.0 or f_mean <= 0:
            continue
        n_bright += 1
        err_df_tot = math.hypot(err_df, 0.015 * f_mean)
        snr_var = mu_df / err_df_tot
        dm_mag = -2.5 * math.log10(max(mu26, 1.0) / max(mu25, 1.0)) if (mu25 > 0 and mu26 > 0) else (-9.9 if mu_df > 0 else 9.9)
        agree = float(np.mean(np.sign(dfv) == np.sign(mu_df)))
        if f_mean > 200.0 and abs(dm_mag) < 5.0:
            all_dm.append(dm_mag)
        if n_ok >= 3 and abs(snr_var) >= 4.0 and abs(dm_mag) >= 0.12 and agree >= 0.75:
            transients.append({
                **t, "n_pairs": n_ok, "f25_ujy": round(mu25, 1), "f26_ujy": round(mu26, 1),
                "df_ujy": round(mu_df, 1), "edf_ujy": round(err_df_tot, 1),
                "snr_var": round(snr_var, 2), "dm_mag_26_minus_25": round(dm_mag, 4),
                "same_sign_frac": round(agree, 2), "pair_dfs": [round(float(x), 1) for x in dfv],
            })

    transients.sort(key=lambda r: -abs(r["snr_var"]))
    arr = np.array(all_dm, float)
    med_dm = float(np.median(arr)) if arr.size else 0.0
    mad_dm = 1.4826 * float(np.median(np.abs(arr - med_dm))) if arr.size else 0.0
    out = {
        "elapsed_s": round(time.time() - t0, 1),
        "n_catalog_sdf_extragal": n_t,
        "n_scanned_ge2_pairs": n_scanned,
        "n_detected_snr5_ge2_pairs": n_bright,
        "field_median_dm_mag": round(med_dm, 4),
        "field_mad_dm_mag": round(mad_dm, 4),
        "n_transients_found": len(transients),
        "pairs": pair_logs,
        "transients": transients,
    }
    out_p = OUT_DIR / "step9d_blind_d4_sdf_transients.json"
    out_p.write_text(json.dumps(out, indent=2))
    s9.log(f"\n================ STEP 9d SDF COMPLETE ({out['elapsed_s']}s) ================")
    s9.log(f"  SDF scanned: {n_scanned}/{n_t} | High-S/N (>=5σ): {n_bright} | median={med_dm:+.4f}, MAD={mad_dm:.4f} mag")
    s9.log(f"  SDF Blind Transients found: {len(transients)}")
    for i, tr in enumerate(transients[:15]):
        s9.log(f"  [{i+1:2d}] {tr['designation']} W1={tr['w1']:.2f} (W1-W2={tr['w1w2']:+.2f}) | F25={tr['f25_ujy']:7.1f}->{tr['f26_ujy']:7.1f} ({tr['snr_var']:+6.2f}σ, dm={tr['dm_mag_26_minus_25']:+.3f}) n={tr['n_pairs']}")


if __name__ == "__main__":
    main()
