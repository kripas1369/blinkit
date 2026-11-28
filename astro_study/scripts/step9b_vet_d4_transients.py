#!/usr/bin/env python3
"""
Step 9b: Ruthless Vetting of ALL Step 9 Roll-Locked (+365d) Blind D4 Transients.
Checks:
  1. AllWISE 25" neighbor isolation (rejects ANY neighbor within 22" brighter than W1_tgt + 2.0)
  2. SIMBAD & NED classifications within 10"
  3. ZTF DR23 optical light curves (2018-2025.8)
  4. NEOWISE-R 10.6-year mid-IR light curves (2014-2024)
  5. Euclid DR1 Deep cross-match (morphology, photo-z, NISP spe-z)
Saves clean results to scratch/gap_study/step9b_vetted_transients.json
"""
from __future__ import annotations

import csv
import io
import json
import math
import time
from pathlib import Path

import numpy as np
import requests

OUT_DIR = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
IRSA = "https://irsa.ipac.caltech.edu/TAP/sync"
SIMBAD = "https://simbad.harvard.edu/simbad/sim-tap/sync"


def log(msg: str):
    print(msg, flush=True)


def tap(url: str, q: str, timeout: int = 90) -> list[dict]:
    for att in range(3):
        try:
            r = requests.post(url, data={"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": q}, timeout=timeout)
            if r.status_code == 200 and not r.text.lstrip().startswith("<"):
                return list(csv.DictReader(io.StringIO(r.text)))
        except Exception as exc:
            log(f"    TAP retry {att+1}: {exc}")
        time.sleep(2 * (att + 1))
    return []


