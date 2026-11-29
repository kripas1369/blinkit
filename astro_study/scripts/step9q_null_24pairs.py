#!/usr/bin/env python3
"""
Step 9q: 24-PAIR NULL for the blind search (geometry-matched exposures 0.05-2 days apart).

Same role as step9i, but with 24 pairs so the false-positive rate is measured with the same number of
pairs as the step9o population run. Pairs share (u,v) and LVF wavelength, so no real change is expected.
Pipeline and criteria are the real ones (step9j.combine), with the same star-MAD QA (> 0.06 mag excluded).
Also reports the calibrator-star control on the same pairs.
Output: population null hits (galaxies) versus star null hits, to be compared with step9o's real hits.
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

OUT = s9.OUT_DIR / "step9q_null_24pairs.json"
N_PAIRS = 24
MAX_PER_BIN = 2


def select_null_24(exps, n_pairs=N_PAIRS):
    centered = [e for e in exps if 0.25 <= e.u <= 0.75 and 0.25 <= e.v <= 0.75]
    early = sorted([e for e in centered if e.mjd < 60970.0], key=lambda e: e.mjd)
    cands = []
    for e1 in early:
        for e2 in early:
            dt = e2.mjd - e1.mjd
            if not (0.05 <= dt <= 2.0) or e2.did == e1.did:
                continue
            duv = math.hypot(e2.u - e1.u, e2.v - e1.v)
            dwl = abs(e2.pred_wl_um - e1.pred_wl_um)
            if duv > 0.05 or dwl > 0.02:
                continue
            cands.append((duv + dwl, e1, e2))
    cands.sort(key=lambda x: x[0])
    used, per_bin, picked = set(), {}, []
    for cost, e1, e2 in cands:
        if e1.did in used or e2.did in used:
            continue
        b = int((e1.mjd - 60780.0) // 12.0)
        if per_bin.get(b, 0) >= MAX_PER_BIN:
            continue
        picked.append((e1, e2)); used.update({e1.did, e2.did}); per_bin[b] = per_bin.get(b, 0) + 1
        if len(picked) >= n_pairs:
            break
    picked.sort(key=lambda p: p[0].mjd)
    s9.log(f"  null candidates: {len(cands)}; selected {len(picked)} geometry-matched 0.05-2 d pairs")
    return picked


def main():
    t0 = time.time()
    s9.log("================ STEP 9q: 24-PAIR NULL (geometry-matched, 0.05-2 d) ================")
    cat = json.loads((s9.OUT_DIR / "step8_cat_ndf.json").read_text())
    targets, stars = cat["targets"], cat["stars"]
    tgt_ra = np.array([t["ra"] for t in targets], float)
    tgt_dec = np.array([t["dec"] for t in targets], float)
    star_ra = np.array([x["ra"] for x in stars], float)
    star_dec = np.array([x["dec"] for x in stars], float)
    n_t, n_s = len(targets), len(stars)

    exps = s9.ds.fetch_target_metadata_band("blind_ndf_center_d4", s9.NDF_RA, s9.NDF_DEC, 4)
    pairs = select_null_24(exps)
    n_p = len(pairs)

    G = {k: np.full((n_p, n_t), np.nan) for k in ("f1", "e1", "f2", "e2", "df", "edf")}
    S = {k: np.full((n_p, n_s), np.nan) for k in ("f1", "e1", "f2", "e2", "df", "edf")}
    logs = []
    for pi, (e1, e2) in enumerate(pairs):
        tp = time.time()
        p1 = s9.TMP_DIR / f"q_{pi}_a_{e1.obs_id}.fits"
        p2 = s9.TMP_DIR / f"q_{pi}_b_{e2.obs_id}.fits"
        try:
            s9.download_s3_fits(e1.s3_key, p1)
            f1, e1f, sf1, se1 = s9.measure_linear_flux_frame(p1, tgt_ra, tgt_dec, star_ra, star_dec)
            p1.unlink(missing_ok=True)
            s9.download_s3_fits(e2.s3_key, p2)
            f2, e2f, sf2, se2 = s9.measure_linear_flux_frame(p2, tgt_ra, tgt_dec, star_ra, star_dec)
            p2.unlink(missing_ok=True)
        except Exception as exc:  # noqa: BLE001
            s9.log(f"  pair {pi+1}: ERROR {exc} (skipped)")
            continue
        ok = np.isfinite(sf1) & np.isfinite(sf2) & (sf1 > 1000.0) & (sf2 > 1000.0)
        ratios = sf2[ok] / sf1[ok]
        med_r = float(np.median(ratios)) if ratios.size >= 10 else 1.0
        s_dm = -2.5 * np.log10(np.clip(ratios / med_r, 0.5, 2.0))
        s_mad = 1.4826 * float(np.median(np.abs(s_dm))) if s_dm.size else float("nan")
        qa_ok = bool(np.isfinite(s_mad) and s_mad <= 0.06)
        f2c, e2c = f2 / med_r, e2f / med_r
        sf2c, se2c = sf2 / med_r, se2 / med_r
        if qa_ok:
            for mat, a, ea, b, eb in ((G, f1, e1f, f2c, e2c), (S, sf1, se1, sf2c, se2c)):
                both = np.isfinite(a) & np.isfinite(b) & (ea > 0) & (eb > 0)
                mat["f1"][pi, both] = a[both]; mat["e1"][pi, both] = ea[both]
                mat["f2"][pi, both] = b[both]; mat["e2"][pi, both] = eb[both]
                mat["df"][pi, both] = b[both] - a[both]
                mat["edf"][pi, both] = np.hypot(ea[both], eb[both])
        logs.append({"pair": pi + 1, "mjd_2025": round(e1.mjd, 2), "dt": round(e2.mjd - e1.mjd, 2),
                     "scale": round(med_r, 5), "star_mad": round(s_mad, 4), "qa_kept": qa_ok})
        s9.log(f"  null pair {pi+1}/{n_p} dt={e2.mjd-e1.mjd:.2f} star_MAD={s_mad:.3f} qa={qa_ok} ({time.time()-tp:.0f}s)")
        (s9.OUT_DIR / "step9q_checkpoint.json").write_text(json.dumps(logs, indent=1))

    g_snr, g_dm, g_same, g_np, g_pass = s9j.combine(G["df"], G["edf"], G["f1"], G["f2"], G["e1"], G["e2"], n_t)
    s_snr, s_dm, s_same, s_np, s_pass = s9j.combine(S["df"], S["edf"], S["f1"], S["f2"], S["e1"], S["e2"], n_s)
    gal_hits = sorted([{"designation": targets[gi]["designation"], "snr": round(float(g_snr[gi]), 2),
                        "dm_mag": round(float(g_dm[gi]), 3), "n_pairs": int(g_np[gi])}
                       for gi in np.where(g_pass)[0]], key=lambda h: -abs(h["snr"]))
    n_gal_scanned = int(np.sum(np.isfinite(g_snr)))
    n_star_scanned = int(np.sum(np.isfinite(s_snr)))
    star_rate = float(s_pass.sum()) / max(1, n_star_scanned)
    out = {
        "elapsed_s": round(time.time() - t0, 1),
        "n_pairs_selected": n_p, "n_pairs_qa_kept": int(sum(1 for p in logs if p["qa_kept"])),
        "pairs": logs,
        "galaxies_scanned": n_gal_scanned,
        "galaxy_null_hits": len(gal_hits),
        "galaxy_null_hits_positive": int(sum(1 for h in gal_hits if h["snr"] > 0)),
        "galaxy_null_hits_negative": int(sum(1 for h in gal_hits if h["snr"] < 0)),
        "stars_scanned": n_star_scanned,
        "star_null_hits": int(s_pass.sum()),
        "star_null_rate": round(star_rate, 5),
        "expected_galaxy_hits_from_star_rate": round(star_rate * n_gal_scanned, 2),
        "galaxy_null_hit_list": gal_hits,
    }
    OUT.write_text(json.dumps(out, indent=2))
    s9.log(f"saved {OUT.name} ({out['elapsed_s']} s)")
    s9.log(f"  24-pair NULL: galaxy hits {out['galaxy_null_hits']} (+{out['galaxy_null_hits_positive']}/"
           f"-{out['galaxy_null_hits_negative']}) of {n_gal_scanned}; star hits {out['star_null_hits']} of {n_star_scanned}; "
           f"expected from star rate {out['expected_galaxy_hits_from_star_rate']}")


if __name__ == "__main__":
    main()
