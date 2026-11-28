"""Step 1: Wide-area (10.2 deg^2) mid-IR time-domain discovery screen across SPHEREx NDF & SDF.

Fields (official Bock et al. 2026 Sec. 4.2.4 deep-field centres):
  - NDF: RA=270.00000, Dec=+66.56072, R=1.50 deg (7.07 deg^2, overlaps Euclid EDF-N)
  - SDF: RA= 78.46601, Dec=-60.40548, R=1.00 deg (3.14 deg^2)

Queries:
  1. AllWISE (2010 epoch, allwise_p3as_psd): w1mpro < 15.8 or w2mpro < 15.2, cc_flags='0000'
  2. CatWISE2020 (2010-2018 epoch, catwise_2020): w1mpro < 16.5 or w2mpro < 15.8
  3. Gaia DR3 (gaia_dr3_source): parallax & proper motion for star rejection
  4. SIMBAD (Harvard TAP): extragalactic classifications & redshifts

Produces three complementary extragalactic candidate pools for Step 2 (NEOWISE 2014-2024 LCs):
  - Pool A (Secular 2010->2018 changers): |dW1|>=0.25 or |dW2|>=0.25 or |d(W1-W2)|>=0.20 (>=5 sigma)
  - Pool B (AllWISE var_flg >= 7 in W1/W2, non-stellar, isolated)
  - Pool C (Bright isolated galaxies & AGN, W1<14.2 or SIMBAD AGN/QSO/Sy/G W1<14.5) to catch
            2019-2024 late-NEOWISE flares / dust-obscured TDEs / turn-on AGN after CatWISE2020!

Outputs: scratch/gap_study/step1_candidates.json & step1_summary.json
"""
import csv
import io
import json
import math
import time
from pathlib import Path

import numpy as np
import requests
from astropy.coordinates import SkyCoord
import astropy.units as u

IRSA = "https://irsa.ipac.caltech.edu/TAP/sync"
SIMBAD = "https://simbad.harvard.edu/simbad/sim-tap/sync"
OUT_DIR = Path("scratch/gap_study")
OUT_DIR.mkdir(parents=True, exist_ok=True)

FIELDS = {
    "NDF": (270.00000, 66.56072, 1.50),
    "SDF": (78.46601, -60.40548, 1.00),
}


def log(msg: str):
    print(msg, flush=True)


def tap_csv(url: str, sql: str, timeout: int = 240, retries: int = 3) -> list[dict]:
    for attempt in range(retries):
        try:
            r = requests.post(
                url,
                data={"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": sql},
                timeout=timeout,
            )
            if r.status_code == 200 and not r.text.lstrip().startswith("<"):
                return list(csv.DictReader(io.StringIO(r.text)))
            log(f"  TAP warning ({r.status_code}): {r.text[:200]}")
        except Exception as exc:
            log(f"  TAP error: {exc}")
        time.sleep(4 * (attempt + 1))
    raise RuntimeError(f"TAP query failed: {sql[:120]}")


def flt(x, default=np.nan):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def is_galactic_star(gaia_row: dict | None) -> tuple[bool, str]:
    """Conservative Galactic star check via Gaia DR3 parallax & proper motion."""
    if gaia_row is None:
        return False, "no_gaia"
    plx = flt(gaia_row.get("parallax"))
    eplx = flt(gaia_row.get("parallax_error"))
    pmra = flt(gaia_row.get("pmra"))
    epmra = flt(gaia_row.get("pmra_error"))
    pmdec = flt(gaia_row.get("pmdec"))
    epmdec = flt(gaia_row.get("pmdec_error"))
    if np.isfinite(plx) and np.isfinite(eplx) and eplx > 0 and (plx / eplx) > 3.5:
        return True, f"plx={plx:.2f}({plx/eplx:.1f}s)"
    if np.isfinite(pmra) and np.isfinite(pmdec) and np.isfinite(epmra) and np.isfinite(epmdec):
        pm = math.hypot(pmra, pmdec)
        epm = math.hypot(epmra, epmdec) / math.sqrt(2)
        if epm > 0 and (pm / epm) > 4.0 and pm > 2.5:
            return True, f"pm={pm:.1f}({pm/epm:.1f}s)"
    return False, "extragal_gaia_ok"


