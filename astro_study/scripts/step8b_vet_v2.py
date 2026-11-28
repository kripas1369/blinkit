#!/usr/bin/env python3
"""
Step 8b v2: robust vetting of ALL step-8 blind D6 candidates (no early stop).

Changes vs step8b_vet_blind_discoveries.py:
  * Neighbor-isolation rule matched to the band of the candidate (W2):
    reject any AllWISE neighbor within 22" with W2 < W2_target + 2.0
    (the same 22" / +2.0 mag logic used for the D4/W1 transient vetting in step9b).
  * Per-candidate try/except and retries; a stalled query no longer stops the run.
  * Short timeouts; progress logging; incremental JSON checkpoint every 10 candidates.
  * Every candidate gets a verdict, including the ones rejected as blends.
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
OUT_P = OUT_DIR / "step8b_v2_vetted.json"


def log(msg: str):
    print(msg, flush=True)


def tap_csv(url: str, sql: str, timeout: int = 30, tries: int = 3) -> list[dict] | None:
    """Return list of rows, or None if the service failed on every try."""
    for attempt in range(tries):
        try:
            r = requests.post(
                url,
                data={"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": sql},
                timeout=timeout,
            )
            if r.status_code == 200 and not r.text.lstrip().startswith("<"):
                return list(csv.DictReader(io.StringIO(r.text)))
        except Exception as exc:  # network / timeout
            log(f"    TAP err (try {attempt+1}): {type(exc).__name__}")
        time.sleep(1.5 * (attempt + 1))
    return None


def flt(x, default=float("nan")):
    try:
        v = float(x)
        return v if math.isfinite(v) else default
    except Exception:
        return default


def isolation(ra: float, dec: float, w2_target: float):
    """Return (status, n_contam, brightest_contam_w2). status in {ok, blend, failed}."""
    sql = f"""
    SELECT designation, ra, dec, w2mpro
    FROM allwise_p3as_psd
    WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.0072)) = 1
    """
    rows = tap_csv(IRSA, sql, timeout=30)
    if rows is None:
        return "failed", None, None
    n = 0
    bright = None
    for r in rows:
        sep = 3600.0 * math.hypot((flt(r["ra"]) - ra) * math.cos(math.radians(dec)),
                                  flt(r["dec"]) - dec)
        if sep < 2.5:  # the target itself
            continue
        w2o = flt(r["w2mpro"], 99.0)
        if sep < 22.0 and w2o < w2_target + 2.0:
            n += 1
            bright = w2o if bright is None else min(bright, w2o)
    return ("ok" if n == 0 else "blend"), n, bright


def neowise_summary(ra: float, dec: float):
    sql = f"""
    SELECT mjd, w1mpro, w1sigmpro, w2mpro, w2sigmpro
    FROM neowiser_p1bs_psd
    WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.00083)) = 1
      AND qual_frame > 0 AND qi_fact > 0 AND saa_sep > 5
    """
    rows = tap_csv(IRSA, sql, timeout=60)
    if rows is None:
        return None
    pts = []
    for r in rows:
        mjd, w1, w2 = flt(r["mjd"]), flt(r["w1mpro"]), flt(r["w2mpro"])
        if math.isfinite(mjd) and math.isfinite(w2):
            pts.append((mjd, w1, w2))
    if len(pts) < 10:
        return {"n_raw": len(pts)}
    by_b: dict[int, list] = {}
    for mjd, w1, w2 in pts:
        by_b.setdefault(int((mjd - 56600.0) // 120.0), []).append((mjd, w1, w2))
    eps = []
    for b in sorted(by_b):
        arr = by_b[b]
        if len(arr) < 3:
            continue
        m_med = float(np.median([x[0] for x in arr]))
        eps.append({
            "year": round(2000.0 + (m_med - 51544.5) / 365.25, 2),
            "n": len(arr),
            "w1": round(float(np.median([x[1] for x in arr if math.isfinite(x[1])])), 3),
            "w2": round(float(np.median([x[2] for x in arr if math.isfinite(x[2])])), 3),
        })
    if not eps:
        return {"n_raw": len(pts)}
    w2s = [e["w2"] for e in eps]
    w1s = [e["w1"] for e in eps]
    return {
        "n_raw": len(pts), "n_epochs": len(eps),
        "w2_first": eps[0]["w2"], "w2_last": eps[-1]["w2"],
        "dW2_neo": round(max(w2s) - min(w2s), 3),
        "dW1_neo": round(max(w1s) - min(w1s), 3),
        "epochs": eps,
    }


def simbad(ra: float, dec: float):
    sql = f"""
    SELECT TOP 1 main_id, otype, rvz_redshift
    FROM basic
    WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.0014)) = 1
    """
    rows = tap_csv(SIMBAD, sql, timeout=30)
    if rows is None:
        return None
    return rows[0] if rows else {}


def checkpoint(records: list[dict], queue_len: int, complete: bool):
    OUT_P.write_text(json.dumps({
        "complete": complete,
        "n_total_checked": queue_len,
        "n_done": len(records),
        "n_ok_isolated": sum(1 for r in records if r["isolation"] == "ok"),
        "n_blend": sum(1 for r in records if r["isolation"] == "blend"),
        "n_failed": sum(1 for r in records if r["isolation"] == "failed"),
        "records": records,
    }, indent=2))


def main():
    cands = json.loads((OUT_DIR / "step8_blind_d6_candidates.json").read_text())
    all_sec = cands.get("sec_candidates", [])
    all_intra = cands.get("intra_candidates", [])
    log(f"Loaded {len(all_sec)} Channel-A (16-yr) and {len(all_intra)} Channel-B candidates.")

    seen, queue = set(), []
    for chan, lst in (("B_intra", all_intra), ("A_16yr", all_sec)):
        for c in lst:
            if c["designation"] not in seen:
                c = dict(c)
                c["channel"] = chan
                queue.append(c)
                seen.add(c["designation"])

    records = []
    for i, c in enumerate(queue, 1):
        ra, dec, w2 = float(c["ra"]), float(c["dec"]), float(c["w2"])
        rec = {
            "designation": c["designation"], "field": c.get("field"), "channel": c["channel"],
            "ra": ra, "dec": dec, "w2_aw": w2, "w1w2": c.get("w1w2"),
            "dW2_16yr": c.get("dW2_16yr"), "dW2_intra": c.get("dW2_intra"),
            "m_d6": c.get("m_d6_all", c.get("m_d6_2026")),
        }
        try:
            status, n_c, b_c = isolation(ra, dec, w2)
            rec.update({"isolation": status, "n_contaminants_22as": n_c, "brightest_contam_w2": b_c})
            if status == "ok":
                neo = neowise_summary(ra, dec)
                sim = simbad(ra, dec)
                rec["neowise"] = neo
                rec["simbad"] = sim
                if neo and neo.get("w2_last") is not None and rec["m_d6"] is not None:
                    rec["dW2_post_neo"] = round(float(rec["m_d6"]) - neo["w2_last"], 3)
        except Exception as exc:
            rec["isolation"] = "failed"
            rec["error"] = f"{type(exc).__name__}: {exc}"
        records.append(rec)
        tag = rec["isolation"]
        extra = ""
        if tag == "ok":
            s = rec.get("simbad") or {}
            n = rec.get("neowise") or {}
            extra = (f" SIMBAD={s.get('main_id') if s else None} ({s.get('otype') if s else None}, "
                     f"z={s.get('rvz_redshift') if s else None}) NEO dW2={n.get('dW2_neo')} "
                     f"dW1={n.get('dW1_neo')} post={rec.get('dW2_post_neo')}")
        elif tag == "blend":
            extra = f" contaminated by {rec['n_contaminants_22as']} neighbor(s), brightest W2={rec['brightest_contam_w2']}"
        log(f"[{i}/{len(queue)}] {rec['field']} {rec['designation']} {rec['channel']} -> {tag}{extra}")
        if i % 10 == 0:
            checkpoint(records, len(queue), complete=False)

    checkpoint(records, len(queue), complete=True)
    ok = [r for r in records if r["isolation"] == "ok"]
    log("\nDONE.")
    log(f"Total {len(queue)} | isolated {len(ok)} | blends {sum(r['isolation']=='blend' for r in records)} "
        f"| failed {sum(r['isolation']=='failed' for r in records)}")
    log(f"Saved {OUT_P}")


if __name__ == "__main__":
    main()