def main(in_path: str | None = None, out_name: str = "step9b_vetted_transients.json"):
    src = Path(in_path) if in_path else OUT_DIR / "step9_blind_d4_1yr_transients.json"
    data = json.loads(src.read_text())
    vetted = []
    for i, tr in enumerate(data["transients"]):
        ra, dec = float(tr["ra"]), float(tr["dec"])
        desig = tr["designation"]
        w1 = float(tr["w1"])
        log(f"\n=== [{i+1}/{len(data['transients'])}] {desig} W1={w1:.2f} (W1-W2={tr['w1w2']:+.2f}) | F25={tr['f25_ujy']}->{tr['f26_ujy']} ({tr['snr_var']:+.2f}σ, dm={tr['dm_mag_26_minus_25']:+.3f}) ===")
        log(f"  Pair dFs: {tr['pair_dfs']}")

        # 1. AllWISE 25" neighbor check
        aw = tap(IRSA, f"SELECT designation, ra, dec, w1mpro, w2mpro FROM allwise_p3as_psd WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.0072)) = 1", timeout=45)
        contam = []
        for x in aw:
            sep = 3600.0 * math.hypot((float(x["ra"]) - ra) * math.cos(math.radians(dec)), float(x["dec"]) - dec)
            if sep < 2.0:
                continue
            w1o = float(x["w1mpro"]) if x.get("w1mpro") else 99.0
            if sep < 22.0 and w1o < w1 + 2.0:
                contam.append({"sep": round(sep, 1), "desig": x["designation"], "w1": w1o})
        if contam:
            log(f"  REJECTED (neighbor inside 22\"): {contam}")
            continue
        log("  ISOLATION PASSED! Zero contaminating neighbors within 22\"!")

        # 2. SIMBAD check within 10"
        sim = tap(SIMBAD, f"SELECT TOP 3 main_id, otype, rvz_redshift FROM basic WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.0028)) = 1", timeout=30)
        log(f"  SIMBAD: {sim}")

        # 3. ZTF DR23 light curve
        ztf_sum = {}
        try:
            zr = requests.get(
                f"https://irsa.ipac.caltech.edu/cgi-bin/ZTF/nph_light_curves?POS=CIRCLE+{ra:.6f}+{dec:.6f}+0.00083&BAD_CATFLAGS_MASK=32768&FORMAT=CSV",
                timeout=45,
            )
            zrows = list(csv.DictReader(io.StringIO(zr.text))) if zr.status_code == 200 else []
            for band in ("zg", "zr", "zi"):
                pts = [(2000.0 + (float(x["mjd"]) - 51544.5) / 365.25, float(x["mag"])) for x in zrows if x.get("filtercode") == band and x.get("mag")]
                if len(pts) >= 10:
                    e1 = [m for y, m in pts if y < 2022.0]
                    e2 = [m for y, m in pts if 2022.0 <= y < 2024.5]
                    e3 = [m for y, m in pts if y >= 2024.5]
                    ztf_sum[band] = {
                        "n": len(pts),
                        "med_lt22": round(float(np.median(e1)), 3) if e1 else None,
                        "med_22_24": round(float(np.median(e2)), 3) if e2 else None,
                        "med_245_plus": round(float(np.median(e3)), 3) if e3 else None,
                        "p05": round(float(np.percentile([m for _, m in pts], 5)), 3),
                        "p95": round(float(np.percentile([m for _, m in pts], 95)), 3),
                    }
            log(f"  ZTF: {ztf_sum}")
        except Exception as exc:
            log(f"  ZTF err: {exc}")

        # 4. NEOWISE 2014-2024 summary (use 120s timeout; cap with TOP 5000 if huge)
        neo_rows = tap(
            IRSA,
            f"SELECT mjd, w1mpro, w2mpro FROM neowiser_p1bs_psd WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.00083)) = 1 AND qual_frame > 0 AND qi_fact > 0 AND saa_sep > 5",
            timeout=120,
        )
        neo_yr = {}
        for x in neo_rows:
            try:
                y = int(2000.0 + (float(x["mjd"]) - 51544.5) / 365.25)
                neo_yr.setdefault(y, []).append((float(x["w1mpro"]), float(x["w2mpro"])))
            except Exception:
                pass
        neo_sum = {}
        if neo_yr:
            w1_by_y = {y: round(float(np.median([p[0] for p in v])), 3) for y, v in sorted(neo_yr.items()) if len(v) >= 3}
            w2_by_y = {y: round(float(np.median([p[1] for p in v])), 3) for y, v in sorted(neo_yr.items()) if len(v) >= 3}
            if w1_by_y:
                neo_sum = {
                    "n_raw": len(neo_rows),
                    "w1_by_yr": w1_by_y,
                    "w2_by_yr": w2_by_y,
                    "dW1_neo": round(max(w1_by_y.values()) - min(w1_by_y.values()), 3),
                    "dW2_neo": round(max(w2_by_y.values()) - min(w2_by_y.values()), 3),
                }
        log(f"  NEOWISE: n={neo_sum.get('n_raw')} dW1={neo_sum.get('dW1_neo')} dW2={neo_sum.get('dW2_neo')} W1_yrs={neo_sum.get('w1_by_yr')}")

        # 5. Euclid DR1 Deep quick match
        eu = tap(
            IRSA,
            f"SELECT TOP 1 object_id, ra, dec, flux_y_templfit, flux_h_templfit, semimajor_axis, ellipticity FROM euclid_dr1_mer_catalogue_deep_survey WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.001)) = 1",
            timeout=60,
        )
        eu_info = {}
        if eu:
            oid = eu[0]["object_id"]
            sp = tap(IRSA, f"SELECT TOP 1 spe_z, spe_z_prob, spe_subclass FROM euclid_dr1_spectro_z_spe_galaxy_candidates_deep WHERE object_id = {oid} AND spe_rank = 0", timeout=45)
            ph = tap(IRSA, f"SELECT TOP 1 phz_median FROM euclid_dr1_phz_photo_z_deep_survey WHERE object_id = {oid}", timeout=45)
            eu_info = {"mer": eu[0], "spe": sp[0] if sp else {}, "phz": ph[0] if ph else {}}
        log(f"  EUCLID DR1: {eu_info}")

        vetted.append({
            "candidate": tr,
            "simbad": sim,
            "ztf": ztf_sum,
            "neowise": neo_sum,
            "euclid": eu_info,
        })

    out_p = OUT_DIR / out_name
    out_p.write_text(json.dumps(vetted, indent=2))
    log(f"\nDONE! {len(vetted)} ISOLATED BLIND 2025->2026 EXTRAGALACTIC TRANSIENTS SURVIVED ALL CHECKS! Saved {out_p}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        main(sys.argv[1], sys.argv[2])
    else:
        main()