def screen_field(field: str, ra0: float, dec0: float, rad: float):
    log(f"\n================ {field} (RA={ra0}, Dec={dec0}, R={rad} deg, area={math.pi*rad*rad:.2f} deg^2) ================")

    # 1. AllWISE clean sample + all bright stars for halo check
    t0 = time.time()
    aw = tap_csv(
        IRSA,
        f"SELECT designation, ra, dec, w1mpro, w1sigmpro, w2mpro, w2sigmpro, w3mpro, w3sigmpro, w3snr, "
        f"w4mpro, w4snr, ph_qual, cc_flags, ext_flg, var_flg, nb, na "
        f"FROM allwise_p3as_psd "
        f"WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra0},{dec0},{rad})) "
        f"  AND (w1mpro < 15.8 OR w2mpro < 15.2)",
    )
    log(f"  AllWISE total (W1<15.8 or W2<15.2): {len(aw)} rows ({time.time()-t0:.1f}s)")

    # 2. CatWISE2020 in same cone
    t0 = time.time()
    cw = tap_csv(
        IRSA,
        f"SELECT source_name, ra, dec, w1mpro, w1sigmpro, w2mpro, w2sigmpro, w1snr, w2snr, "
        f"pmra, pmdec, sigpmra, sigpmdec, ab_flags "
        f"FROM catwise_2020 "
        f"WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra0},{dec0},{rad})) "
        f"  AND (w1mpro < 16.5 OR w2mpro < 15.8)",
    )
    log(f"  CatWISE2020 (W1<16.5 or W2<15.8): {len(cw)} rows ({time.time()-t0:.1f}s)")

    # 3. Gaia DR3 in same cone
    t0 = time.time()
    gaia = tap_csv(
        IRSA,
        f"SELECT source_id, ra, dec, phot_g_mean_mag, parallax, parallax_error, pmra, pmra_error, pmdec, pmdec_error, ruwe "
        f"FROM gaia_dr3_source "
        f"WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra0},{dec0},{rad}))",
    )
    log(f"  Gaia DR3: {len(gaia)} rows ({time.time()-t0:.1f}s)")

    # 4. SIMBAD in same cone (all objects so we know stars, variables, galaxies, AGN, TDEs!)
    t0 = time.time()
    sim = tap_csv(
        SIMBAD,
        f"SELECT main_id, otype, ra, dec, rvz_redshift "
        f"FROM basic WHERE CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra0},{dec0},{rad}))=1",
    )
    log(f"  SIMBAD: {len(sim)} rows ({time.time()-t0:.1f}s)")

    # Build SkyCoords
    aw_ra = np.array([flt(r["ra"]) for r in aw])
    aw_dec = np.array([flt(r["dec"]) for r in aw])
    aw_w1 = np.array([flt(r["w1mpro"]) for r in aw])
    aw_sc = SkyCoord(aw_ra * u.deg, aw_dec * u.deg)

    # Bright star halo coordinates (W1 < 9.5)
    bright_mask = aw_w1 < 9.5
    bright_sc = aw_sc[bright_mask]

    cw_sc = SkyCoord(np.array([flt(r["ra"]) for r in cw]) * u.deg, np.array([flt(r["dec"]) for r in cw]) * u.deg)
    g_sc = SkyCoord(np.array([flt(r["ra"]) for r in gaia]) * u.deg, np.array([flt(r["dec"]) for r in gaia]) * u.deg)
    s_sc = SkyCoord(np.array([flt(r["ra"]) for r in sim]) * u.deg, np.array([flt(r["dec"]) for r in sim]) * u.deg)

    # Match AllWISE -> CatWISE, Gaia, SIMBAD, bright stars, and 2nd-nearest AllWISE neighbour
    cw_idx, cw_sep, _ = aw_sc.match_to_catalog_sky(cw_sc)
    g_idx, g_sep, _ = aw_sc.match_to_catalog_sky(g_sc)
    s_idx, s_sep, _ = aw_sc.match_to_catalog_sky(s_sc)
    _, bs_sep, _ = aw_sc.match_to_catalog_sky(bright_sc)
    _, nb_sep, _ = aw_sc.match_to_catalog_sky(aw_sc, nthneighbor=2)

    cw_sep_as = cw_sep.arcsec
    g_sep_as = g_sep.arcsec
    s_sep_as = s_sep.arcsec
    bs_sep_as = bs_sep.arcsec
    nb_sep_as = nb_sep.arcsec

    STELLAR_OTYPES = {
        "*", "**", "PM*", "SB*", "EB*", "V*", "LP*", "Mi*", "RR*", "BY*", "RS*", "Ce*",
        "dS*", "gD*", "WD*", "BD*", "Y*O", "Y*?", "RG*", "AG*", "C*", "S*", "Or*", "Ro*",
        "PulsV*", "LPV*", "Mira", "RRLyr", "EclBin", "HighPM*", "Star", "DoubleStar", "RGB*",
    }
    EXTRAGAL_OTYPES = {
        "G", "GiG", "GiC", "BiC", "IG", "PaG", "AGN", "Sy1", "Sy2", "SyG", "QSO", "BLL",
        "BLA", "LIN", "LSB", "rG", "EmG", "H2G", "SBG", "bCG", "AGN?", "QSO?", "BClG",
    }

    pool_a, pool_b, pool_c = [], [], []
    n_clean_nonstar = 0

    for i, r in enumerate(aw):
        # Basic quality & cleanliness
        if r["cc_flags"][:2] != "00":
            continue
        pq = r["ph_qual"] or ""
        if len(pq) < 2 or pq[0] not in ("A", "B") or pq[1] not in ("A", "B"):
            continue
        if bs_sep_as[i] < 120.0:  # away from bright star halos
            continue
        if nb_sep_as[i] < 8.0:  # isolated in AllWISE (no blend within 8")
            continue

        w1 = flt(r["w1mpro"])
        ew1 = flt(r["w1sigmpro"])
        w2 = flt(r["w2mpro"])
        ew2 = flt(r["w2sigmpro"])
        if not (np.isfinite(w1) and np.isfinite(w2) and np.isfinite(ew1) and np.isfinite(ew2)):
            continue
        if w1 < 10.0:  # saturated bright star
            continue

        # Gaia star rejection (check within 2.5")
        g_row = gaia[g_idx[i]] if g_sep_as[i] < 2.5 else None
        is_star, g_reason = is_galactic_star(g_row)
        if is_star:
            continue

        # SIMBAD match (within 3.0")
        s_row = sim[s_idx[i]] if s_sep_as[i] < 3.0 else None
        s_otype = (s_row["otype"].strip() if s_row else "")
        if s_otype in STELLAR_OTYPES:
            continue

        # CatWISE match (within 2.0")
        c_row = cw[cw_idx[i]] if cw_sep_as[i] < 2.0 else None
        if c_row is not None:
            # Also reject high CatWISE proper motion (>150 mas/yr at >5 sigma)
            pmra_c, pmdec_c = flt(c_row["pmra"], 0.0), flt(c_row["pmdec"], 0.0)
            spmra_c, spmdec_c = flt(c_row["sigpmra"], 99.0), flt(c_row["sigpmdec"], 99.0)
            if spmra_c > 0 and spmdec_c > 0:
                pm_c = math.hypot(pmra_c, pmdec_c)
                epm_c = math.hypot(spmra_c, spmdec_c) / math.sqrt(2)
                if pm_c > 0.15 and (pm_c / epm_c) > 5.0:
                    continue

        n_clean_nonstar += 1
        ext_flg = int(flt(r["ext_flg"], 0))
        vf = (r["var_flg"] or "0000")
        v1 = int(vf[0]) if vf[0].isdigit() else 0
        v2 = int(vf[1]) if len(vf) > 1 and vf[1].isdigit() else 0

        # Compute AllWISE -> CatWISE change
        dw1 = dw2 = dcol = sig_dw1 = sig_dw2 = np.nan
        if c_row is not None:
            cw1, ecw1 = flt(c_row["w1mpro"]), flt(c_row["w1sigmpro"])
            cw2, ecw2 = flt(c_row["w2mpro"]), flt(c_row["w2sigmpro"])
            if np.isfinite(cw1) and np.isfinite(cw2) and np.isfinite(ecw1) and np.isfinite(ecw2):
                dw1 = cw1 - w1  # negative = brightened in 2014-2018 vs 2010
                dw2 = cw2 - w2
                dcol = (cw1 - cw2) - (w1 - w2)
                sig_dw1 = abs(dw1) / math.hypot(ew1, ecw1, 0.02)
                sig_dw2 = abs(dw2) / math.hypot(ew2, ecw2, 0.02)

        rec = {
            "field": field,
            "designation": r["designation"],
            "ra": round(float(aw_ra[i]), 6),
            "dec": round(float(aw_dec[i]), 6),
            "aw_w1": round(w1, 3),
            "aw_w2": round(w2, 3),
            "aw_w1w2": round(w1 - w2, 3),
            "aw_w3": round(flt(r["w3mpro"]), 3) if np.isfinite(flt(r["w3mpro"])) else None,
            "aw_w3snr": round(flt(r["w3snr"]), 1) if np.isfinite(flt(r["w3snr"])) else None,
            "ext_flg": ext_flg,
            "var_flg": vf,
            "nb_sep_as": round(float(nb_sep_as[i]), 1),
            "bs_sep_as": round(float(bs_sep_as[i]), 1),
            "cw_name": c_row["source_name"] if c_row else None,
            "dw1": round(float(dw1), 3) if np.isfinite(dw1) else None,
            "dw2": round(float(dw2), 3) if np.isfinite(dw2) else None,
            "dcol": round(float(dcol), 3) if np.isfinite(dcol) else None,
            "sig_dw1": round(float(sig_dw1), 1) if np.isfinite(sig_dw1) else None,
            "sig_dw2": round(float(sig_dw2), 1) if np.isfinite(sig_dw2) else None,
            "gaia_g": round(flt(g_row["phot_g_mean_mag"]), 2) if g_row and np.isfinite(flt(g_row["phot_g_mean_mag"])) else None,
            "gaia_sep_as": round(float(g_sep_as[i]), 2) if g_row else None,
            "gaia_note": g_reason,
            "simbad_id": s_row["main_id"] if s_row else None,
            "simbad_otype": s_otype or None,
            "simbad_z": round(flt(s_row["rvz_redshift"]), 5) if s_row and np.isfinite(flt(s_row.get("rvz_redshift"))) else None,
            "pools": [],
        }

        # Pool A: Secular AllWISE -> CatWISE changer
        if (
            (np.isfinite(dw1) and abs(dw1) >= 0.25 and sig_dw1 >= 5.0)
            or (np.isfinite(dw2) and abs(dw2) >= 0.25 and sig_dw2 >= 5.0)
            or (np.isfinite(dcol) and abs(dcol) >= 0.22 and max(sig_dw1, sig_dw2) >= 4.0)
        ):
            rec["pools"].append("A_secular")
            pool_a.append(rec)

        # Pool B: AllWISE var_flg >= 7 in W1 or W2
        if v1 >= 7 or v2 >= 7:
            rec["pools"].append("B_varflg")
            pool_b.append(rec)

        # Pool C: Bright isolated extragalactic galaxies & AGN (for 2019-2024 late-NEOWISE flare search!)
        is_bright_gal_or_agn = (
            (ext_flg >= 2 and w1 < 14.0)
            or (s_otype in EXTRAGAL_OTYPES and w1 < 14.3)
            or (w1 < 14.8 and (w1 - w2) >= 0.65)
        )
        if is_bright_gal_or_agn:
            rec["pools"].append("C_gal_agn")
            pool_c.append(rec)

    # Deduplicate by designation
    by_id = {}
    for rec in pool_a + pool_b + pool_c:
        d = rec["designation"]
        if d not in by_id:
            by_id[d] = rec
        else:
            for p in rec["pools"]:
                if p not in by_id[d]["pools"]:
                    by_id[d]["pools"].append(p)

    log(f"  Clean isolated non-stellar AllWISE sources: {n_clean_nonstar}")
    log(f"  Pool A (2010->2018 secular changers): {len(pool_a)}")
    log(f"  Pool B (AllWISE var_flg >= 7):        {len(pool_b)}")
    log(f"  Pool C (bright galaxies & AGN):       {len(pool_c)}")
    log(f"  UNIQUE combined candidates for Step 2 NEOWISE LCs: {len(by_id)}")

    # Print top 10 Pool A by |dw1| or |dw2|
    top_a = sorted(pool_a, key=lambda x: max(abs(x["dw1"] or 0), abs(x["dw2"] or 0)), reverse=True)[:12]
    log("  Top Pool A secular changers:")
    for x in top_a:
        log(f"    {x['designation']} W1={x['aw_w1']:.2f} W1-W2={x['aw_w1w2']:+.2f} dW1={x['dw1']} dW2={x['dw2']} dCol={x['dcol']} "
            f"var={x['var_flg']} G={x['gaia_g']} SIMBAD={x['simbad_id']}({x['simbad_otype']},z={x['simbad_z']})")

    return list(by_id.values()), {
        "field": field, "ra": ra0, "dec": dec0, "radius_deg": rad,
        "allwise_total": len(aw), "catwise_total": len(cw), "gaia_total": len(gaia), "simbad_total": len(sim),
        "clean_nonstar": n_clean_nonstar, "pool_a": len(pool_a), "pool_b": len(pool_b), "pool_c": len(pool_c),
        "unique_candidates": len(by_id),
    }


def main():
    all_cands = []
    summaries = {}
    for field, (ra0, dec0, rad) in FIELDS.items():
        cands, summ = screen_field(field, ra0, dec0, rad)
        all_cands.extend(cands)
        summaries[field] = summ
    json.dump(all_cands, open(OUT_DIR / "step1_candidates.json", "w"), indent=1)
    json.dump(summaries, open(OUT_DIR / "step1_summary.json", "w"), indent=1)
    log(f"\nDONE Step 1: {len(all_cands)} total unique candidates saved to scratch/gap_study/step1_candidates.json")


if __name__ == "__main__":
    main()
