#!/usr/bin/env python3
"""
Step 9n: MORE roll-locked 2025->2026 pairs to test RX J1747.4+6626 (and named comparison sources).

Why: step9 selected 7 pairs with one per 18-day bin, and RX J1747 is inside the frames of only 3 of them.
Here every well-matched 365-day pair is kept (not one per bin), so the target can be covered by more epochs.

Matching (same physics as the real search, but not capped at one pair per bin):
  - 2025 exposure e1 and 2026 exposure e2, centered (0.25 <= u,v <= 0.75)
  - |dt - 365.25| <= 15 d
  - |du, dv| distance <= 0.05 and |dlambda| <= 0.02 um  (matching roll and LVF wavelength)
Each unique e2 is used once; each e1 at most once (greedy by geometry).

Per pair: measure RX J1747, RX J17584, 2MASS J175556, WISEA J180306 and the calibrator stars.
Keep a pair only if the source is covered AND the pair star-MAD <= 0.06 mag (the real QA cut).
Per source: weighted mean difference and SNR over covered, QA-kept pairs; also the 2025 and 2026 levels
and a linear trend of the 2026 flux with time.
"""
from __future__ import annotations

import json
import math
import sys
import time

import numpy as np

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
import step9_v2_blind_d4_qa as s9  # noqa: E402

OUT = s9.OUT_DIR / "step9n_rxj1747_more_pairs.json"
MAX_PAIRS = 24

NAMED = [
    ("RX J1747.4+6626", 266.86322, 66.43993),
    ("RX J17584+6531", 269.60092, 65.51875),
    ("J175556.84+654051.8", 268.98686, 65.68109),
    ("J180306.31+674930.6", 270.776332, 67.82517),
]


def select_all_matched(exps, max_pairs):
    centered = [e for e in exps if 0.25 <= e.u <= 0.75 and 0.25 <= e.v <= 0.75]
    early = sorted([e for e in centered if e.mjd < 60970.0], key=lambda e: e.mjd)
    late = sorted([e for e in centered if e.mjd >= 61150.0], key=lambda e: e.mjd)
    cands = []
    for e1 in early:
        for e2 in late:
            dt = e2.mjd - e1.mjd
            if abs(dt - 365.25) > 15.0:
                continue
            duv = math.hypot(e2.u - e1.u, e2.v - e1.v)
            dwl = abs(e2.pred_wl_um - e1.pred_wl_um)
            if duv > 0.05 or dwl > 0.02:
                continue
            cands.append((duv + dwl + abs(dt - 365.25) / 100.0, e1, e2))
    cands.sort(key=lambda x: x[0])
    used1, used2, picked = set(), set(), []
    for cost, e1, e2 in cands:
        if e1.did in used1 or e2.did in used2:
            continue
        picked.append((e1, e2)); used1.add(e1.did); used2.add(e2.did)
        if len(picked) >= max_pairs:
            break
    picked.sort(key=lambda p: p[0].mjd)
    s9.log(f"  matched-pair candidates: {len(cands)}; selected {len(picked)} (cap {max_pairs})")
    return picked


