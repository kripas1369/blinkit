#!/usr/bin/env python3
"""
Step 9k: TAIL DIAGNOSTICS for the 2025->2026 roll-locked D4 pairs (same six pairs as step9j).

Goals
  1. Save per-source, per-pair residuals so every number can be traced.
  2. Trace the step9j discrepancy (real run passed 7 galaxies, step9j passed 6; J175944.21+654811.3 was the 7th).
  3. Test whether the heavy galaxy tail depends on source brightness or AllWISE W1 magnitude (a proxy for
     extended-source systematics versus a real effect).
  4. Put the named candidates (RX J1747, RX J17584, J175556, J180306, J175944, J175515) through the same
     pipeline and report their z-scores against the stars and the galaxy tail.

Same measurement, QA, clip and criteria as step9_v2 / step9j. Named candidates are measured as extra sources.
"""
from __future__ import annotations

import json
import math
import sys
import time

import numpy as np

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
import step9_v2_blind_d4_qa as s9  # noqa: E402
import step9j_year_scale_control as s9j  # noqa: E402

OUT_JSON = s9.OUT_DIR / "step9k_tail_diagnostics.json"
OUT_NPZ = s9.OUT_DIR / "step9k_matrices.npz"

NAMED = [
    ("RX J1747.4+6626", 266.86322, 66.43993),
    ("RX J17584+6531", 269.60092, 65.51875),
    ("J175556.84+654051.8", 268.98686, 65.68109),
    ("J180306.31+674930.6", 270.776332, 67.82517),
    ("J175944.21+654811.3", 269.934235, 65.803158),
    ("J175515.77+662415.1", 268.815738, 66.404204),
]


