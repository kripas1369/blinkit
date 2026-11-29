#!/usr/bin/env python3
"""
Step 9m: PER-FRAME light curve of RX J1747.4+6626 (D4, 3x3 aperture) across many 2025 and 2026 frames.

Why: the roll-locked pair analysis gave only 3 usable pairs for RX J1747 (its position falls outside the
frames of pairs 2, 4, 6), and the earlier -10.9 sigma came from a split-epoch coadd with unmatched geometry.
Here every centered D4 frame that covers the source is measured individually, normalised by the
median of the calibrator stars in that same frame, and compared across time.

Output: per-frame table (MJD, u, v, wl, star-normalised flux, error), plus a control: the same
normalisation applied to the calibrator stars themselves (their scatter shows the per-frame floor).
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
import step9_v2_blind_d4_qa as s9  # noqa: E402

RA, DEC = 266.86322, 66.43993  # RX J1747.4+6626
OUT = s9.OUT_DIR / "step9m_rxj1747_frame_lc.json"
N_PER_YEAR = 14


def main():
    t0 = time.time()
    s9.log("================ STEP 9m: RX J1747 PER-FRAME LIGHT CURVE (D4) ================")
    cat = json.loads((s9.OUT_DIR / "step8_cat_ndf.json").read_text())
    stars = cat["stars"]
    star_ra = np.array([x["ra"] for x in stars], float)
    star_dec = np.array([x["dec"] for x in stars], float)

    exps = s9.ds.fetch_target_metadata_band("blind_ndf_center_d4", s9.NDF_RA, s9.NDF_DEC, 4)
    cent = [e for e in exps if 0.25 <= e.u <= 0.75 and 0.25 <= e.v <= 0.75]
    y25 = sorted([e for e in cent if e.mjd < 61041.0], key=lambda e: e.mjd)
    y26 = sorted([e for e in cent if e.mjd >= 61041.0], key=lambda e: e.mjd)
    s9.log(f"  centered D4 exposures: 2025={len(y25)} 2026={len(y26)}")

    def spread(lst, n):
        if len(lst) <= n:
            return lst
        idx = np.linspace(0, len(lst) - 1, n).round().astype(int)
        return [lst[i] for i in idx]

    chosen = spread(y25, N_PER_YEAR) + spread(y26, N_PER_YEAR)
    rows = []
    star_flux = []
    for k, e in enumerate(chosen):
        p = s9.TMP_DIR / f"m_{k}_{e.obs_id}.fits"
        try:
            s9.download_s3_fits(e.s3_key, p)
            f, ef, sf, sef = s9.measure_linear_flux_frame(
                p, np.array([RA]), np.array([DEC]), star_ra, star_dec)
        except Exception as exc:  # noqa: BLE001
            s9.log(f"  frame {k}: ERROR {exc}")
            continue
        finally:
            p.unlink(missing_ok=True)
        rows.append({"obs_id": e.obs_id, "mjd": round(e.mjd, 3), "u": round(e.u, 3), "v": round(e.v, 3),
                     "wl_um": round(e.pred_wl_um, 3), "f_gal_ujy": float(f[0]), "e_gal_ujy": float(ef[0])})
        star_flux.append(sf)
        s9.log(f"  frame {k+1}/{len(chosen)} MJD {e.mjd:.1f} gal={f[0]:.1f}+/-{ef[0]:.1f} "
               f"(finite stars {int(np.isfinite(sf).sum())})")

    S = np.array(star_flux, float)  # (n_frames, n_stars)
    # reference per star: median over frames where it is measured and bright
    with np.errstate(invalid="ignore"):
        Sref = np.nanmedian(np.where(S > 1000.0, S, np.nan), axis=0)
        ratio = S / Sref
        frame_scale = np.nanmedian(np.where(np.isfinite(ratio) & (S > 1000.0), ratio, np.nan), axis=1)
        # per-frame star scatter (control): MAD of star ratios within each frame
        star_mad = [float(1.4826 * np.nanmedian(np.abs(
            (ratio[k] / frame_scale[k]) - np.nanmedian(ratio[k] / frame_scale[k])))) for k in range(S.shape[0])]
    for k, r in enumerate(rows):
        sc = float(frame_scale[k]) if np.isfinite(frame_scale[k]) else float("nan")
        r["frame_scale"] = round(sc, 5)
        r["f_gal_norm_ujy"] = round(r["f_gal_ujy"] / sc, 1) if sc == sc else None
        r["e_gal_norm_ujy"] = round(r["e_gal_ujy"] / sc, 1) if sc == sc else None
        r["star_mad_mag_in_frame"] = round(star_mad[k], 4)

    fin = [r for r in rows if r["f_gal_norm_ujy"] is not None and np.isfinite(r["f_gal_norm_ujy"])]
    y25v = [r["f_gal_norm_ujy"] for r in fin if r["mjd"] < 61041.0]
    y26v = [r["f_gal_norm_ujy"] for r in fin if r["mjd"] >= 61041.0]
    summary = {
        "elapsed_s": round(time.time() - t0, 1),
        "n_frames_measured": len(rows),
        "n_frames_with_source": len(fin),
        "mean_2025_norm_ujy": round(float(np.mean(y25v)), 1) if y25v else None,
        "mean_2026_norm_ujy": round(float(np.mean(y26v)), 1) if y26v else None,
        "std_2025_norm_ujy": round(float(np.std(y25v, ddof=1)), 1) if len(y25v) > 1 else None,
        "std_2026_norm_ujy": round(float(np.std(y26v, ddof=1)), 1) if len(y26v) > 1 else None,
        "frames": rows,
        "note": ("f_gal_norm = galaxy flux divided by the frame's median star ratio to the per-star reference. "
                 "Frame-to-frame scatter of the stars (star_mad_mag_in_frame) sets the per-frame floor."),
    }
    OUT.write_text(json.dumps(summary, indent=2))
    s9.log(f"saved {OUT.name}: frames with source {len(fin)}/{len(rows)}; "
           f"2025 mean {summary['mean_2025_norm_ujy']} (sd {summary['std_2025_norm_ujy']}), "
           f"2026 mean {summary['mean_2026_norm_ujy']} (sd {summary['std_2026_norm_ujy']}) ({summary['elapsed_s']} s)")


if __name__ == "__main__":
    main()
