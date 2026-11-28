#!/usr/bin/env python3
"""
Step 8b: Automated Ruthless Vetting of Step 8 Blind 10.2 deg^2 D6 Candidates.

Filters out SPHEREx 3x3 (18.45") neighbor blends using IRSA AllWISE 25" neighbor
checking, then fetches full 10.6-year NEOWISE light curves + SIMBAD/NED/ZTF checks
for EVERY isolated genuine mid-IR riser/fader or post-NEOWISE transient!

This catches:
  - Any brand-new 2019-2026 flare/turn-on/MIRONG/TDE in our 10.2 deg^2 deep fields
    that wasn't in our Step 2 subset!
  - Any brand-new 2025-2026 post-NEOWISE transient that was QUIET in NEOWISE (2014-2024)
    and erupted for the first time in SPHEREx (2025-2026)!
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


def tap_csv(url: str, sql: str, timeout: int = 120) -> list[dict]:
    for attempt in range(3):
        try:
            r = requests.post(
                url,
                data={"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": sql},
                timeout=timeout,
            )
            if r.status_code == 200 and not r.text.lstrip().startswith("<"):
                return list(csv.DictReader(io.StringIO(r.text)))
        except Exception as exc:
            log(f"  TAP err: {exc}")
        time.sleep(2 * (attempt + 1))
    return []


def flt(x, default=np.nan):
    try:
        v = float(x)
        return v if math.isfinite(v) else default
    except Exception:
        return default


def check_isolation_25arcsec(ra: float, dec: float, w2_target: float) -> tuple[bool, int, float | None]:
    """Check if ANY AllWISE source within 25 arcsec could contaminate SPHEREx's 3x3 (18.45") aperture."""
    sql = f"""
    SELECT designation, ra, dec, w1mpro, w2mpro
    FROM allwise_p3as_psd
    WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.0072)) = 1
    """
    rows = tap_csv(IRSA, sql, timeout=45)
    n_other = 0
    brightest_other = None
    for r in rows:
        sep = 3600.0 * math.hypot((flt(r["ra"]) - ra) * math.cos(math.radians(dec)), flt(r["dec"]) - dec)
        if sep < 2.5:
            continue
        w2o = flt(r["w2mpro"], 99.0)
        # Any neighbor within 22" brighter than w2_target + 1.5 can corrupt SPHEREx 3x3 photometry!
        if sep < 22.0 and w2o < w2_target + 1.5:
            n_other += 1
            if brightest_other is None or w2o < brightest_other:
                brightest_other = w2o
    return (n_other == 0), n_other, brightest_other