def main():
    t0 = time.time()
    s9.log("================ STEP 9k: TAIL DIAGNOSTICS ================")
    cat = json.loads((s9.OUT_DIR / "step8_cat_ndf.json").read_text())
    targets, stars = cat["targets"], cat["stars"]
    n_gal = len(targets)
    named_ra = np.array([x[1] for x in NAMED]); named_dec = np.array([x[2] for x in NAMED])
    tgt_ra = np.concatenate([np.array([t["ra"] for t in targets], float), named_ra])
    tgt_dec = np.concatenate([np.array([t["dec"] for t in targets], float), named_dec])
    star_ra = np.array([x["ra"] for x in stars], float)
    star_dec = np.array([x["dec"] for x in stars], float)
    n_t = len(tgt_ra); n_s = len(stars)

    all_pairs = s9.select_matched_1yr_pairs(n_pairs=7)
    pairs = [all_pairs[i] for i in s9j.KEEP_PAIR_IDX if i < len(all_pairs)]
    n_p = len(pairs)

    G = {k: np.full((n_p, n_t), np.nan, dtype=np.float64) for k in ("f25", "f26", "e25", "e26", "df", "edf")}
    S = {k: np.full((n_p, n_s), np.nan, dtype=np.float64) for k in ("f25", "f26", "e25", "e26", "df", "edf")}
    pair_logs = []
    for pi, (e1, e2) in enumerate(pairs):
        p1 = s9.TMP_DIR / f"tail_p{pi}_2025_{e1.obs_id}.fits"
        p2 = s9.TMP_DIR / f"tail_p{pi}_2026_{e2.obs_id}.fits"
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
        for mat, a, ea, b, eb, n in ((G, f25, e25, f26c, e26c, n_t), (S, sf25, se25, sf26c, se26c, n_s)):
            both = np.isfinite(a) & np.isfinite(b) & (ea > 0) & (eb > 0)
            mat["f25"][pi, both] = a[both]; mat["e25"][pi, both] = ea[both]
            mat["f26"][pi, both] = b[both]; mat["e26"][pi, both] = eb[both]
            mat["df"][pi, both] = b[both] - a[both]
            mat["edf"][pi, both] = np.hypot(ea[both], eb[both])
            if not qa_ok:
                mat["df"][pi, :] = np.nan; mat["edf"][pi, :] = np.nan
        pair_logs.append({"pair": pi + 1, "scale": round(med_r, 5), "star_mad": round(s_mad, 4), "qa_kept": qa_ok})
        s9.log(f"  pair {pi+1}: scale={med_r:.5f} star_MAD={s_mad:.4f} qa_kept={qa_ok}")

    # Per-target combination (same as step9j)
    s_snr, s_dm, s_same, s_np, s_pass = s9j.combine(S["df"], S["edf"], S["f25"], S["f26"], S["e25"], S["e26"], n_s)
    g_snr, g_dm, g_same, g_np, g_pass = s9j.combine(G["df"], G["edf"], G["f25"], G["f26"], G["e25"], G["e26"], n_t)

    # Mean flux per target (for brightness binning)
    fmean = np.full(n_t, np.nan)
    for gi in range(n_t):
        ok = np.isfinite(G["f25"][:, gi]) & np.isfinite(G["f26"][:, gi])
        if ok.any():
            fmean[gi] = 0.5 * (np.mean(G["f25"][ok, gi]) + np.mean(G["f26"][ok, gi]))
    w1 = np.array([t.get("w1", np.nan) if t.get("w1") is not None else np.nan for t in targets] +
                  [np.nan] * len(NAMED), float)

    # z-score distribution for galaxies (all targets with defined SNR, excluding named)
    gz = g_snr[:n_gal]
    sz = s_snr

    def tail_frac(z, thr):
        z = z[np.isfinite(z)]
        return float(np.mean(np.abs(z) >= thr)) if z.size else float("nan")

    # Brightness bins: tail vs flux and W1
    bins_flux = [200, 400, 700, 1500, 3000, 1e9]
    flux_tail = []
    for lo, hi in zip(bins_flux[:-1], bins_flux[1:]):
        m = np.isfinite(fmean[:n_gal]) & (fmean[:n_gal] >= lo) & (fmean[:n_gal] < hi) & np.isfinite(gz)
        flux_tail.append({"flux_ujy": f"{lo}-{hi if hi < 1e8 else 'inf'}", "n": int(m.sum()),
                          "frac_abs_z_ge3": round(float(np.mean(np.abs(gz[m]) >= 3)), 4) if m.sum() else None,
                          "n_abs_z_ge4": int(np.sum(np.abs(gz[m]) >= 4))})
    bins_w1 = [0, 14.5, 15.0, 15.5, 16.0, 30]
    w1_tail = []
    for lo, hi in zip(bins_w1[:-1], bins_w1[1:]):
        m = np.isfinite(w1[:n_gal]) & (w1[:n_gal] >= lo) & (w1[:n_gal] < hi) & np.isfinite(gz)
        w1_tail.append({"w1": f"{lo}-{hi}", "n": int(m.sum()),
                        "frac_abs_z_ge3": round(float(np.mean(np.abs(gz[m]) >= 3)), 4) if m.sum() else None,
                        "n_abs_z_ge4": int(np.sum(np.abs(gz[m]) >= 4))})

    # Named candidates: z, per-pair df, flux
    named_out = []
    for k, (name, ra, dec) in enumerate(NAMED):
        gi = n_gal + k
        per_pair = []
        for pi in range(n_p):
            if np.isfinite(G["df"][pi, gi]):
                per_pair.append(round(float(G["df"][pi, gi]), 1))
        rank_pct = None
        if np.isfinite(gz[0]) and np.isfinite(g_snr[gi]):
            rank_pct = round(100.0 * float(np.mean(np.abs(gz) < abs(g_snr[gi]))), 2)
        named_out.append({
            "name": name, "ra": ra, "dec": dec,
            "snr_pipeline": round(float(g_snr[gi]), 2) if np.isfinite(g_snr[gi]) else None,
            "dm_mag": round(float(g_dm[gi]), 3) if np.isfinite(g_dm[gi]) else None,
            "n_pairs": int(g_np[gi]), "passes_real_criteria": bool(g_pass[gi]),
            "per_pair_df_ujy": per_pair,
            "mean_flux_ujy": round(float(fmean[gi]), 1) if np.isfinite(fmean[gi]) else None,
            "abs_z_percentile_in_galaxy_pop": rank_pct,
        })

    # Save matrices for later checks
    np.savez_compressed(OUT_NPZ, G_df=G["df"], G_edf=G["edf"], G_f25=G["f25"], G_f26=G["f26"],
                        G_e25=G["e25"], G_e26=G["e26"],
                        S_df=S["df"], S_edf=S["edf"], S_f25=S["f25"], S_f26=S["f26"], S_e25=S["e25"], S_e26=S["e26"],
                        g_snr=g_snr, s_snr=s_snr, fmean=fmean,
                        designations=np.array([t["designation"] for t in targets] + [x[0] for x in NAMED]))

    summary = {
        "elapsed_s": round(time.time() - t0, 1),
        "pairs": pair_logs,
        "galaxy_pass_count": int(np.sum(g_pass[:n_gal])),
        "galaxy_pass_list": sorted([{"designation": targets[gi]["designation"], "snr": round(float(g_snr[gi]), 2),
                                     "dm_mag": round(float(g_dm[gi]), 3), "n_pairs": int(g_np[gi])}
                                    for gi in np.where(g_pass[:n_gal])[0]], key=lambda h: -abs(h["snr"])),
        "galaxy_z_sigma_MAD": round(1.4826 * float(np.nanmedian(np.abs(gz - np.nanmedian(gz)))), 3),
        "tail_by_flux": flux_tail,
        "tail_by_w1": w1_tail,
        "named_candidates": named_out,
        "note": ("Named candidates are measured as extra sources in the same frames. Their SNR uses the same criteria "
                 "as the blind search, so 'passes_real_criteria' can be False even when |SNR| is large (e.g. dm or n_pairs)."),
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2))
    s9.log(f"saved {OUT_JSON.name} and {OUT_NPZ.name} ({summary['elapsed_s']} s)")
    s9.log(f"  galaxy pass count = {summary['galaxy_pass_count']} (step9j had 6; real run had 7)")
    for n in named_out:
        s9.log(f"  {n['name']}: snr={n['snr_pipeline']} dm={n['dm_mag']} n={n['n_pairs']} "
               f"pass={n['passes_real_criteria']} df={n['per_pair_df_ujy']} pct={n['abs_z_percentile_in_galaxy_pop']}")


if __name__ == "__main__":
    main()
