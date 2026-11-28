#!/usr/bin/env python3
"""
Step 2b: Multi-wavelength vetting & novelty audit of top mid-IR variable/transient finalists.
Queries NED, Euclid DR1 Deep (NDF), Harvard VizieR (Milliquas VII/294, PS1 II/349, SkyMapper II/379,
AllWISE II/328), and IRSA Gaia DR3 (12" blend check).
"""
import json
import math
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
IRSA_TAP = "https://irsa.ipac.caltech.edu/TAP/sync"
VIZIER_CS = "https://vizier.cfa.harvard.edu/viz-bin/conesearch"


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
    import csv, io
    return list(csv.DictReader(io.StringIO("\n".join(lines))))


def vizier_cone(cat, ra, dec, sr_deg=5.0/3600.0, timeout=20):
    url = f"{VIZIER_CS}/{urllib.parse.quote(cat, safe='/')}?RA={ra:.6f}&DEC={dec:.6f}&SR={sr_deg:.6f}"
    try:
        xml_txt = http_get(url, timeout=timeout)
        root = ET.fromstring(xml_txt)
        ns = ""
        if root.tag.startswith("{"):
            ns = root.tag.split("}")[0] + "}"
        table = root.find(f".//{ns}TABLE")
        if table is None:
            return []
        fields = [f.attrib.get("name", f"c{i}") for i, f in enumerate(table.findall(f"{ns}FIELD"))]
        rows = []
        for tr in table.findall(f".//{ns}TR"):
            vals = [(td.text or "").strip() for td in tr.findall(f"{ns}TD")]
            rows.append(dict(zip(fields, vals)))
        return rows
    except Exception as e:
        return [{"_error": str(e)[:80]}]


def query_ned(ra, dec, radius_arcmin=0.10):
    params = urllib.parse.urlencode({
        "search_type": "Near Position Search",
        "in_csys": "Equatorial",
        "in_equinox": "J2000.0",
        "lon": f"{ra:.6f}d",
        "lat": f"{dec:.6f}d",
        "radius": f"{radius_arcmin:.2f}",
        "out_csys": "Equatorial",
        "out_equinox": "J2000.0",
        "obj_sort": "Distance to search center",
        "of": "ascii_tab",
    })
    url = f"https://ned.ipac.caltech.edu/cgi-bin/objsearch?{params}"
    try:
        txt = http_get(url, timeout=20)
        lines = txt.splitlines()
        hdr_idx = None
        for i, l in enumerate(lines):
            if l.startswith("No.\tObject Name"):
                hdr_idx = i
                break
        if hdr_idx is None:
            return []
        cols = [c.strip() for c in lines[hdr_idx].split("\t")]
        out = []
        for l in lines[hdr_idx + 1:]:
            if not l.strip() or l.startswith("---"):
                continue
            parts = l.split("\t")
            if len(parts) < 5:
                continue
            row = dict(zip(cols, [p.strip() for p in parts]))
            out.append({
                "name": row.get("Object Name", ""),
                "type": row.get("Type", ""),
                "z": row.get("Redshift", ""),
                "sep_arcsec": round(float(row.get("Separation", "0") or 0) * 60.0, 2),
                "refs": row.get("References", ""),
            })
        return out[:5]
    except Exception as e:
        return [{"_error": str(e)[:80]}]


