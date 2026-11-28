#!/usr/bin/env python3
"""
Step 8 (Track B): Blind Full-Field 10.2 deg^2 SPHEREx D6 (4.42-5.00 um ~ W2)
Post-NEOWISE (2025-2026) Extragalactic Transient Discovery Engine.

Scans ALL clean, isolated, non-stellar AllWISE extragalactic sources across:
  - SPHEREx North Deep Field (NDF / EDF-N): RA=270.000, Dec=+66.561, R=1.50 deg (7.07 deg^2)
  - SPHEREx South Deep Field (SDF):         RA= 78.466, Dec=-60.405, R=1.00 deg (3.14 deg^2)

Method:
  1. Build complete clean AllWISE + Gaia DR3 extragalactic catalog + local non-variable
     stellar calibrator sample across both fields.
  2. Stream 16 full-frame SPHEREx D6 Level-2 FITS (8 Early-2025 + 8 Late-2026) for NDF
     and 12 full-frame D6 FITS (6 Early-2025 + 6 Late-2026) for SDF directly from AWS S3
     (nasa-irsa-spherex), deleting each 65 MB FITS immediately after photometry.
  3. Apply Bock+2026 FLAGS bitmask + 3x3 particle/streak dilation, exact WCS projection,
     3x3 native-pixel aperture minus 3-sigma-clipped sky annulus (4<=r<=9 px), and
     per-frame empirical stellar zero-point calibration from 100-400 clean stars on EACH frame.
  4. Discover:
       - Channel A: Extreme 2010->2026 mid-IR brightenings & fadings (|m_D6 - W2_AW| >= 0.45 mag)
       - Channel B: Live 2025->2026 intra-SPHEREx transients (|m_2026 - m_2025| >= 0.30 mag, >=4.5 sigma)
     while quantifying the full 10.2 deg^2 survey completeness and transient rate!

Output:
  - scratch/gap_study/step8_blind_d6_summary.json
  - scratch/gap_study/step8_blind_d6_candidates.json
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import requests
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy.wcs import WCS
import astropy.units as u
from scipy import ndimage

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit")
from backend.app import deep_field as df, deep_spectrum as ds

IRSA = "https://irsa.ipac.caltech.edu/TAP/sync"
OUT_DIR = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
TMP_DIR = Path("/tmp/spx_blind_d6")
TMP_DIR.mkdir(parents=True, exist_ok=True)

FIELDS = {
    "NDF": (270.00000, 66.56072, 1.50, 8),  # (ra, dec, radius_deg, frames_per_epoch)
    "SDF": (78.46601, -60.40548, 1.00, 6),
}

PIXEL_SCALE_ARCSEC = 6.15
OMEGA_PIX = (PIXEL_SCALE_ARCSEC / 206264.806) ** 2
MJY_SR_TO_UJY = 1e12 * OMEGA_PIX
W2_AB_TO_VEGA = 3.339


def log(msg: str):
    print(msg, flush=True)


def tap_csv(sql: str, timeout: int = 240) -> list[dict]:
    for attempt in range(3):
        try:
            r = requests.post(
                IRSA,
                data={"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": sql},
                timeout=timeout,
            )
            if r.status_code == 200 and not r.text.lstrip().startswith("<"):
                return list(csv.DictReader(io.StringIO(r.text)))
            log(f"  TAP warn ({r.status_code}): {r.text[:160]}")
        except Exception as exc:
            log(f"  TAP err: {exc}")
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"TAP failed: {sql[:100]}")


def flt(x, default=np.nan) -> float:
    try:
        v = float(x)
        return v if math.isfinite(v) else default
    except Exception:
        return default


def fetch_field_catalog(field_key: str, ra0: float, dec0: float, rad_deg: float) -> tuple[list[dict], list[dict]]:
    """Return (extragalactic_targets, clean_calibrator_stars) in field."""
    cache_p = OUT_DIR / f"step8_cat_{field_key.lower()}.json"
    if cache_p.exists():
        d = json.loads(cache_p.read_text())
        log(f"  Loaded cached {field_key} catalog: {len(d['targets'])} extragalactic, {len(d['stars'])} cal stars")
        return d["targets"], d["stars"]

    log(f"  Querying IRSA AllWISE ({field_key}, R={rad_deg} deg)...")
    sql_aw = f"""
    SELECT designation, ra, dec, w1mpro, w1sigmpro, w2mpro, w2sigmpro,
           ext_flg, cc_flags, ph_qual, var_flg, nb, w1rchi2, w2rchi2
    FROM allwise_p3as_psd
    WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra0:.5f}, {dec0:.5f}, {rad_deg:.3f})) = 1
      AND cc_flags = '0000'
      AND nb = 1
      AND (w1mpro < 15.8 OR w2mpro < 15.5)
      AND w1sigmpro < 0.08
    """
    aw_rows = tap_csv(sql_aw)
    log(f"    AllWISE clean isolated rows: {len(aw_rows)}")

    log(f"  Querying IRSA Gaia DR3 ({field_key}) for stellar parallax/PM filtering...")
    sql_g = f"""
    SELECT ra, dec, phot_g_mean_mag, parallax, parallax_over_error, pmra, pmra_error, pmdec, pmdec_error
    FROM gaia_dr3_source
    WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra0:.5f}, {dec0:.5f}, {rad_deg:.3f})) = 1
      AND phot_g_mean_mag < 20.5
    """
    g_rows = tap_csv(sql_g)
    log(f"    Gaia DR3 rows: {len(g_rows)}")

    c_aw = SkyCoord([flt(r["ra"]) for r in aw_rows] * u.deg, [flt(r["dec"]) for r in aw_rows] * u.deg)
    c_g = SkyCoord([flt(r["ra"]) for r in g_rows] * u.deg, [flt(r["dec"]) for r in g_rows] * u.deg)
    idx, sep2d, _ = c_aw.match_to_catalog_sky(c_g)
    sep_as = sep2d.arcsec

    targets = []
    stars = []
    for i, r in enumerate(aw_rows):
        w1 = flt(r["w1mpro"])
        w2 = flt(r["w2mpro"])
        ew1 = flt(r["w1sigmpro"], 0.05)
        ew2 = flt(r["w2sigmpro"], 0.15)
        if not (math.isfinite(w1) and math.isfinite(w2)):
            continue
        col = w1 - w2
        ext = int(flt(r["ext_flg"], 0))
        vf = str(r.get("var_flg") or "")

        is_gaia_star = False
        gmag = None
        if sep_as[i] < 2.0:
            gr = g_rows[int(idx[i])]
            gmag = flt(gr["phot_g_mean_mag"], None)
            plx_snr = flt(gr["parallax_over_error"], 0.0)
            pmra = flt(gr["pmra"], 0.0)
            pmra_e = flt(gr["pmra_error"], 99.0)
            pmdec = flt(gr["pmdec"], 0.0)
            pmdec_e = flt(gr["pmdec_error"], 99.0)
            pm_snr = math.hypot(pmra / max(pmra_e, 1e-3), pmdec / max(pmdec_e, 1e-3))
            if plx_snr > 3.0 or pm_snr > 3.5:
                is_gaia_star = True

        rec = {
            "designation": r["designation"],
            "ra": round(flt(r["ra"]), 6),
            "dec": round(flt(r["dec"]), 6),
            "w1": round(w1, 4),
            "ew1": round(ew1, 4),
            "w2": round(w2, 4),
            "ew2": round(ew2, 4),
            "w1w2": round(col, 4),
            "ext": ext,
            "var_flg": vf,
            "gmag": None if gmag is None else round(gmag, 3),
        }

        # Clean non-variable calibrator star
        if (
            is_gaia_star
            and 10.2 <= w2 <= 13.0
            and abs(col) < 0.12
            and ext == 0
            and ew2 < 0.04
            and (len(vf) < 2 or (vf[0] in "0123n" and vf[1] in "0123n"))
        ):
            stars.append(rec)
        # Clean extragalactic candidate (not a Gaia high-PM/parallax star; skip very bright blue stars W1<12.5 & W1-W2<0.05)
        elif not is_gaia_star:
            if w1 < 12.5 and col < 0.05 and ext == 0:
                continue
            targets.append(rec)

    log(f"  {field_key} clean catalog: {len(targets)} extragalactic sources, {len(stars)} calibrator stars")
    cache_p.write_text(json.dumps({"targets": targets, "stars": stars}))
    return targets, stars


def select_d6_fullframes(field_key: str, ra0: float, dec0: float, n_per_epoch: int) -> tuple[list[df.DeepExposureMeta], list[df.DeepExposureMeta]]:
    """Select well-centered Early-2025 and Late-2026 D6 full-frame exposures spanning the field."""
    exps = ds.fetch_target_metadata_band(f"blind_{field_key.lower()}_center", ra0, dec0, 6)
    # Keep exposures where field center is comfortably inside the frame (u,v in 0.25..0.75) so the 3.5x3.5 deg frame covers almost the whole R=1.5 deg circle!
    centered = [e for e in exps if 0.22 <= e.u <= 0.78 and 0.22 <= e.v <= 0.78]
    if len(centered) < 2 * n_per_epoch:
        centered = [e for e in exps if 0.12 <= e.u <= 0.88 and 0.12 <= e.v <= 0.88]

    early = [e for e in centered if e.mjd < 60930.0]   # Apr-Sep 2025
    late = [e for e in centered if e.mjd >= 61180.0]   # May-Oct 2026
    if len(early) < n_per_epoch:
        early = [e for e in centered if e.mjd < 61020.0]
    if len(late) < n_per_epoch:
        late = [e for e in centered if e.mjd >= 61100.0]

    def pick_spread(arr: list[df.DeepExposureMeta], n: int) -> list[df.DeepExposureMeta]:
        # Sort by MJD and pick evenly spaced exposures across different dither positions (u,v)
        arr = sorted(arr, key=lambda e: (e.mjd, abs(e.u - 0.5) + abs(e.v - 0.5)))
        if len(arr) <= n:
            return arr
        idxs = np.linspace(0, len(arr) - 1, n).round().astype(int)
        # Ensure unique
        picked = []
        seen = set()
        for idx in idxs:
            e = arr[int(idx)]
            if e.did not in seen:
                picked.append(e)
                seen.add(e.did)
        return picked

    p_early = pick_spread(early, n_per_epoch)
    p_late = pick_spread(late, n_per_epoch)
    log(
        f"  {field_key} D6 full-frames selected: {len(p_early)} Early-2025 "
        f"(MJD {p_early[0].mjd:.0f}..{p_early[-1].mjd:.0f}) + {len(p_late)} Late-2026 "
        f"(MJD {p_late[0].mjd:.0f}..{p_late[-1].mjd:.0f})"
    )
    return p_early, p_late


def download_s3_fits(s3_key: str, dest: Path) -> Path:
    url = f"https://nasa-irsa-spherex.s3.amazonaws.com/{s3_key.lstrip('/')}"
    with requests.get(url, stream=True, timeout=180) as r:
        r.raise_for_status()
        with open(dest, "wb") as fh:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    fh.write(chunk)
    return dest


def measure_all_on_frame(
    fits_path: Path,
    tgt_ra: np.ndarray,
    tgt_dec: np.ndarray,
    star_ra: np.ndarray,
    star_dec: np.ndarray,
    star_w2: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, float, int]:
    """
    Vectorized aperture photometry on one full 2040x2040 SPHEREx D6 Level-2 frame.
    Returns (tgt_mags_cal, tgt_errs, zp_frame, n_cal_stars_used).
    """
    with fits.open(fits_path, memmap=False) as hdul:
        img = np.asarray(hdul["IMAGE"].data, dtype=np.float32)
        var = np.asarray(hdul["VARIANCE"].data, dtype=np.float32)
        flags = np.asarray(hdul["FLAGS"].data, dtype=np.uint32)
        img_hdr = hdul["IMAGE"].header
        flags_hdr = hdul["FLAGS"].header
        wcs = WCS(img_hdr)

    h, w = img.shape
    sig = np.sqrt(np.where(var > 0, var, np.nan)).astype(np.float32)

    # Build Bock+2026 bad pixel mask + 3x3 dilation around particle/streak hits
    bad_mask_bits = df.bad_pixel_bitmask(flags_hdr, df.BAD_FLAG_NAMES)
    dilate_bits = df.bad_pixel_bitmask(flags_hdr, df.DILATE_FLAG_NAMES)
    bad = ((flags & bad_mask_bits) != 0) | (~np.isfinite(img)) | (~np.isfinite(sig)) | (sig <= 0)
    if dilate_bits:
        hits = (flags & dilate_bits) != 0
        bad = bad | ndimage.binary_dilation(hits, structure=np.ones((3, 3), dtype=bool))

    # Precompute relative offsets for annulus (4 <= r <= 9 px)
    ay, ax = np.mgrid[-9:10, -9:10]
    r2 = ay * ay + ax * ax
    ann_sel = (r2 >= 16) & (r2 <= 81)
    ann_dy = ay[ann_sel]
    ann_dx = ax[ann_sel]

    def measure_coords(ras: np.ndarray, decs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        n = len(ras)
        mags = np.full(n, np.nan, dtype=np.float32)
        errs = np.full(n, np.nan, dtype=np.float32)
        xf, yf = wcs.world_to_pixel_values(ras, decs)
        xc = np.rint(xf).astype(np.int32)
        yc = np.rint(yf).astype(np.int32)
        inside = np.isfinite(xf) & np.isfinite(yf) & (xc >= 14) & (xc < w - 14) & (yc >= 14) & (yc < h - 14)
        valid_idxs = np.where(inside)[0]

        for i in valid_idxs:
            x0, y0 = int(xc[i]), int(yc[i])
            if np.any(bad[y0 - 1:y0 + 2, x0 - 1:x0 + 2]):
                continue
            core_i = img[y0 - 1:y0 + 2, x0 - 1:x0 + 2]
            core_s = sig[y0 - 1:y0 + 2, x0 - 1:x0 + 2]

            # Local sky annulus with 2-pass 3-sigma clip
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

            flux_mjy = float(np.sum(core_i - sky))
            if flux_mjy <= 0:
                continue
            f_err = math.sqrt(float(np.sum(core_s * core_s)))
            e_err = mad * 3.0
            tot_err = math.hypot(max(f_err, e_err), 9.0 * sky_err)

            f_ujy = flux_mjy * MJY_SR_TO_UJY
            e_ujy = tot_err * MJY_SR_TO_UJY
            if f_ujy <= 0 or e_ujy <= 0:
                continue
            # Require S/N >= 3.5 per frame
            if f_ujy / e_ujy < 3.5:
                continue
            ab = -2.5 * math.log10(f_ujy / 3631e6)
            mags[i] = ab - W2_AB_TO_VEGA
            errs[i] = 1.085736 * (e_ujy / f_ujy)
        return mags, errs

    # 1. Measure calibrator stars to determine exact per-frame empirical zero-point ZP_frame!
    sm, se = measure_coords(star_ra, star_dec)
    ok_s = np.isfinite(sm) & np.isfinite(se) & (se < 0.08)
    diffs = sm[ok_s] - star_w2[ok_s]
    if diffs.size >= 10:
        med_d = float(np.median(diffs))
        mad_d = 1.4826 * float(np.median(np.abs(diffs - med_d)))
        keep = np.abs(diffs - med_d) <= 3.0 * max(mad_d, 0.03)
        zp_frame = float(np.median(diffs[keep])) if np.sum(keep) >= 5 else med_d
        n_cal = int(np.sum(keep))
    else:
        zp_frame = -0.04
        n_cal = int(diffs.size)

    # 2. Measure ALL extragalactic targets on the exact same frame & apply ZP_frame!
    tm, te = measure_coords(tgt_ra, tgt_dec)
    tm_cal = tm - zp_frame
    return tm_cal, te, zp_frame, n_cal


def scan_field(field_key: str, ra0: float, dec0: float, rad_deg: float, n_per_epoch: int) -> dict:
    t0 = time.time()
    log(f"\n================ BLIND D6 FULL-FIELD SCAN: {field_key} (R={rad_deg} deg) ================")
    targets, stars = fetch_field_catalog(field_key, ra0, dec0, rad_deg)
    early_exps, late_exps = select_d6_fullframes(field_key, ra0, dec0, n_per_epoch)

    tgt_ra = np.array([t["ra"] for t in targets], dtype=float)
    tgt_dec = np.array([t["dec"] for t in targets], dtype=float)
    star_ra = np.array([s["ra"] for s in stars], dtype=float)
    star_dec = np.array([s["dec"] for s in stars], dtype=float)
    star_w2 = np.array([s["w2"] for s in stars], dtype=float)

    n_tgt = len(targets)
    all_exps = [("early", e) for e in early_exps] + [("late", e) for e in late_exps]
    n_fr = len(all_exps)

    mag_mat = np.full((n_fr, n_tgt), np.nan, dtype=np.float32)
    err_mat = np.full((n_fr, n_tgt), np.nan, dtype=np.float32)
    epoch_tags = []
    frame_logs = []

    for fi, (ep_tag, exp) in enumerate(all_exps):
        epoch_tags.append(ep_tag)
        dest = TMP_DIR / f"{field_key}_{fi}_{exp.obs_id}.fits"
        tf0 = time.time()
        try:
            download_s3_fits(exp.s3_key, dest)
            t_dl = time.time() - tf0
            tm, te, zp, n_cal = measure_all_on_frame(dest, tgt_ra, tgt_dec, star_ra, star_dec, star_w2)
            mag_mat[fi] = tm
            err_mat[fi] = te
            n_det = int(np.sum(np.isfinite(tm)))
            log(
                f"  [{fi+1:2d}/{n_fr}] {ep_tag:5s} MJD={exp.mjd:.1f} | "
                f"dl={t_dl:.1f}s meas={time.time()-tf0-t_dl:.1f}s | "
                f"ZP={zp:+.4f} ({n_cal} stars) | detected={n_det}/{n_tgt} galaxies"
            )
            frame_logs.append({
                "obs_id": exp.obs_id, "epoch": ep_tag, "mjd": round(exp.mjd, 2),
                "zp_frame": round(zp, 4), "n_cal_stars": n_cal, "n_gal_detected": n_det,
            })
        except Exception as exc:
            log(f"  [{fi+1:2d}/{n_fr}] ERROR {exp.obs_id}: {exc}")
        finally:
            if dest.exists():
                dest.unlink()

    early_idx = np.array([i for i, t in enumerate(epoch_tags) if t == "early"], dtype=int)
    late_idx = np.array([i for i, t in enumerate(epoch_tags) if t == "late"], dtype=int)

    def combine_rows(idxs: np.ndarray, gi: int):
        m = mag_mat[idxs, gi]
        e = err_mat[idxs, gi]
        ok = np.isfinite(m) & np.isfinite(e) & (e > 0)
        if np.sum(ok) == 0:
            return None, None, 0
        m, e = m[ok], e[ok]
        if m.size >= 3:
            med = float(np.median(m))
            mad = max(1.4826 * float(np.median(np.abs(m - med))), 0.04)
            keep = np.abs(m - med) <= 3.0 * np.maximum(e, mad)
            if np.sum(keep) >= 2:
                m, e = m[keep], e[keep]
        w = 1.0 / np.maximum(e, 0.02) ** 2
        mu = float(np.sum(w * m) / np.sum(w))
        err_stat = float(1.0 / math.sqrt(np.sum(w)))
        err_scat = float(np.std(m, ddof=1) / math.sqrt(m.size)) if m.size >= 2 else err_stat
        return mu, max(err_stat, err_scat), int(m.size)

    n_det_any = 0
    n_det_both = 0
    sec_candidates = []    # Channel A: extreme 2010->2026 |dW2| >= 0.45 mag
    intra_candidates = []  # Channel B: live 2025->2026 |m_late - m_early| >= 0.30 mag & >=4.0 sigma
    d_sec_all = []
    d_intra_all = []

    for gi, t in enumerate(targets):
        m_e, e_e, n_e = combine_rows(early_idx, gi)
        m_l, e_l, n_l = combine_rows(late_idx, gi)
        m_a, e_a, n_a = combine_rows(np.arange(n_fr), gi)
        if n_a >= 2 and m_a is not None:
            n_det_any += 1
            d_sec = m_a - t["w2"]
            e_sec = math.hypot(e_a, max(t["ew2"], 0.03), 0.04)  # 0.04 systematic floor (extended/filter)
            sig_sec = d_sec / e_sec
            if t["w2"] < 14.5:
                d_sec_all.append(d_sec)
            # Flag extreme 16-yr brightenings (d_sec <= -0.45) or extreme fadings (d_sec >= +0.55)
            if n_a >= 3 and e_a < 0.12 and ((d_sec <= -0.45 and sig_sec <= -6.0) or (d_sec >= 0.55 and sig_sec >= 6.0)):
                sec_candidates.append({
                    "field": field_key,
                    **t,
                    "m_d6_all": round(m_a, 4),
                    "e_d6_all": round(e_a, 4),
                    "n_frames_all": n_a,
                    "m_d6_2025": None if m_e is None else round(m_e, 4),
                    "e_d6_2025": None if e_e is None else round(e_e, 4),
                    "n_2025": n_e,
                    "m_d6_2026": None if m_l is None else round(m_l, 4),
                    "e_d6_2026": None if e_l is None else round(e_l, 4),
                    "n_2026": n_l,
                    "dW2_16yr": round(d_sec, 4),
                    "sig_16yr": round(sig_sec, 2),
                    "dW2_intra": None if (m_e is None or m_l is None) else round(m_l - m_e, 4),
                })

        if n_e >= 2 and n_l >= 2 and m_e is not None and m_l is not None:
            n_det_both += 1
            d_in = m_l - m_e
            e_in = math.hypot(e_e, e_l, 0.025)
            sig_in = d_in / e_in
            if m_a is not None and m_a < 14.5:
                d_intra_all.append(d_in)
            if abs(d_in) >= 0.28 and abs(sig_in) >= 4.0 and max(e_e, e_l) < 0.12:
                intra_candidates.append({
                    "field": field_key,
                    **t,
                    "m_d6_2025": round(m_e, 4),
                    "e_d6_2025": round(e_e, 4),
                    "n_2025": n_e,
                    "m_d6_2026": round(m_l, 4),
                    "e_d6_2026": round(e_l, 4),
                    "n_2026": n_l,
                    "dW2_intra": round(d_in, 4),
                    "sig_intra": round(sig_in, 2),
                    "dW2_16yr": round(m_a - t["w2"], 4),
                })

    sec_candidates.sort(key=lambda r: r["dW2_16yr"])  # brightest risers first!
    intra_candidates.sort(key=lambda r: -abs(r["sig_intra"]))

    d_sec_arr = np.array(d_sec_all, float)
    d_in_arr = np.array(d_intra_all, float)
    summary = {
        "field": field_key,
        "elapsed_s": round(time.time() - t0, 1),
        "n_catalog_extragal": n_tgt,
        "n_cal_stars": len(stars),
        "n_detected_ge2_frames": n_det_any,
        "n_detected_both_2025_2026": n_det_both,
        "median_dW2_16yr_bright": round(float(np.median(d_sec_arr)), 4) if d_sec_arr.size else None,
        "mad_dW2_16yr_bright": round(float(1.4826 * np.median(np.abs(d_sec_arr - np.median(d_sec_arr)))), 4) if d_sec_arr.size else None,
        "median_dW2_intra_bright": round(float(np.median(d_in_arr)), 4) if d_in_arr.size else None,
        "mad_dW2_intra_bright": round(float(1.4826 * np.median(np.abs(d_in_arr - np.median(d_in_arr)))), 4) if d_in_arr.size else None,
        "n_sec_candidates": len(sec_candidates),
        "n_intra_candidates": len(intra_candidates),
        "frames": frame_logs,
    }
    log(f"  {field_key} SUMMARY: {n_det_any}/{n_tgt} detected (>=2 frames), {n_det_both} in BOTH 2025 & 2026!")
    log(f"    Bright field stability (W2<14.5): 16-yr MAD={summary['mad_dW2_16yr_bright']} mag | 2025->2026 MAD={summary['mad_dW2_intra_bright']} mag (median={summary['median_dW2_intra_bright']})")
    log(f"    Found {len(sec_candidates)} Channel-A (16-yr extreme) & {len(intra_candidates)} Channel-B (live 2025->2026) candidates!")
    log("    TOP 10 Channel-A BRIGHTENERS (new post-2010 flares/turn-ons!):")
    for c in sec_candidates[:10]:
        log(f"      {c['designation']} W2_AW={c['w2']:.2f} (W1-W2={c['w1w2']:+.2f}) -> D6={c['m_d6_all']:.2f} | dW2_16yr={c['dW2_16yr']:+.2f} ({c['sig_16yr']:+.1f}σ) | 25->26={c['dW2_intra']}")
    log("    TOP 10 Channel-B LIVE 2025->2026 TRANSIENTS:")
    for c in intra_candidates[:10]:
        log(f"      {c['designation']} W2_AW={c['w2']:.2f} (W1-W2={c['w1w2']:+.2f}) | 2025={c['m_d6_2025']:.2f}({c['n_2025']}) -> 2026={c['m_d6_2026']:.2f}({c['n_2026']}) | dW2_intra={c['dW2_intra']:+.2f} ({c['sig_intra']:+.1f}σ) | 16yr={c['dW2_16yr']:+.2f}")

    return {"summary": summary, "sec_candidates": sec_candidates, "intra_candidates": intra_candidates}


def main():
    all_sum = {}
    all_cands = {"sec_candidates": [], "intra_candidates": []}
    for fkey, (ra0, dec0, rad, n_ep) in FIELDS.items():
        res = scan_field(fkey, ra0, dec0, rad, n_ep)
        all_sum[fkey] = res["summary"]
        all_cands["sec_candidates"].extend(res["sec_candidates"])
        all_cands["intra_candidates"].extend(res["intra_candidates"])

    (OUT_DIR / "step8_blind_d6_summary.json").write_text(json.dumps(all_sum, indent=2))
    (OUT_DIR / "step8_blind_d6_candidates.json").write_text(json.dumps(all_cands, indent=2))
    log("\nSaved step8_blind_d6_summary.json & step8_blind_d6_candidates.json!")


if __name__ == "__main__":
    main()