def main():
    t0 = time.time()
    s9.log("================ STEP 9n: MORE MATCHED PAIRS FOR RX J1747 ================")
    cat = json.loads((s9.OUT_DIR / "step8_cat_ndf.json").read_text())
    stars = cat["stars"]
    star_ra = np.array([x["ra"] for x in stars], float)
    star_dec = np.array([x["dec"] for x in stars], float)
    nm_ra = np.array([x[1] for x in NAMED], float)
    nm_dec = np.array([x[2] for x in NAMED], float)

    exps = s9.ds.fetch_target_metadata_band("blind_ndf_center_d4", s9.NDF_RA, s9.NDF_DEC, 4)
    pairs = select_all_matched(exps, MAX_PAIRS)

    per_pair = []
    for pi, (e1, e2) in enumerate(pairs):
        tp = time.time()
        p1 = s9.TMP_DIR / f"n_{pi}_a_{e1.obs_id}.fits"
        p2 = s9.TMP_DIR / f"n_{pi}_b_{e2.obs_id}.fits"
        try:
            s9.download_s3_fits(e1.s3_key, p1)
            f1, e1f, sf1, se1 = s9.measure_linear_flux_frame(p1, nm_ra, nm_dec, star_ra, star_dec)
            p1.unlink(missing_ok=True)
            s9.download_s3_fits(e2.s3_key, p2)
            f2, e2f, sf2, se2 = s9.measure_linear_flux_frame(p2, nm_ra, nm_dec, star_ra, star_dec)
            p2.unlink(missing_ok=True)
        except Exception as exc:  # noqa: BLE001
            s9.log(f"  pair {pi+1}: ERROR {exc}")
            continue
        ok = np.isfinite(sf1) & np.isfinite(sf2) & (sf1 > 1000.0) & (sf2 > 1000.0)
        ratios = sf2[ok] / sf1[ok]
        med_r = float(np.median(ratios)) if ratios.size >= 10 else float("nan")
        s_dm = -2.5 * np.log10(np.clip(ratios / med_r, 0.5, 2.0))
        s_mad = 1.4826 * float(np.median(np.abs(s_dm))) if s_dm.size else float("nan")
        qa_ok = bool(np.isfinite(s_mad) and s_mad <= 0.06)
        f2c = f2 / med_r; e2c = e2f / med_r
        sources = []
        for k, (name, _, _) in enumerate(NAMED):
            cov = bool(np.isfinite(f1[k]) and np.isfinite(f2c[k]))
            sources.append({
                "name": name, "covered": cov,
                "f25_ujy": float(f1[k]) if cov else None, "e25_ujy": float(e1f[k]) if cov else None,
                "f26_ujy": float(f2c[k]) if cov else None, "e26_ujy": float(e2c[k]) if cov else None,
                "df_ujy": float(f2c[k] - f1[k]) if cov else None,
                "edf_ujy": float(math.hypot(e1f[k], e2c[k])) if cov else None,
            })
        per_pair.append({
            "pair": pi + 1, "mjd_2025": round(e1.mjd, 2), "mjd_2026": round(e2.mjd, 2),
            "u": round(e1.u, 3), "v": round(e1.v, 3), "wl_um": round(e1.pred_wl_um, 3),
            "scale_26_over_25": round(med_r, 5), "star_mad_mag": round(s_mad, 4), "qa_kept": qa_ok,
            "sources": sources,
        })
        cov_names = [s["name"] for s in sources if s["covered"]]
        # checkpoint after every pair so an interruption cannot lose completed measurements
        (s9.OUT_DIR / "step9n_checkpoint.json").write_text(json.dumps(per_pair, indent=1))
        s9.log(f"  pair {pi+1}/{len(pairs)} MJD {e1.mjd:.0f}->{e2.mjd:.0f} star_MAD={s_mad:.3f} "
               f"qa={qa_ok} covered={cov_names} ({time.time()-tp:.0f}s)")

    # Per-source summary over covered, QA-kept pairs
    summary_src = {}
    for k, (name, _, _) in enumerate(NAMED):
        rows = [(p["mjd_2025"], p["mjd_2026"], p["sources"][k]) for p in per_pair
                if p["qa_kept"] and p["sources"][k]["covered"]]
        if not rows:
            summary_src[name] = {"n_pairs": 0}
            continue
        df = np.array([r[2]["df_ujy"] for r in rows]); edf = np.array([r[2]["edf_ujy"] for r in rows])
        f25 = np.array([r[2]["f25_ujy"] for r in rows]); f26 = np.array([r[2]["f26_ujy"] for r in rows])
        w = 1.0 / edf ** 2
        mu = float(np.sum(w * df) / np.sum(w))
        e_stat = float(1.0 / math.sqrt(np.sum(w)))
        e_scat = float(np.std(df, ddof=1) / math.sqrt(len(df))) if len(df) > 1 else e_stat
        err = math.hypot(max(e_stat, e_scat), 0.015 * float(np.mean(f25 + f26)) / 2)
        t26 = np.array([r[1] for r in rows])
        slope = float(np.polyfit(t26 - t26.mean(), f26, 1)[0]) if len(rows) >= 3 else None
        summary_src[name] = {
            "n_pairs": len(rows),
            "pairs_mjd_2026": [round(float(x), 1) for x in t26],
            "df_ujy_per_pair": [round(float(x), 1) for x in df],
            "weighted_mean_df_ujy": round(mu, 1),
            "err_ujy": round(err, 1),
            "snr": round(mu / err, 2),
            "f25_mean_ujy": round(float(np.mean(f25)), 1), "f25_per_pair": [round(float(x), 1) for x in f25],
            "f26_mean_ujy": round(float(np.mean(f26)), 1), "f26_per_pair": [round(float(x), 1) for x in f26],
            "f26_trend_ujy_per_day": round(slope, 4) if slope is not None else None,
        }

    out = {
        "elapsed_s": round(time.time() - t0, 1),
        "n_pairs_selected": len(pairs), "n_pairs_measured": len(per_pair),
        "n_pairs_qa_kept": int(sum(p["qa_kept"] for p in per_pair)),
        "per_source": summary_src,
        "per_pair": per_pair,
        "note": ("Matched pairs: |dt-365.25|<=15 d, du/dv<=0.05, dlambda<=0.02 um, one use per exposure. "
                 "SNR uses the pipeline's style: weighted mean difference over covered, QA-kept pairs, error = "
                 "max(statistical, scatter) plus a 1.5% floor."),
    }
    OUT.write_text(json.dumps(out, indent=2))
    s9.log(f"saved {OUT.name} ({out['elapsed_s']} s)")
    for name, rec in summary_src.items():
        s9.log(f"  {name}: n={rec.get('n_pairs')} df={rec.get('df_ujy_per_pair')} "
               f"mean={rec.get('weighted_mean_df_ujy')} +/- {rec.get('err_ujy')} SNR={rec.get('snr')}")


if __name__ == "__main__":
    main()
