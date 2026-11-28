#!/usr/bin/env python3
"""
Step 2c: Detailed Euclid DR1 Deep + Optical (PS1/2MASS) + X-ray/Radio cross-match
for the 10 Gold-Standard mid-IR time-domain finalists + 2 controls.
"""
import csv
import io
import json
import math
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
IRSA_TAP = "https://irsa.ipac.caltech.edu/TAP/sync"
VIZIER_CS = "https://vizier.cfa.harvard.edu/viz-bin/conesearch"

TARGETS = [
    ("ndf_j174727", "J174727.17+662623.7", "NDF"),
    ("ndf_j180328", "J180328.89+673810.5", "NDF"),
    ("ndf_j175824", "J175824.24+653107.5", "NDF"),
    ("ndf_j175723", "J175723.92+653609.8", "NDF"),
    ("ndf_j175445", "J175445.72+662349.4", "NDF"),
    ("ndf_j174829", "J174829.31+655424.1", "NDF"),
    ("ndf_j175905", "J175905.14+652057.1", "NDF"),
    ("sdf_j050754", "J050754.67-610443.1", "SDF"),
    ("sdf_j051330", "J051330.75-600237.2", "SDF"),
    ("sdf_j051659", "J051659.38-604157.6", "SDF"),
]


def http_get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "SPHEREx-GapStudy/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def tap_csv(query, timeout=30):
    params = urllib.parse.urlencode({"QUERY": query, "FORMAT": "csv"})
    text = http_get(f"{IRSA_TAP}?{params}", timeout=timeout)
    lines = [l for l in text.splitlines() if l.strip()]
    if len(lines) < 2:
        return []
    reader = csv.DictReader(io.StringIO("\n".join(lines)))
    out = []
    for row in reader:
        out.append({k.strip().lstrip("\ufeff").lower(): v.strip() for k, v in row.items() if k})
    return out


def vizier_cone(cat, ra, dec, sr_arcsec=6.0, timeout=20):
    sr_deg = sr_arcsec / 3600.0
    url = f"{VIZIER_CS}/{urllib.parse.quote(cat, safe='/')}?RA={ra:.6f}&DEC={dec:.6f}&SR={sr_deg:.6f}"
    try:
        xml_txt = http_get(url, timeout=timeout)
        root = ET.fromstring(xml_txt)
        ns = root.tag.split("}")[0] + "}" if root.tag.startswith("{") else ""
        table = root.find(f".//{ns}TABLE")
        if table is None:
            return []
        fields = [f.attrib.get("name", f"c{i}") for i, f in enumerate(table.findall(f"{ns}FIELD"))]
        rows = []
        for tr in table.findall(f".//{ns}TR"):
            vals = [(td.text or "").strip() for td in tr.findall(f"{ns}TD")]
            rows.append(dict(zip(fields, vals)))
        return rows
    except Exception:
        return []


def f2m(val):
    try:
        f = float(val)
        return round(23.9 - 2.5 * math.log10(f), 3) if f > 0 else None
    except Exception:
        return None


