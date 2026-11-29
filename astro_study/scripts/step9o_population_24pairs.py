#!/usr/bin/env python3
"""
Step 9o: FULL blind search on the 24 matched 2025->2026 pairs from step9n, with a population control.

Why: the step9n pair set gives 9 to 14 covering pairs per named source. A single galaxy's SNR is only
meaningful relative to the population measured on the same pairs. This run measures ALL 3,780 NDF galaxies
and ALL calibrator stars on the 24 pairs, applies the real pipeline's QA and criteria (step9j.combine), and
reports:
  - how many galaxies pass the blind criteria over 24 pairs (vs 7 over 6 pairs in the real run)
  - each named source's rank in the |SNR| distribution of the population on the same pairs
  - the star-based expectation for galaxy hits (stars measured with the same criteria)
Named sources (RX J1747, RX J17584, J175556, J180306) are appended as extra targets.
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
import step9_v2_blind_d4_qa as s9  # noqa: E402
import step9j_year_scale_control as s9j  # noqa: E402
import step9n_rxj1747_more_pairs as s9n  # noqa: E402

OUT = s9.OUT_DIR / "step9o_population_24pairs.json"


def main():
    t0 = time.time()
    s9.log("================ STEP 9o: FULL BLIND SEARCH ON 24 MATCHED PAIRS ================")
    cat = json.loads((s9.OUT_DIR / "step8_cat_ndf.json").read_text())
    targets, stars = cat["targets"], cat["stars"]
    n_gal = len(targets)
    named = s9n.NAMED
    tgt_ra = np.concatenate([np.array([t["ra"] for t in targets], float),
                             np.array([x[1] for x in named], float)])
    tgt_dec = np.concatenate([np.array([t["dec"] for t in targets], float),
                              np.array([x[2] for x in named], float)])
    star_ra = np.array([x["ra"] for x in stars], float)
    star_dec = np.array([x["dec"] for x in stars], float)
    n_t, n_s = len(tgt_ra), len(star_ra)

    exps = s9.ds.fetch_target_metadata_band("blind_ndf_center_d4", s9.NDF_RA, s9.NDF_DEC, 4)
    pairs = s9n.select_all_matched(exps, 24)
    n_p = len(pairs)

    G = {k: np.full((n_p, n_t), np.nan) for k in ("f1", "e1", "f2", "e2", "df", "edf")}
    S = {k: np.full((n_p, n_s), np.nan) for k in ("f1", "e1", "f2", "e2", "df", "edf")}
    pair_logs = []
    for pi, (e1, e2) in enumerate(pairs):
        tp = time.time()
        p1 = s9.TMP_DIR / f"o_{pi}_a_{e1.obs_id}.fits"
        p2 = s9.TMP_DIR / f"o_{pi}_b_{e2.obs_id}.fits"
        try:
            s9.download_s3_fits(e1.s3_key, p1)
            f1, e1f, sf1, se1 = s9.measure_linear_flux_frame(p1, tgt_ra, tgt_dec, star_ra, star_dec)
            p1.unlink(missing_ok=True)
            s9.download_s3_fits(e2.s3_key, p2)
            f2, e2f, sf2, se2 = s9.measure_linear_flux_frame(p2, tgt_ra, tgt_dec, star_ra, star_dec)
            p2.unlink(missing_ok=True)
        except Exception as exc:  # noqa: BLE001
            s9.log(f"  pair {pi+1}: ERROR {exc} (skipped)")
            pair_logs.append({"pair": pi + 1, "error": str(exc)})
            continue
        ok = np.isfinite(sf1) & np.isfinite(sf2) & (sf1 > 1000.0) & (sf2 > 1000.0)
        ratios = sf2[ok] / sf1[ok]
        med_r = float(np.median(ratios)) if ratios.size >= 10 else 1.0
        s_dm = -2.5 * np.log10(np.clip(ratios / med_r, 0.5, 2.0))
        s_mad = 1.4826 * float(np.median(np.abs(s_dm))) if s_dm.size else float("nan")
        qa_ok = bool(np.isfinite(s_mad) and s_mad <= 0.06)
        f2c, e2c = f2 / med_r, e2f / med_r
        sf2c, se2c = sf2 / med_r, se2 / med_r
        for mat, a, ea, b, eb in ((G, f1, e1f, f2c, e2c), (S, sf1, se1, sf2c, se2c)):
            both = np.isfinite(a) & np.isfinite(b) & (ea > 0) & (eb > 0)
            if not qa_ok:
                continue  # QA-failed pair: leave NaN, exactly like the real run
            mat["f1"][pi, both] = a[both]; mat["e1"][pi, both] = ea[both]
            mat["f2"][pi, both] = b[both]; mat["e2"][pi, both] = eb[both]
            mat["df"][pi, both] = b[both] - a[both]
            mat["edf"][pi, both] = np.hypot(ea[both], eb[both])
        pair_logs.append({"pair": pi + 1, "mjd_2025": round(e1.mjd, 2), "mjd_2026": round(e2.mjd, 2),
                          "scale": round(med_r, 5), "star_mad": round(s_mad, 4), "qa_kept": qa_ok})
        s9.log(f"  pair {pi+1}/{n_p} star_MAD={s_mad:.3f} qa={qa_ok} ({time.time()-tp:.0f}s)")
        (s9.OUT_DIR / "step9o_checkpoint_pairs.json").write_text(json.dumps(pair_logs, indent=1))

    s_snr, s_dm, s_same, s_np, s_pass = s9j.combine(S["df"], S["edf"], S["f1"], S["f2"], S["e1"], S["e2"], n_s)
    g_snr, g_dm, g_same, g_np, g_pass = s9j.combine(G["df"], G["edf"], G["f1"], G["f2"], G["e1"], G["e2"], n_t)

    # population distribution (catalog galaxies only, excluding named appended sources)
    pop = g_snr[:n_gal]
    pop_abs = np.abs(pop[np.isfinite(pop)])
    named_out = {}
    for k, (name, _, _) in enumerate(named):
        gi = n_gal + k
        if not np.isfinite(g_snr[gi]):
            named_out[name] = {"snr": None}
            continue
        named_out[name] = {
            "snr_24pairs": round(float(g_snr[gi]), 2),
            "dm_mag": round(float(g_dm[gi]), 3),
            "n_pairs": int(g_np[gi]),
            "passes_blind_criteria": bool(g_pass[gi]),
            "percentile_abs_snr_in_population": round(100.0 * float(np.mean(pop_abs < abs(g_snr[gi]))), 2),
            "n_population_with_abs_snr_ge_this": int(np.sum(pop_abs >= abs(g_snr[gi]))),
        }

    # Star-based expectation for galaxy hits over these 24 pairs
    star_rate = float(s_pass.sum()) / max(1, int(np.sum(np.isfinite(s_snr))))
    gal_rate = float(g_pass[:n_gal].sum()) / max(1, int(np.sum(np.isfinite(g_snr[:n_gal]))))
    summary = {
        "elapsed_s": round(time.time() - t0, 1),
        "n_pairs_selected": n_p,
        "n_pairs_qa_kept": int(sum(1 for p in pair_logs if p.get("qa_kept"))),
        "pairs": pair_logs,
        "galaxies_scanned_ge2_pairs": int(np.sum(np.isfinite(g_snr[:n_gal]))),
        "galaxy_blind_hits": int(g_pass[:n_gal].sum()),
        "galaxy_blind_hits_positive": int(np.sum(g_pass[:n_gal] & (g_snr[:n_gal] > 0))),
        "galaxy_blind_hits_negative": int(np.sum(g_pass[:n_gal] & (g_snr[:n_gal] < 0))),
        "stars_scanned": int(np.sum(np.isfinite(s_snr))),
        "star_blind_hits": int(s_pass.sum()),
        "star_hit_rate": round(star_rate, 5),
        "galaxy_hit_rate": round(gal_rate, 5),
        "expected_galaxy_hits_from_star_rate": round(star_rate * int(np.sum(np.isfinite(g_snr[:n_gal]))), 2),
        "named_sources": named_out,
        "galaxy_hit_list": sorted([{"designation": targets[gi]["designation"],
                                    "snr": round(float(g_snr[gi]), 2), "dm_mag": round(float(g_dm[gi]), 3),
                                    "n_pairs": int(g_np[gi])}
                                   for gi in np.where(g_pass[:n_gal])[0]], key=lambda h: -abs(h["snr"])),
    }
    OUT.write_text(json.dumps(summary, indent=2))
    s9.log(f"saved {OUT.name} ({summary['elapsed_s']} s)")
    s9.log(f"  galaxy hits over 24 pairs: {summary['galaxy_blind_hits']} "
           f"(+{summary['galaxy_blind_hits_positive']}/-{summary['galaxy_blind_hits_negative']}); "
           f"star hits: {summary['star_blind_hits']}/{summary['stars_scanned']}; "
           f"expected from star rate: {summary['expected_galaxy_hits_from_star_rate']}")
    for name, rec in named_out.items():
        s9.log(f"  {name}: {rec}")


if __name__ == "__main__":
    main()
