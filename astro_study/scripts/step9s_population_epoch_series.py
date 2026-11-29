#!/usr/bin/env python3
"""
Step 9s: POPULATION within-SPHEREx epoch-series test (D4, 3.15-3.60 um).

Purpose: the single-target statistic used for 2MASS J175556 in step9r (2026 mean minus 2025 mean,
per-exposure, same-exposure photometry) is applied to EVERY catalogue galaxy in the NDF field, using
the SAME exposure selection as step6/step9c (interior exposures, 90-day bins from MJD 60780, up to 8
per bin, D4 3.15-3.60 um). This gives the population distribution of the epoch-difference statistic,
so that the significance of J175556 can be compared with what the population does, not with a
Gaussian assumed from the error bars.

Method per source (targets, calibration stars, and a null):
  1. Per-exposure flux, F_i, with error E_i (uJy), from the shared linear-flux photometry
     (s9.measure_linear_flux_frame: 3x3 core, 9-px annulus r=4..9).
  2. Same-exposure LOCAL calibration: each source is divided by the median of its 5 nearest calibration
     stars' flux ratios (star / its median over exposures) in the same exposure; stars use their own
     5 nearest neighbours excluding themselves. A global per-exposure scale was tried first and is not
     adequate for unpaired epochs (star scatter ~0.15 mag, not 0.03-0.06 mag as in roll-matched pairs).
     Exposures with fewer than 100 usable stars are dropped.
  3. Epoch means: inverse-variance weighted means of normalised flux in 2025 (MJD < 61055) and 2026.
     Requires >= 3 covering exposures in each year.
  4. z = (mean_2026 - mean_2025) / sqrt(err_2025^2 + err_2026^2).
  5. NULL: within each year, exposures are split alternately (sorted by MJD). The same statistic
     is computed for (odd - even) within 2025 and within 2026. No real change is expected, so this is the
     false-positive reference for the same pipeline and the same sources.
  6. Noise scale: robust sigma (1.4826 MAD) of z over the calibration stars (real and null pooled).
     Galaxies are reported both raw and divided by this scale.

Outputs:
  scratch/gap_study/step9s_population_epoch_series.json
  per-exposure cache: scratch/gap_study/step9s_exp/*.npz (resumable)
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
import step9n_rxj1747_more_pairs as s9n  # noqa: E402

OUT = s9.OUT_DIR / "step9s_population_epoch_series.json"
CACHE = s9.OUT_DIR / "step9s_exp"
CACHE.mkdir(parents=True, exist_ok=True)

MJD_LC_START = 60780.0
LC_BIN_DAYS = 90.0
MJD_SPLIT = 61055.0
WL_LO, WL_HI = 3.15, 3.60
PER_BIN = 8
MAD_QA_MAG = 0.06
MIN_PER_EPOCH = 3


def select_lc_exposures(exposures, wl_lo, wl_hi, per_bin=8):
    """Same selection as astro_study/scripts/step6_differential_spherex.py."""
    wl_mid = 0.5 * (wl_lo + wl_hi)
    cand = [
        e for e in exposures
        if 0.12 <= e.u <= 0.88 and 0.12 <= e.v <= 0.88 and wl_lo <= e.pred_wl_um <= wl_hi
    ]
    by_bin = {}
    for e in cand:
        b = int(math.floor((e.mjd - MJD_LC_START) / LC_BIN_DAYS))
        by_bin.setdefault(b, []).append(e)
    out = []
    for b in sorted(by_bin):
        sub = by_bin[b]
        sub.sort(key=lambda e: (abs(e.pred_wl_um - wl_mid), abs(e.u - 0.5)))
        out.extend(sub[:per_bin])
    return out


CLIP_SIGMA = 10.0  # single-exposure outlier clip: |F - epoch median| > 10 E (stat errors are ~2.3x too small)


def epoch_mean(F, E, mask):
    """Inverse-variance weighted mean and error over the exposures in mask (axis 0), outliers clipped."""
    Fm = np.where(mask, F, np.nan)
    Em = np.where(mask, E, np.nan)
    with np.errstate(all="ignore"):
        med = np.nanmedian(Fm, axis=0)
        bad = np.abs(Fm - med[None, :]) > CLIP_SIGMA * Em
    Fm = np.where(bad, np.nan, Fm)
    Em = np.where(bad, np.nan, Em)
    ok = np.isfinite(Fm) & np.isfinite(Em) & (Em > 0)
    w = np.where(ok, 1.0 / np.where(ok, Em, 1.0) ** 2, 0.0)
    n = ok.sum(axis=0)
    sw = w.sum(axis=0)
    mean = np.where(sw > 0, (w * np.where(ok, Fm, 0.0)).sum(axis=0) / np.where(sw > 0, sw, 1.0), np.nan)
    err = np.where(sw > 0, 1.0 / np.sqrt(np.where(sw > 0, sw, 1.0)), np.nan)
    mean = np.where(n >= MIN_PER_EPOCH, mean, np.nan)
    err = np.where(n >= MIN_PER_EPOCH, err, np.nan)
    return mean, err, n


def z_stat(F, E, m_a, m_b):
    """z for two epoch masks: (mean_b - mean_a) / combined error."""
    ma, ea, _ = epoch_mean(F, E, m_a)
    mb, eb, _ = epoch_mean(F, E, m_b)
    d = mb - ma
    s = np.sqrt(ea ** 2 + eb ** 2)
    with np.errstate(invalid="ignore", divide="ignore"):
        z = d / s
    return z, d, s


def robust_sigma(x):
    x = x[np.isfinite(x)]
    return float(1.4826 * np.median(np.abs(x - np.median(x)))) if x.size else float("nan")


def main():
    t0 = time.time()
    s9.log("================ STEP 9s: POPULATION WITHIN-SPHEREx EPOCH-SERIES TEST ================")
    cat = json.loads((s9.OUT_DIR / "step8_cat_ndf.json").read_text())
    targets, stars = cat["targets"], cat["stars"]
    n_gal = len(targets)
    named = s9n.NAMED
    tgt_ra = np.concatenate([np.array([t["ra"] for t in targets], float), np.array([x[1] for x in named], float)])
    tgt_dec = np.concatenate([np.array([t["dec"] for t in targets], float), np.array([x[2] for x in named], float)])
    star_ra = np.array([x["ra"] for x in stars], float)
    star_dec = np.array([x["dec"] for x in stars], float)
    n_t, n_s = len(tgt_ra), len(star_ra)
    s9.log(f"  targets {n_t} ({n_gal} catalogue + {len(named)} named), stars {n_s}")

    exps = s9.ds.fetch_target_metadata_band("blind_ndf_center_d4", s9.NDF_RA, s9.NDF_DEC, 4)
    sel = select_lc_exposures(exps, WL_LO, WL_HI, per_bin=PER_BIN)
    sel.sort(key=lambda e: e.mjd)
    s9.log(f"  selected {len(sel)} D4 exposures (MJD {sel[0].mjd:.1f} to {sel[-1].mjd:.1f})")

    for k, e in enumerate(sel):
        cache = CACHE / f"{e.obs_id}.npz"
        if cache.exists():
            continue
        tk = time.time()
        p = s9.TMP_DIR / f"s9s_{k}_{e.obs_id}.fits"
        try:
            s9.download_s3_fits(e.s3_key, p)
            f, ef, sf, sef = s9.measure_linear_flux_frame(p, tgt_ra, tgt_dec, star_ra, star_dec)
        except Exception as exc:  # noqa: BLE001
            s9.log(f"  exp {k+1}/{len(sel)} {e.obs_id}: ERROR {exc} (skipped)")
            p.unlink(missing_ok=True)
            continue
        p.unlink(missing_ok=True)
        np.savez(cache, f=f, e=ef, sf=sf, se=sef, mjd=np.float64(e.mjd), u=np.float64(e.u), v=np.float64(e.v))
        s9.log(f"  exp {k+1}/{len(sel)} mjd={e.mjd:.2f} ({time.time()-tk:.0f}s)")

    # ---- assemble ----
    files = sorted(CACHE.glob("*.npz"), key=lambda p: float(np.load(p)["mjd"]))
    if len(files) < 6:
        s9.log("  too few exposures; abort")
        return
    rows = [np.load(p) for p in files]
    mjd = np.array([float(r["mjd"]) for r in rows])
    F = np.vstack([r["f"] for r in rows]).astype(float)
    E = np.vstack([r["e"] for r in rows]).astype(float)
    SF = np.vstack([r["sf"] for r in rows]).astype(float)
    SE = np.vstack([r["se"] for r in rows]).astype(float)
    n_e = len(rows)
    s9.log(f"  cached exposures: {n_e}")

    # ---- calibration: SAME-EXPOSURE LOCAL REFERENCES (as in step6 / step9c) ----
    # Roll-matched pairs (step9o) cancel per-exposure detector-position effects, which is why their
    # star scatter is 0.03-0.06 mag. Unpaired epochs are NOT roll-matched, so a global per-exposure
    # scale leaves ~0.15 mag star-to-star scatter (measured here). We therefore calibrate every
    # source against its own 5 nearest calibration stars in each exposure (self excluded for stars).
    from scipy.spatial import cKDTree

    good_star = np.isfinite(SF) & (SF > 1000.0)
    med_star = np.array([np.nanmedian(np.where(good_star[:, j], SF[:, j], np.nan)) for j in range(n_s)])
    ratio = np.where(good_star, SF / med_star[None, :], np.nan)

    dec0 = np.deg2rad(66.0)
    star_xy = np.column_stack([star_ra * np.cos(dec0), star_dec])
    tree = cKDTree(star_xy)
    tgt_xy = np.column_stack([tgt_ra * np.cos(dec0), tgt_dec])
    _, nb_t = tree.query(tgt_xy, k=5)
    _, nb_s_all = tree.query(star_xy, k=6)
    nb_s = np.array([[j for j in row if j != s][:5] for s, row in enumerate(nb_s_all)])

    def local_zp(nb):
        vals = ratio[:, nb]  # (n_e, n_obj, 5)
        with np.errstate(all="ignore"):
            zp = np.nanmedian(vals, axis=2)
        n_ok = np.isfinite(vals).sum(axis=2)
        return np.where(n_ok >= 3, zp, np.nan)

    zp_t = local_zp(nb_t)  # (n_e, n_t)
    zp_s = local_zp(nb_s)  # (n_e, n_s)

    # exposure-level bookkeeping (not used as a hard cut except for too few stars)
    scale = np.array([np.nanmedian(ratio[i]) if np.isfinite(ratio[i]).sum() >= 10 else np.nan for i in range(n_e)])
    dm_star = -2.5 * np.log10(np.clip(ratio / scale[:, None], 0.5, 2.0))
    mad_mag = np.array([1.4826 * float(np.nanmedian(np.abs(dm_star[i]))) if np.isfinite(scale[i]) else np.nan
                        for i in range(n_e)])
    qa = np.isfinite(scale) & (np.isfinite(ratio).sum(axis=1) >= 100)
    s9.log(f"  exposure scale range {np.nanmin(scale):.3f}-{np.nanmax(scale):.3f}; "
           f"global star MAD per exposure median {np.nanmedian(mad_mag):.3f} mag (not used as cut: "
           f"not roll-matched); exposures kept {int(qa.sum())}/{n_e}")

    keep = qa[:, None]
    Fn = np.where(keep, F / zp_t, np.nan)
    En = np.where(keep, E / zp_t, np.nan)
    SFn = np.where(keep, SF / zp_s, np.nan)
    SEn = np.where(keep, SE / zp_s, np.nan)

    yr25 = (mjd < MJD_SPLIT)[:, None] & qa[:, None]
    yr26 = (mjd >= MJD_SPLIT)[:, None] & qa[:, None]

    # ---- null: alternate exposures within each year ----
    def alt_masks(year_mask_1d, ncol):
        idx = np.where(year_mask_1d)[0]
        a = np.zeros(n_e, bool)
        b = np.zeros(n_e, bool)
        a[idx[0::2]] = True
        b[idx[1::2]] = True
        ones = np.ones((1, ncol), bool)
        return a[:, None] & ones, b[:, None] & ones

    m25 = (mjd < MJD_SPLIT) & qa
    m26 = (mjd >= MJD_SPLIT) & qa
    n_tg, n_st = Fn.shape[1], SFn.shape[1]
    a25, b25 = alt_masks(m25, n_tg)
    a26, b26 = alt_masks(m26, n_tg)
    sa25, sb25 = alt_masks(m25, n_st)
    sa26, sb26 = alt_masks(m26, n_st)

    z_real, d_real, s_real = z_stat(Fn, En, yr25, yr26)
    z_null25, _, _ = z_stat(Fn, En, a25, b25)
    z_null26, _, _ = z_stat(Fn, En, a26, b26)

    zs_real, _, _ = z_stat(SFn, SEn, yr25, yr26)
    zs_null25, _, _ = z_stat(SFn, SEn, sa25, sb25)
    zs_null26, _, _ = z_stat(SFn, SEn, sa26, sb26)

    # noise scale from stars (real + null, pooled)
    star_z_pool = np.concatenate([zs_real, zs_null25, zs_null26])
    sig_star = robust_sigma(star_z_pool)
    s9.log(f"  star z robust sigma: real {robust_sigma(zs_real):.3f}, null25 {robust_sigma(zs_null25):.3f}, null26 {robust_sigma(zs_null26):.3f}; pooled {sig_star:.3f}")

    gz = z_real[:n_gal]
    gz_null = np.concatenate([z_null25[:n_gal], z_null26[:n_gal]])
    gz_real_ok = gz[np.isfinite(gz)]
    gz_null_ok = gz_null[np.isfinite(gz_null)]
    sz = zs_real[np.isfinite(zs_real)]
    sz_null = np.concatenate([zs_null25, zs_null26])
    sz_null = sz_null[np.isfinite(sz_null)]

    def tails(x):
        x = np.abs(x)
        return {"n": int(x.size),
                "frac_ge3": round(float(np.mean(x >= 3)), 5),
                "frac_ge4": round(float(np.mean(x >= 4)), 5),
                "frac_ge5": round(float(np.mean(x >= 5)), 5),
                "count_ge3": int(np.sum(x >= 3)),
                "count_ge4": int(np.sum(x >= 4)),
                "count_ge5": int(np.sum(x >= 5))}

    def cal(x):
        return x / sig_star

    named_out = {}
    for k, (name, _, _) in enumerate(named):
        gi = n_gal + k
        zr = z_real[gi]
        if not np.isfinite(zr):
            named_out[name] = {"z": None}
            continue
        a_abs = np.abs(gz_real_ok / sig_star)
        thr = abs(zr / sig_star)
        named_out[name] = {
            "z_raw": round(float(zr), 3),
            "z_calibrated": round(float(zr / sig_star), 3),
            "delta_flux_ujy": round(float(d_real[gi]), 1),
            "sigma_stat_ujy": round(float(s_real[gi]), 1),
            "percentile_abs_z_galaxies": round(100.0 * float(np.mean(a_abs < thr)), 2),
            "frac_real_galaxies_abs_zcal_ge_this": round(float(np.mean(a_abs >= thr)), 5),
            "frac_null_galaxy_samples_abs_zcal_ge_this": round(float(np.mean(np.abs(gz_null_ok / sig_star) >= thr)), 5),
            "n_real_galaxies_with_abs_zcal_ge_this": int(np.sum(a_abs >= thr)),
            "n_null_galaxy_samples_with_abs_zcal_ge_this": int(np.sum(np.abs(gz_null_ok / sig_star) >= thr)),
        }

    top = np.argsort(-np.where(np.isfinite(gz), np.abs(gz), -1))[:15]
    top_list = [{"designation": targets[i]["designation"], "z_cal": round(float(gz[i] / sig_star), 2),
                 "delta_flux_ujy": round(float(d_real[i]), 1), "z_null25": round(float(z_null25[i] / sig_star), 2),
                 "z_null26": round(float(z_null26[i] / sig_star), 2)} for i in top if np.isfinite(gz[i])]

    summary = {
        "elapsed_s": round(time.time() - t0, 1),
        "n_exposures_selected": len(sel),
        "n_exposures_cached": n_e,
        "n_exposures_qa_kept": int(qa.sum()),
        "exposure_mjd": [round(float(x), 2) for x in mjd],
        "noise_scale_from_stars": {
            "real_robust_sigma": round(robust_sigma(zs_real), 3),
            "null2025_robust_sigma": round(robust_sigma(zs_null25), 3),
            "null2026_robust_sigma": round(robust_sigma(zs_null26), 3),
            "pooled_used_for_calibration": round(sig_star, 3),
        },
        "stars": {"real": tails(sz / sig_star), "null": tails(sz_null / sig_star)},
        "galaxies": {"real": tails(gz_real_ok / sig_star), "null": tails(gz_null_ok / sig_star),
                     "n_with_z": int(gz_real_ok.size)},
        "named_sources": named_out,
        "top15_galaxies_by_abs_z_real": top_list,
        "note": ("Epoch-series statistic per source, same photometry as step9o/step9c. Null = alternate "
                 "exposures within each year. Not a blind detection statistic: z is not a survey rate. "
                 "Calibration stars are the catalogue stars in the field, not the per-target local refs."),
    }
    summary["null_max_abs_zcal_galaxies"] = round(float(np.max(np.abs(gz_null_ok)) / sig_star), 3)
    summary["real_max_abs_zcal_galaxies"] = round(float(np.max(np.abs(gz_real_ok)) / sig_star), 3)
    np.savez(s9.OUT_DIR / "step9s_zarrays.npz", z_real=z_real, z_null25=z_null25, z_null26=z_null26,
             zs_real=zs_real, zs_null25=zs_null25, zs_null26=zs_null26, d_real=d_real, s_real=s_real,
             sig_star=np.float64(sig_star), n_gal=np.int64(n_gal))
    OUT.write_text(json.dumps(summary, indent=2))
    s9.log(f"saved {OUT.name} ({summary['elapsed_s']} s)")
    s9.log(f"  galaxies |z_cal|>=3: real {summary['galaxies']['real']['count_ge3']} vs null {summary['galaxies']['null']['count_ge3']}; "
           f"stars real {summary['stars']['real']['count_ge3']} vs null {summary['stars']['null']['count_ge3']}")
    for name, rec in named_out.items():
        s9.log(f"  {name}: {rec}")


if __name__ == "__main__":
    main()