def query_euclid(ra, dec):
    sr = 4.0 / 3600.0
    for tbl in ("euclid_dr1_mer_catalogue_deep_survey", "euclid_q1_mer_catalogue"):
        try:
            rows = tap_csv(
                f"SELECT object_id, right_ascension, declination, flux_vis_psf, flux_y_templfit, "
                f"flux_j_templfit, flux_h_templfit, point_like_prob, extended_prob, semimajor_axis, ellipticity "
                f"FROM {tbl} "
                f"WHERE CONTAINS(POINT('ICRS', right_ascension, declination), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, {sr:.6f}))=1"
            )
            if rows:
                m = rows[0]
                oid = m["object_id"]
                out = {
                    "survey": tbl,
                    "object_id": oid,
                    "vis_ab": f2m(m.get("flux_vis_psf")),
                    "y_ab": f2m(m.get("flux_y_templfit")),
                    "j_ab": f2m(m.get("flux_j_templfit")),
                    "h_ab": f2m(m.get("flux_h_templfit")),
                    "point_like_prob": m.get("point_like_prob"),
                    "extended_prob": m.get("extended_prob"),
                    "semimajor_axis": m.get("semimajor_axis"),
                    "ellipticity": m.get("ellipticity"),
                }
                if "dr1" in tbl:
                    try:
                        phz = tap_csv(f"SELECT phz_median, phz_mode_1 FROM euclid_dr1_phz_photo_z WHERE object_id={oid}")
                        if phz:
                            out["phz"] = phz[0]
                    except Exception:
                        pass
                    try:
                        cls = tap_csv(f"SELECT phz_classification, phz_star_prob, phz_gal_prob, phz_qso_prob FROM euclid_dr1_phz_classification WHERE object_id={oid}")
                        if cls:
                            out["phz_class"] = cls[0]
                    except Exception:
                        pass
                    try:
                        sp = tap_csv(f"SELECT spe_z, spe_z_err, spe_z_prob, spe_class FROM euclid_dr1_spectro_z WHERE object_id={oid}")
                        if sp:
                            out["spectro_z"] = sp[0]
                    except Exception:
                        pass
                return out
        except Exception as e:
            last_err = str(e)[:80]
    return {"note": "outside Euclid DR1/Q1 EDF-N footprint or no match"}


def main():
    ranked = {r["designation"]: r for r in json.loads((BASE / "step2_ranked.json").read_text())}
    results = {}
    for slug, desig, field in TARGETS:
        r = ranked[desig]
        ra, dec = r["ra"], r["dec"]
        eu = query_euclid(ra, dec) if field == "NDF" else {"note": "SDF outside Euclid EDF-N"}
        # 2MASS PSC (II/246/out)
        tm = vizier_cone("II/246/out", ra, dec, sr_arcsec=4.0)
        tm_s = {k: tm[0].get(k) for k in ("Jmag", "Hmag", "Kmag") if tm and tm[0].get(k)} if tm else {}
        # Pan-STARRS DR1 (II/349/ps1) for NDF
        ps1 = vizier_cone("II/349/ps1", ra, dec, sr_arcsec=4.0) if field == "NDF" else []
        ps1_s = {k: ps1[0].get(k) for k in ("gmag", "rmag", "imag", "zmag", "ymag") if ps1 and ps1[0].get(k)} if ps1 else {}
        # 4XMM-DR13 (IX/69/xmm4d13s) & RASS (IX/10A/1rxs) & NVSS (VIII/65/nvss) & RACS/SUMSS (VIII/81B/sumss212)
        xmm = vizier_cone("IX/69/xmm4d13s", ra, dec, sr_arcsec=10.0)
        rass = vizier_cone("IX/10A/1rxs", ra, dec, sr_arcsec=25.0)
        radio = vizier_cone("VIII/65/nvss", ra, dec, sr_arcsec=15.0) if field == "NDF" else vizier_cone("VIII/81B/sumss212", ra, dec, sr_arcsec=15.0)
        results[slug] = {
            "designation": desig, "field": field, "ra": ra, "dec": dec,
            "euclid": eu, "twomass": tm_s, "ps1": ps1_s,
            "xmm_n": len(xmm), "xmm_flux": xmm[0].get("Flux8") if xmm else None,
            "rass_n": len(rass), "rass_name": rass[0].get("1RXS") if rass else None,
            "radio_n": len(radio), "radio_flux_mJy": (radio[0].get("S1.4") if field == "NDF" else radio[0].get("St")) if radio else None,
        }
        print(
            f"{slug:12s} | PS1={ps1_s} | 2M={tm_s} | Euclid={eu.get('vis_ab')}/{eu.get('h_ab')} pt={eu.get('point_like_prob')} phz={eu.get('phz',{}).get('phz_median')} spez={eu.get('spectro_z',{}).get('spe_z')} | XMM={len(xmm)} RASS={len(rass)} Radio={results[slug]['radio_flux_mJy']}",
            flush=True,
        )
    (BASE / "step2c_multiwav.json").write_text(json.dumps(results, indent=2))
    print("Saved step2c_multiwav.json")


if __name__ == "__main__":
    main()