def query_euclid_ndf(ra, dec):
    """Query Euclid DR1 Deep MER + PHZ + Spectro-z within 3 arcsec."""
    res = {}
    sr = 3.0 / 3600.0
    try:
        mer = tap_csv(
            f"SELECT object_id, right_ascension, declination, flux_vis_psf, flux_y_templfit, "
            f"flux_j_templfit, flux_h_templfit, point_like_prob, extended_prob, spurious_prob, "
            f"semimajor_axis, ellipticity "
            f"FROM euclid_dr1_mer_catalogue_deep_survey "
            f"WHERE CONTAINS(POINT('ICRS', right_ascension, declination), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, {sr:.6f}))=1"
        )
        if mer:
            m = mer[0]
            oid = m["object_id"]
            # Convert uJy to AB mag: m = 23.9 - 2.5*log10(f_uJy)
            def f2m(val):
                try:
                    f = float(val)
                    return round(23.9 - 2.5 * math.log10(f), 3) if f > 0 else None
                except Exception:
                    return None
            res["mer"] = {
                "object_id": oid,
                "vis_ab": f2m(m.get("flux_vis_psf")),
                "y_ab": f2m(m.get("flux_y_templfit")),
                "j_ab": f2m(m.get("flux_j_templfit")),
                "h_ab": f2m(m.get("flux_h_templfit")),
                "point_like_prob": m.get("point_like_prob"),
                "extended_prob": m.get("extended_prob"),
                "semimajor_axis": m.get("semimajor_axis"),
            }
            # PHZ classification + photo-z by object_id
            try:
                phz = tap_csv(
                    f"SELECT object_id, phz_median, phz_mode_1, phz_70_int1, phz_70_int2 "
                    f"FROM euclid_dr1_phz_photo_z WHERE object_id={oid}"
                )
                if phz:
                    res["phz"] = phz[0]
            except Exception as e:
                res["phz_err"] = str(e)[:60]
            try:
                cls = tap_csv(
                    f"SELECT object_id, phz_classification, phz_star_prob, phz_gal_prob, phz_qso_prob "
                    f"FROM euclid_dr1_phz_classification WHERE object_id={oid}"
                )
                if cls:
                    res["phz_class"] = cls[0]
            except Exception as e:
                res["cls_err"] = str(e)[:60]
            try:
                sp = tap_csv(
                    f"SELECT object_id, spe_z, spe_z_err, spe_z_prob, spe_class, spe_rank "
                    f"FROM euclid_dr1_spectro_z WHERE object_id={oid}"
                )
                if sp:
                    res["spectro_z"] = sp[0]
            except Exception as e:
                res["spe_err"] = str(e)[:60]
    except Exception as e:
        res["mer_err"] = str(e)[:80]
    return res


def query_gaia_neighbors(ra, dec, radius_arcsec=12.0):
    sr = radius_arcsec / 3600.0
    try:
        rows = tap_csv(
            f"SELECT source_id, ra, dec, phot_g_mean_mag, parallax, parallax_error, pm, pmra, pmdec, ruwe "
            f"FROM gaia_dr3_source "
            f"WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, {sr:.6f}))=1"
        )
        out = []
        cosd = math.cos(math.radians(dec))
        for r in rows:
            gra, gdec = float(r["ra"]), float(r["dec"])
            sep = math.hypot((gra - ra) * cosd, gdec - dec) * 3600.0
            out.append({
                "source_id": r["source_id"],
                "sep_arcsec": round(sep, 2),
                "G": round(float(r["phot_g_mean_mag"]), 2) if r.get("phot_g_mean_mag") else None,
                "plx": r.get("parallax"),
                "pm": r.get("pm"),
            })
        out.sort(key=lambda x: x["sep_arcsec"])
        return out
    except Exception as e:
        return [{"_error": str(e)[:80]}]