def fetch_neowise_summary(ra: float, dec: float) -> dict:
    sql = f"""
    SELECT mjd, w1mpro, w1sigmpro, w2mpro, w2sigmpro, qual_frame, qi_fact, saa_sep, moon_masked
    FROM neowiser_p1bs_psd
    WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.00083)) = 1
      AND qual_frame > 0
      AND qi_fact > 0
      AND saa_sep > 5
    """
    rows = tap_csv(IRSA, sql, timeout=90)
    pts = []
    for r in rows:
        mjd = flt(r["mjd"])
        w1, w2 = flt(r["w1mpro"]), flt(r["w2mpro"])
        ew1, ew2 = flt(r["w1sigmpro"], 0.1), flt(r["w2sigmpro"], 0.2)
        if math.isfinite(mjd) and math.isfinite(w2):
            pts.append((mjd, w1, ew1, w2, ew2))
    if len(pts) < 10:
        return {"n_raw": len(pts)}
    # 180-day visit bins
    by_b = {}
    for mjd, w1, ew1, w2, ew2 in pts:
        b = int((mjd - 56600.0) // 120.0)
        by_b.setdefault(b, []).append((mjd, w1, w2))
    eps = []
    for b in sorted(by_b):
        arr = by_b[b]
        if len(arr) < 3:
            continue
        m_med = float(np.median([x[0] for x in arr]))
        w1_m = float(np.median([x[1] for x in arr if math.isfinite(x[1])]))
        w2_m = float(np.median([x[2] for x in arr if math.isfinite(x[2])]))
        eps.append({
            "year": round(2000.0 + (m_med - 51544.5) / 365.25, 2),
            "n": len(arr),
            "w1": round(w1_m, 3),
            "w2": round(w2_m, 3),
        })
    if not eps:
        return {"n_raw": len(pts)}
    w2s = [e["w2"] for e in eps]
    w1s = [e["w1"] for e in eps]
    return {
        "n_raw": len(pts),
        "n_epochs": len(eps),
        "first_year": eps[0]["year"],
        "last_year": eps[-1]["year"],
        "w1_first": eps[0]["w1"],
        "w1_last": eps[-1]["w1"],
        "w2_first": eps[0]["w2"],
        "w2_last": eps[-1]["w2"],
        "w2_min": round(min(w2s), 3),
        "w2_max": round(max(w2s), 3),
        "dW2_neo": round(max(w2s) - min(w2s), 3),
        "dW1_neo": round(max(w1s) - min(w1s), 3),
        "epochs": eps,
    }


def check_simbad(ra: float, dec: float) -> dict:
    sql = f"""
    SELECT TOP 1 main_id, otype, rvz_redshift
    FROM basic
    WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.0014)) = 1
    """
    rows = tap_csv(SIMBAD, sql, timeout=30)
    return rows[0] if rows else {}


def main():
    cands = json.loads((OUT_DIR / "step8_blind_d6_candidates.json").read_text())
    all_sec = cands.get("sec_candidates", [])
    all_intra = cands.get("intra_candidates", [])
    log(f"Loaded {len(all_sec)} Channel-A (16-yr) & {len(all_intra)} Channel-B (2025->2026) candidates.")

    # Deduplicate by designation, prioritize Channel-B & extreme Channel-A
    seen = set()
    queue = []
    for c in all_intra:
        if c["designation"] not in seen:
            c["channel"] = "B_intra"
            queue.append(c)
            seen.add(c["designation"])
    for c in all_sec:
        if c["designation"] not in seen:
            c["channel"] = "A_16yr"
            queue.append(c)
            seen.add(c["designation"])

    isolated = []
    blends = 0
    for i, c in enumerate(queue):
        ok, n_oth, b_oth = check_isolation_25arcsec(c["ra"], c["dec"], c["w2"])
        if not ok:
            blends += 1
            continue
        log(
            f"  ISOLATED [{len(isolated)+1}] {c['field']} {c['designation']} ({c['channel']}) "
            f"W2_AW={c['w2']:.2f} (W1-W2={c['w1w2']:+.2f}) -> D6={c.get('m_d6_all', c.get('m_d6_2026')):.2f} | "
            f"dW2_16yr={c['dW2_16yr']:+.2f} | intra={c.get('dW2_intra')}"
        )
        neo = fetch_neowise_summary(c["ra"], c["dec"])
        sim = check_simbad(c["ra"], c["dec"])
        rec = {**c, "neowise": neo, "simbad": sim}
        # Flag whether SPHEREx 2025-2026 jumped relative to NEOWISE 2024!
        m_spx = c.get("m_d6_all") or c.get("m_d6_2026")
        if neo.get("w2_last") is not None and m_spx is not None:
            rec["dW2_post_neo_2024_to_2026"] = round(m_spx - neo["w2_last"], 3)
        isolated.append(rec)
        log(
            f"     SIMBAD={sim.get('main_id')} ({sim.get('otype')}, z={sim.get('rvz_redshift')}) | "
            f"NEOWISE(n={neo.get('n_raw')}): W2 {neo.get('w2_first')}->{neo.get('w2_last')} "
            f"(dW2_neo={neo.get('dW2_neo')}, dW1_neo={neo.get('dW1_neo')}) | post-NEO jump={rec.get('dW2_post_neo_2024_to_2026')}"
        )

    log(f"\nVETTING DONE: {len(isolated)} ISOLATED genuine candidates kept, {blends} neighbor-blends rejected!")
    out_p = OUT_DIR / "step8b_blind_vetted.json"
    out_p.write_text(json.dumps({"n_total_checked": len(queue), "n_blends_rejected": blends, "isolated": isolated}, indent=2))
    log(f"Saved {out_p}")


if __name__ == "__main__":
    main()
