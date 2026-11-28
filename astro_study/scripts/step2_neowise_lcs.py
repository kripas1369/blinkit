"""Step 2: Continuous 10.6-year NEOWISE-R (2013-12 to 2024-07) quarterly light curves across NDF & SDF.

Crucial polar-field physics:
  Because NDF (ecl lat +90) and SDF (ecl lat -82) sit in WISE's continuous viewing zone,
  sources have ~500-16,000 single exposures over 2014-2024 with near-continuous cadence!
  We therefore bin clean exposures into fixed 90-day (quarterly) bins (MJD 56640..60540 -> ~43 epochs)
  with iterative 3.5-sigma clipping and empirical uncertainty estimation.

Target selection (~100 high-yield sources across 10.2 deg^2):
  1. All 15 Pool B (AllWISE var_flg >= 7, non-stellar, isolated)
  2. Top 25 non-extended (ext_flg <= 1) brightened (dW <= -0.25) & large colour-change (|dCol| >= 0.35)
  3. Top 56 brightest isolated extragalactic galaxies & AGN (catches 2019-2024 post-CatWISE flares/TDEs/CL-AGN!)
  4. 4 non-variable isolated field controls (2 NDF, 2 SDF) for NEOWISE<->SPHEREx zero-point verification

Saves incrementally to:
  - scratch/gap_study/neowise_lcs.json
  - scratch/gap_study/step2_ranked.json
"""
import concurrent.futures as cf
import csv
import io
import json
import math
import time
from pathlib import Path

import numpy as np
import requests

IRSA = "https://irsa.ipac.caltech.edu/TAP/sync"
OUT_DIR = Path("scratch/gap_study")
STEP1 = json.load(open(OUT_DIR / "step1_candidates.json"))