def main():
    ranked = json.loads((BASE / "step2_ranked.json").read_text())
    # Take top 22 targets by composite variability score (plus any with dW1>=0.25 or dW2>=0.35 or cross_stern)
    picked = []
    seen = set()
    for r in ranked:
        w1, w2, cl = r["w1_lc"], r["w2_lc"], r["col_lc"]
        keep = (
            len(picked) < 18
            or w1["amp"] >= 0.30
            or w2["amp"] >= 0.38
            or (cl["crossed_stern_0p8"] and w1["amp_sig"] >= 8)
            or (r["field"] == "SDF" and (w1["amp"] >= 0.22 or w2["amp"] >= 0.30))
        )
        if keep and r["designation"] not in seen:
            seen.add(r["designation"])
            picked.append(r)
        if len(picked) >= 24:
            break

    print(f"Vetting {len(picked)} finalists against NED, Euclid DR1 Deep, Milliquas, PS1/SkyMapper, Gaia DR3...", flush=True)
    vetted = []
    for i, r in enumerate(picked, 1):
        ra, dec = r["ra"], r["dec"]
        t0 = time.time()
        ned = query_ned(ra, dec, radius_arcmin=0.10)
        milliquas = vizier_cone("VII/294/catalog", ra, dec, sr_deg=5.0/3600.0)
        if r["field"] == "NDF":
            opt = vizier_cone("II/349/ps1", ra, dec, sr_deg=4.0/3600.0)
            euclid = query_euclid_ndf(ra, dec)
        else:
            opt = vizier_cone("II/379/smssdr4", ra, dec, sr_deg=4.0/3600.0)
            euclid = {}
        gaia_nb = query_gaia_neighbors(ra, dec, radius_arcsec=12.0)

        # Clean summary fields
        mq_clean = []
        for m in milliquas:
            if "_error" not in m:
                mq_clean.append({
                    "Name": m.get("Name"), "Type": m.get("Type"),
                    "z": m.get("z"), "Qpct": m.get("Qpct"),
                    "Rmag": m.get("Rmag"), "Bmag": m.get("Bmag"),
                })
        opt_clean = []
        for o in opt[:2]:
            if "_error" not in o:
                if r["field"] == "NDF":
                    opt_clean.append({k: o.get(k) for k in ("objID", "gmag", "rmag", "imag", "zmag", "ymag") if o.get(k)})
                else:
                    opt_clean.append({k: o.get(k) for k in ("ObjectId", "gPSF", "rPSF", "iPSF", "zPSF") if o.get(k)})

        # Check nearby contaminating stars (sep > 2" and G < 18.5)
        contam = [g for g in gaia_nb if "_error" not in g and g["sep_arcsec"] > 2.0 and (g["G"] is not None and g["G"] < 18.5)]
        self_gaia = [g for g in gaia_nb if "_error" not in g and g["sep_arcsec"] <= 2.0]

        entry = {
            **r,
            "ned": ned,
            "milliquas": mq_clean,
            "optical": opt_clean,
            "euclid_dr1": euclid,
            "gaia_self": self_gaia,
            "gaia_contaminants_12arcsec": contam,
            "uncatalogued_simbad_and_milliquas": (r["simbad_id"] is None and len(mq_clean) == 0),
        }
        vetted.append(entry)

        ned_str = ned[0]["name"] + f"({ned[0]['type']},z={ned[0]['z']})" if ned and "_error" not in ned[0] else "None"
        mq_str = f"{mq_clean[0]['Name']}({mq_clean[0]['Type']},z={mq_clean[0]['z']})" if mq_clean else "None"
        eu_str = ""
        if euclid.get("mer"):
            em = euclid["mer"]
            ep = euclid.get("phz", {}).get("phz_median", "")
            ec = euclid.get("phz_class", {}).get("phz_classification", "")
            es = euclid.get("spectro_z", {}).get("spe_z", "")
            eu_str = f" | Euclid VIS={em['vis_ab']} H={em['h_ab']} pt={em['point_like_prob']} phz={ep} cls={ec} spez={es}"
        print(
            f"[{i:2d}/{len(picked)}] {r['field']} {r['designation']} dW1={r['w1_lc']['amp']:.2f}({r['w1_lc']['amp_sig']:.0f}s) "
            f"dW2={r['w2_lc']['amp']:.2f} | SIM={r['simbad_id']} | MQ={mq_str} | NED={ned_str}{eu_str} "
            f"| contam={len(contam)} ({time.time()-t0:.1f}s)",
            flush=True,
        )

    (BASE / "step2b_vetted.json").write_text(json.dumps(vetted, indent=2))
    print(f"\nSaved {len(vetted)} vetted finalists to {BASE / 'step2b_vetted.json'}", flush=True)


if __name__ == "__main__":
    main()
