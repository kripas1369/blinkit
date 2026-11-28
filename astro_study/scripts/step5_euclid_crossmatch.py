#!/usr/bin/env python3
"""
Step 5: Exact Euclid DR1 (Deep & Wide) cross-match for all 10 Gold-Standard targets
+ top 24 vetted finalists using verified IRSA TAP table & column names (ra, dec).
"""
import csv
import io
import json
import math
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
IRSA_TAP = "https://irsa.ipac.caltech.edu/TAP/sync"


def tap_csv(query, timeout=45):
    url = f"{IRSA_TAP}?{urllib.parse.urlencode({'QUERY': query, 'FORMAT': 'csv'})}"
    req = urllib.request.Request(url, headers={"User-Agent": "SPHEREx-GapStudy/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        txt = r.read().decode("utf-8", errors="replace")
    if "<VOTABLE" in txt or "ERROR" in txt[:300]:
        raise RuntimeError(txt[:300])
    lines = [l for l in txt.splitlines() if l.strip()]
    if len(lines) < 2:
        return []
    out = []
    for row in csv.DictReader(io.StringIO("\n".join(lines))):
        out.append({k.strip().lstrip("\ufeff").lower(): v.strip() for k, v in row.items() if k})
    return out


def f2m(val):
    try:
        f = float(val)
        return round(23.9 - 2.5 * math.log10(f), 3) if f > 0 else None
    except Exception:
        return None


def inspect_cols():
    for tbl in (
        "euclid_dr1_phz_photo_z_deep_survey",
        "euclid_dr1_phz_classification_deep_survey",
        "euclid_dr1_spectro_z_spe_classification_deep",
        "euclid_dr1_spectro_z_spe_galaxy_candidates_deep",
    ):
        rows = tap_csv(f"SELECT column_name FROM TAP_SCHEMA.columns WHERE table_name='{tbl}'")
        print(f"COLS {tbl}: {[r['column_name'] for r in rows][:25]}", flush=True)


def query_one(ra, dec, field):
    sr = 4.0 / 3600.0
    tables = (
        ["euclid_dr1_mer_catalogue_deep_survey", "euclid_dr1_mer_catalogue_wide_survey"]
        if field == "NDF"
        else ["euclid_dr1_mer_catalogue_wide_survey", "euclid_dr1_mer_catalogue_deep_survey"]
    )
    for tbl in tables:
        try:
            mer = tap_csv(
                f"SELECT object_id, ra, dec, flux_vis_psf, flux_y_templfit, flux_j_templfit, "
                f"flux_h_templfit, point_like_prob, extended_prob, spurious_prob, semimajor_axis, ellipticity "
                f"FROM {tbl} "
                f"WHERE 1=CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, {sr:.6f}))"
            )
        except Exception as e:
            return {"error": f"{tbl}: {str(e)[:120]}"}
        if not mer:
            continue
        # Pick closest match
        cosd = math.cos(math.radians(dec))
        mer.sort(key=lambda m: math.hypot((float(m["ra"]) - ra) * cosd, float(m["dec"]) - dec))
        m = mer[0]
        oid = m["object_id"]
        sep_as = round(math.hypot((float(m["ra"]) - ra) * cosd, float(m["dec"]) - dec) * 3600.0, 2)
        is_deep = "deep" in tbl
        res = {
            "survey": tbl,
            "object_id": oid,
            "sep_arcsec": sep_as,
            "vis_ab": f2m(m.get("flux_vis_psf")),
            "y_ab": f2m(m.get("flux_y_templfit")),
            "j_ab": f2m(m.get("flux_j_templfit")),
            "h_ab": f2m(m.get("flux_h_templfit")),
            "point_like_prob": m.get("point_like_prob"),
            "extended_prob": m.get("extended_prob"),
            "semimajor_axis": m.get("semimajor_axis"),
            "ellipticity": m.get("ellipticity"),
        }
        phz_tbl = "euclid_dr1_phz_photo_z_deep_survey" if is_deep else "euclid_dr1_phz_photo_z_wide"
        cls_tbl = "euclid_dr1_phz_classification_deep_survey" if is_deep else "euclid_dr1_phz_classification_wide"
        spe_cls_tbl = "euclid_dr1_spectro_z_spe_classification_deep" if is_deep else "euclid_dr1_spectro_z_spe_classification_wide_survey"
        spe_gal_tbl = "euclid_dr1_spectro_z_spe_galaxy_candidates_deep" if is_deep else "euclid_dr1_spectro_z_spe_galaxy_candidates_wide_survey"

        for key, q in [
            ("phz", f"SELECT TOP 1 * FROM {phz_tbl} WHERE object_id={oid}"),
            ("phz_class", f"SELECT TOP 1 * FROM {cls_tbl} WHERE object_id={oid}"),
            ("spe_class", f"SELECT TOP 1 * FROM {spe_cls_tbl} WHERE object_id={oid}"),
            ("spe_gal", f"SELECT TOP 1 * FROM {spe_gal_tbl} WHERE object_id={oid} ORDER BY spe_rank ASC"),
        ]:
            try:
                rows = tap_csv(q)
                if rows:
                    res[key] = rows[0]
            except Exception as e:
                res[f"{key}_err"] = str(e)[:100]
        return res
    return {"match": False}


def main():
    inspect_cols()
    syn = json.loads((BASE / "step4_master_synthesis.json").read_text())
    out = {}
    print("\n=== EUCLID DR1 CROSS-MATCH FOR 10 GOLD-STANDARD TARGETS ===", flush=True)
    for s in syn:
        res = query_one(s["ra"], s["dec"], s["field"])
        out[s["slug"]] = {"designation": s["designation"], "short_name": s["short_name"], **res}
        if res.get("object_id"):
            phz = res.get("phz", {})
            cls = res.get("phz_class", {})
            sg = res.get("spe_gal", {})
            sc = res.get("spe_class", {})
            print(
                f"MATCH {s['slug']:12s} ({s['short_name']:17s}) | {res['survey'][-11:]} sep={res['sep_arcsec']}\" "
                f"VIS={res['vis_ab']} Y={res['y_ab']} J={res['j_ab']} H={res['h_ab']} "
                f"pt={res['point_like_prob']} ext={res['extended_prob']} | "
                f"phz={phz.get('phz_median', phz.get('phz_mode_1'))} cls={cls.get('phz_classification')} "
                f"qsoP={cls.get('phz_qso_prob')} galP={cls.get('phz_gal_prob')} | "
                f"spe_cls={sc.get('spe_class')} spe_z={sg.get('spe_z')} (prob={sg.get('spe_z_prob')})",
                flush=True,
            )
        else:
            print(f"MISS  {s['slug']:12s} ({s['short_name']:17s}) | {res}", flush=True)

    # Also check our remaining 14 vetted finalists (esp. uncatalogued ones!)
    vet = json.loads((BASE / "step2b_vetted.json").read_text())
    done_desigs = {s["designation"] for s in syn}
    print("\n=== EUCLID DR1 CHECK ON OTHER TOP VETTED CANDIDATES ===", flush=True)
    for v in vet:
        if v["designation"] in done_desigs:
            continue
        res = query_one(v["ra"], v["dec"], v["field"])
        out[v["designation"]] = {"designation": v["designation"], "field": v["field"], "simbad": v["simbad_id"], **res}
        if res.get("object_id"):
            phz = res.get("phz", {})
            cls = res.get("phz_class", {})
            sg = res.get("spe_gal", {})
            print(
                f"MATCH {v['field']} {v['designation']} (SIM={v['simbad_id']}) | sep={res['sep_arcsec']}\" "
                f"VIS={res['vis_ab']} H={res['h_ab']} pt={res['point_like_prob']} "
                f"phz={phz.get('phz_median')} cls={cls.get('phz_classification')} spe_z={sg.get('spe_z')}",
                flush=True,
            )
        else:
            print(f"MISS  {v['field']} {v['designation']} | {res}", flush=True)

    (BASE / "step5_euclid_dr1.json").write_text(json.dumps(out, indent=2))
    print(f"\nSaved {BASE / 'step5_euclid_dr1.json'}", flush=True)


if __name__ == "__main__":
    main()