def flt(x, default=np.nan):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def select_targets() -> list[dict]:
    chosen: dict[str, dict] = {}

    def add(rec: dict, tag: str):
        d = rec["designation"]
        if d not in chosen:
            r = dict(rec)
            r["sel_tags"] = [tag]
            chosen[d] = r
        elif tag not in chosen[d]["sel_tags"]:
            chosen[d]["sel_tags"].append(tag)

    # 1. All Pool B (AllWISE var_flg >= 7)
    for x in STEP1:
        if "B_varflg" in x["pools"]:
            add(x, "varflg7")

    # 2. Top 25 non-extended brightened or colour-changers
    pt_var = []
    for x in STEP1:
        if x["ext_flg"] <= 1:
            dw1 = x["dw1"] if x["dw1"] is not None else 0.0
            dw2 = x["dw2"] if x["dw2"] is not None else 0.0
            dcol = x["dcol"] if x["dcol"] is not None else 0.0
            if dw1 <= -0.25 or dw2 <= -0.25 or abs(dcol) >= 0.35:
                sc = max(-dw1, -dw2, abs(dcol))
                pt_var.append((sc, x))
    pt_var.sort(key=lambda t: t[0], reverse=True)
    for _, x in pt_var[:25]:
        add(x, "secular_pt")

    # 3. Top 50 brightest isolated extragalactic galaxies & AGN (balanced NDF & SDF, catches 2019-2024 flares!)
    pool_c = [x for x in STEP1 if "C_gal_agn" in x["pools"]]
    for field, quota in [("NDF", 32), ("SDF", 18)]:
        sub = [x for x in pool_c if x["field"] == field and x["designation"] not in chosen]
        reds = sorted([x for x in sub if x["aw_w1w2"] >= 0.65], key=lambda r: r["aw_w1"])
        gals = sorted([x for x in sub if x["aw_w1w2"] < 0.65], key=lambda r: r["aw_w1"])
        for x in reds[: quota // 2]:
            add(x, "bright_agn")
        for x in gals[: quota - len(reds[: quota // 2])]:
            add(x, "bright_gal")

    return list(chosen.values())


def fetch_neowise(rec: dict) -> tuple[str, list[dict] | None, str]:
    ra, dec = rec["ra"], rec["dec"]
    q = (
        "SELECT mjd, w1mpro, w1sigmpro, w2mpro, w2sigmpro, qual_frame, ph_qual, cc_flags, w1sat, w2sat, saa_sep, moon_masked "
        "FROM neowiser_p1bs_psd "
        f"WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra:.6f},{dec:.6f},{1.5/3600.0:.7f}))"
    )
    for attempt in range(2):
        try:
            r = requests.post(
                IRSA,
                data={"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": q},
                timeout=90,
            )
            if r.status_code == 200 and not r.text.lstrip().startswith("<"):
                return rec["designation"], list(csv.DictReader(io.StringIO(r.text))), "ok"
            err = f"HTTP {r.status_code}"
        except Exception as exc:
            err = str(exc)[:80]
        time.sleep(3 * (attempt + 1))
    return rec["designation"], None, err


def clipped_weighted_mean(vals: np.ndarray, errs: np.ndarray, nsig: float = 3.5):
    if len(vals) < 3:
        return np.nan, np.nan, 0
    m = np.ones(len(vals), bool)
    for _ in range(4):
        if m.sum() < 3:
            break
        v, e = vals[m], errs[m]
        med = np.median(v)
        mad = 1.4826 * np.median(np.abs(v - med))
        scale = np.maximum(errs, max(mad, 0.02))
        new = np.abs(vals - med) < nsig * scale
        if np.array_equal(new, m) or new.sum() < 3:
            break
        m = new
    v, e = vals[m], errs[m]
    w = 1.0 / (e * e + 0.015 * 0.015)
    mu = float(np.sum(w * v) / np.sum(w))
    stat_err = float(1.0 / math.sqrt(np.sum(w)))
    emp_err = float(np.std(v, ddof=1) / math.sqrt(len(v))) if len(v) > 1 else stat_err
    return mu, max(stat_err, emp_err, 0.008), int(m.sum())


def build_quarterly_epochs(rows: list[dict], bin_days: float = 90.0) -> list[dict]:
    """Bin clean NEOWISE single exposures into fixed 90-day quarterly epochs (MJD 56640..60540)."""
    pts = []
    for r in rows:
        if flt(r.get("qual_frame"), 0.0) <= 0:
            continue
        if flt(r.get("saa_sep"), 0.0) <= 0:
            continue
        if (r.get("moon_masked") or "00") != "00":
            continue
        mjd = flt(r.get("mjd"))
        if not np.isfinite(mjd):
            continue
        pq = r.get("ph_qual") or ""
        cc = r.get("cc_flags") or "00"
        s1, s2 = flt(r.get("w1sat"), 0.0), flt(r.get("w2sat"), 0.0)
        w1, e1 = flt(r.get("w1mpro")), flt(r.get("w1sigmpro"))
        w2, e2 = flt(r.get("w2mpro")), flt(r.get("w2sigmpro"))
        ok1 = len(pq) >= 1 and pq[0] in ("A", "B") and (len(cc) < 1 or cc[0] == "0") and s1 == 0 and np.isfinite(w1) and np.isfinite(e1) and e1 > 0
        ok2 = len(pq) >= 2 and pq[1] in ("A", "B") and (len(cc) < 2 or cc[1] == "0") and s2 == 0 and np.isfinite(w2) and np.isfinite(e2) and e2 > 0
        if ok1 or ok2:
            pts.append((mjd, w1 if ok1 else np.nan, e1 if ok1 else np.nan, w2 if ok2 else np.nan, e2 if ok2 else np.nan))
    if not pts:
        return []
    arr = np.array(pts, float)
    bins = np.floor((arr[:, 0] - 56640.0) / bin_days).astype(int)

    epochs = []
    for b in np.unique(bins):
        sub = arr[bins == b]
        m1 = np.isfinite(sub[:, 1])
        m2 = np.isfinite(sub[:, 3])
        w1_mu, w1_err, n1 = clipped_weighted_mean(sub[m1, 1], sub[m1, 2]) if m1.sum() >= 3 else (np.nan, np.nan, 0)
        w2_mu, w2_err, n2 = clipped_weighted_mean(sub[m2, 3], sub[m2, 4]) if m2.sum() >= 3 else (np.nan, np.nan, 0)
        if n1 < 3 and n2 < 3:
            continue
        mjd_med = float(np.median(sub[:, 0]))
        yr = 2000.0 + (mjd_med - 51544.5) / 365.25
        col = (w1_mu - w2_mu) if (np.isfinite(w1_mu) and np.isfinite(w2_mu)) else np.nan
        ecol = math.hypot(w1_err, w2_err) if np.isfinite(col) else np.nan
        epochs.append({
            "mjd": round(mjd_med, 2),
            "year": round(yr, 3),
            "n1": n1,
            "w1": round(w1_mu, 4) if np.isfinite(w1_mu) else None,
            "ew1": round(w1_err, 4) if np.isfinite(w1_err) else None,
            "n2": n2,
            "w2": round(w2_mu, 4) if np.isfinite(w2_mu) else None,
            "ew2": round(w2_err, 4) if np.isfinite(w2_err) else None,
            "w1w2": round(col, 4) if np.isfinite(col) else None,
            "ew1w2": round(ecol, 4) if np.isfinite(ecol) else None,
        })
    return epochs


def analyse_lc(rec: dict, epochs: list[dict], n_raw: int) -> dict | None:
    e1 = [e for e in epochs if e["w1"] is not None]
    e2 = [e for e in epochs if e["w2"] is not None]
    ec = [e for e in epochs if e["w1w2"] is not None]
    if len(e1) < 4:
        return None

    def band_stats(ep_list, key, ekey):
        v = np.array([e[key] for e in ep_list])
        s = np.array([e[ekey] for e in ep_list])
        mjd = np.array([e["mjd"] for e in ep_list])
        w = 1.0 / (s * s)
        mu = float(np.sum(w * v) / np.sum(w))
        chi2r = float(np.sum(((v - mu) / s) ** 2) / max(len(v) - 1, 1))
        amp = float(v.max() - v.min())
        imax, imin = int(np.argmax(v)), int(np.argmin(v))
        amp_sig = float(amp / math.hypot(s[imax], s[imin]))
        early = v[mjd < 58850]   # 2014-2019
        late = v[mjd > 59580]    # 2022-2024
        late_diff = float(np.median(late) - np.median(early)) if (len(early) >= 3 and len(late) >= 2) else np.nan
        q_base = float(np.median(np.sort(v)[len(v) // 2:]))
        flare_amp = float(q_base - v.min())
        end_bright = float(q_base - np.median(v[-3:])) if len(v) >= 6 else np.nan
        return {
            "n_ep": len(v), "med": round(float(np.median(v)), 3),
            "min": round(float(v.min()), 3), "max": round(float(v.max()), 3),
            "amp": round(amp, 3), "amp_sig": round(amp_sig, 1), "chi2r": round(chi2r, 2),
            "late_minus_early": round(late_diff, 3) if np.isfinite(late_diff) else None,
            "flare_amp": round(flare_amp, 3),
            "peak_year": round(float(ep_list[imin]["year"]), 2),
            "trough_year": round(float(ep_list[imax]["year"]), 2),
            "last_year": round(float(ep_list[-1]["year"]), 2),
            "last_mag": round(float(v[-1]), 3),
            "end2024_above_base": round(end_bright, 3) if np.isfinite(end_bright) else None,
        }

    s1 = band_stats(e1, "w1", "ew1")
    s2 = band_stats(e2, "w2", "ew2") if len(e2) >= 4 else None

    col_info = None
    if len(ec) >= 4:
        cols = np.array([e["w1w2"] for e in ec])
        w2s = np.array([e["w2"] for e in ec])
        cmin, cmax = float(cols.min()), float(cols.max())
        c_bright = float(cols[int(np.argmin(w2s))])
        c_faint = float(cols[int(np.argmax(w2s))])
        col_info = {
            "min": round(cmin, 3), "max": round(cmax, 3),
            "amp": round(cmax - cmin, 3),
            "at_brightest_w2": round(c_bright, 3),
            "at_faintest_w2": round(c_faint, 3),
            "delta_bright_minus_faint": round(c_bright - c_faint, 3),
            "crossed_stern_0p8": bool(cmin < 0.70 and cmax >= 0.80),
            "last3_med": round(float(np.median(cols[-3:])), 3),
        }

    return {**rec, "n_raw_nw": n_raw, "w1_lc": s1, "w2_lc": s2, "col_lc": col_info}


def main():
    targets = select_targets()
    print(f"Step 2: querying NEOWISE-R (2014-2024, quarterly bins) for {len(targets)} high-yield targets ...", flush=True)
    t0 = time.time()
    lcs = {}
    ranked = []
    ok_n = err_n = 0

    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        futs = {pool.submit(fetch_neowise, rec): rec for rec in targets}
        for k, fut in enumerate(cf.as_completed(futs), 1):
            rec = futs[fut]
            desig, rows, status = fut.result()
            if rows is None:
                err_n += 1
                print(f"  [{k:2d}/{len(targets)}] FAIL {desig}: {status} ({time.time()-t0:.0f}s)", flush=True)
            else:
                ok_n += 1
                ep = build_quarterly_epochs(rows)
                lcs[desig] = ep
                st = analyse_lc(rec, ep, len(rows))
                if st is not None:
                    ranked.append(st)
                    s1 = st["w1_lc"]
                    s2 = st["w2_lc"] or {}
                    c = st["col_lc"] or {}
                    a = max(s1["amp"], s2.get("amp", 0.0))
                    mark = "*** HIT" if (a >= 0.35 and s1["amp_sig"] >= 6) else "   ok  "
                    print(
                        f"  {mark} [{k:2d}/{len(targets)}] {st['field']} {desig} n={len(rows):5d} "
                        f"dW1={s1['amp']:.2f}({s1['amp_sig']:.0f}s) dW2={s2.get('amp',0):.2f} "
                        f"col={c.get('min',0):+.2f}..{c.get('max',0):+.2f} cross={c.get('crossed_stern_0p8')} "
                        f"pk={s1['peak_year']} late1={s1['late_minus_early']} SIM={st['simbad_id']}({st['simbad_otype']},z={st['simbad_z']}) ({time.time()-t0:.0f}s)",
                        flush=True,
                    )
                else:
                    print(f"     low [{k:2d}/{len(targets)}] {rec['field']} {desig} raw={len(rows)} ep={len(ep)} ({time.time()-t0:.0f}s)", flush=True)
            if k % 5 == 0 or k == len(targets):
                json.dump(lcs, open(OUT_DIR / "neowise_lcs.json", "w"))
                json.dump(ranked, open(OUT_DIR / "step2_ranked.json", "w"), indent=1)

    def score(x):
        a1 = x["w1_lc"]["amp"] if x["w1_lc"]["amp_sig"] >= 6 else 0.0
        a2 = x["w2_lc"]["amp"] if (x["w2_lc"] and x["w2_lc"]["amp_sig"] >= 6) else 0.0
        return max(a1, a2)

    ranked.sort(key=score, reverse=True)
    json.dump(lcs, open(OUT_DIR / "neowise_lcs.json", "w"))
    json.dump(ranked, open(OUT_DIR / "step2_ranked.json", "w"), indent=1)

    sig_vars = [x for x in ranked if score(x) >= 0.25]
    extreme = [x for x in ranked if score(x) >= 0.50]
    wedge_cross = [x for x in ranked if x["col_lc"] and x["col_lc"]["crossed_stern_0p8"] and score(x) >= 0.25]
    late_flares = [x for x in ranked if (
        (x["w1_lc"]["late_minus_early"] is not None and x["w1_lc"]["late_minus_early"] <= -0.25 and x["w1_lc"]["amp_sig"] >= 6)
        or (x["w2_lc"] and x["w2_lc"]["late_minus_early"] is not None and x["w2_lc"]["late_minus_early"] <= -0.25 and x["w2_lc"]["amp_sig"] >= 6)
    )]

    print(f"\n=== STEP 2 SUMMARY ({time.time()-t0:.0f}s) ===", flush=True)
    print(f"Queried: {len(targets)} | Valid LCs: {len(ranked)} | Errors: {err_n}", flush=True)
    print(f"Variable (>=0.25 mag, >=6s): {len(sig_vars)} | Extreme (>=0.50 mag, >=6s): {len(extreme)}", flush=True)
    print(f"Stern-wedge crossers (CL-AGN/TDE candidates!): {len(wedge_cross)}", flush=True)
    print(f"Late-NEOWISE (2022-2024) risers: {len(late_flares)}", flush=True)

    print("\n--- TOP 25 MOST VARIABLE EXTRAGALACTIC SOURCES (2014-2024 NEOWISE) ---")
    for x in ranked[:25]:
        s1 = x["w1_lc"]
        s2 = x["w2_lc"] or {}
        c = x["col_lc"] or {}
        print(
            f"  {x['field']} {x['designation']} dW1={s1['amp']:.2f}({s1['amp_sig']:.0f}s,c2={s1['chi2r']:.1f}) "
            f"dW2={s2.get('amp',0):.2f}({s2.get('amp_sig',0):.0f}s) "
            f"W1-W2={c.get('min',0):+.2f}..{c.get('max',0):+.2f} cross={c.get('crossed_stern_0p8')} "
            f"late1={s1['late_minus_early']} pk={s1['peak_year']} tags={x['sel_tags']} "
            f"G={x['gaia_g']} SIM={x['simbad_id']}({x['simbad_otype']},z={x['simbad_z']})"
        )

    print("\n--- ALL STERN-WEDGE CROSSERS (CHANGING-LOOK AGN / MIRONG CANDIDATES) ---")
    for x in wedge_cross:
        s1 = x["w1_lc"]
        s2 = x["w2_lc"] or {}
        c = x["col_lc"]
        print(
            f"  {x['field']} {x['designation']} dW1={s1['amp']:.2f} dW2={s2.get('amp',0):.2f} "
            f"col={c['at_faintest_w2']:+.2f}->{c['at_brightest_w2']:+.2f} (last3={c['last3_med']:+.2f}) "
            f"late2={s2.get('late_minus_early')} pk2={s2.get('peak_year')} "
            f"SIM={x['simbad_id']}({x['simbad_otype']},z={x['simbad_z']})"
        )


if __name__ == "__main__":
    main()
