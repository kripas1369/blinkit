#!/usr/bin/env python3
"""
Step 3 Batch Runner: Extract 535-day (Apr 2025 -> Oct 2026) 90-day SPHEREx light curves
and split-epoch (Early 2025 vs Late 2026) 102-channel 0.75-5.0 um spectra for the
10 Gold-Standard mid-IR time-domain finalists (7 NDF + 3 SDF).
"""
import concurrent.futures
import json
import sys
import time
from pathlib import Path

BASE = Path("/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
sys.path.insert(0, str(BASE))
from step3_spherex_timedomain import extract_timedomain_target

FINALISTS = [
    # (slug, designation, category, z_lit)
    ("ndf_j174727", "J174727.17+662623.7", "CL-AGN Turn-Off (RX J1747.4+6626)", 0.1416),
    ("ndf_j180328", "J180328.89+673810.5", "Turn-On QSO (QSO B1803+6737 / KAZ 102)", 0.1360),
    ("ndf_j175824", "J175824.24+653107.5", "Flare-then-Plunge Sy1 (RX J17584+6531)", 0.3261),
    ("ndf_j175723", "J175723.92+653609.8", "Stern-Crossing BL Lac (7C 1757+6536)", 1.6446),
    ("ndf_j175445", "J175445.72+662349.4", "Normal-Galaxy Dust Echo (2MASX J17544579)", 0.0873),
    ("ndf_j174829", "J174829.31+655424.1", "Uncatalogued Galaxy Variable (SIM=None, MQ=None)", 0.1174),
    ("ndf_j175905", "J175905.14+652057.1", "Completely Uncatalogued Rising AGN (SIM/MQ/NED=None)", None),
    ("sdf_j050754", "J050754.67-610443.1", "Extreme 2.65-mag Blazar (PMN J0507-6104)", 1.0890),
    ("sdf_j051330", "J051330.75-600237.2", "Rising SDF AGN (Gaia 4761304678814282880)", 0.3400),
    ("sdf_j051659", "J051659.38-604157.6", "Uncatalogued SDF Dusty Transient (SIM=None, MQ=None)", None),
]


def run_one(item):
    slug, desig, cat, z_lit, ra, dec, field = item
    out_p = BASE / "spherex" / f"{slug}.json"
    if out_p.exists():
        print(f"[SKIP] {slug} already exists", flush=True)
        return slug, "cached"
    t0 = time.time()
    print(f"[START] {slug} ({field} {desig} | {cat}) ra={ra:.5f} dec={dec:.5f}", flush=True)
    try:
        res = extract_timedomain_target(
            slug=slug,
            label=f"{field} {desig} — {cat}",
            ra=ra,
            dec=dec,
            full_spectrum=True,
            per_half=1,
            lc_per_bin=4,
        )
        dt = time.time() - t0
        d4 = res.get("lc_summary", {}).get("D4_W1", {})
        d6 = res.get("lc_summary", {}).get("D6_W2", {})
        sed = res.get("sed_fits", {})
        print(
            f"[DONE]  {slug} ({dt:.0f}s) | D4_W1={d4.get('med_vega')} drift={d4.get('late_minus_early')}({d4.get('drift_sig')}s) "
            f"| D6_W2={d6.get('med_vega')} drift={d6.get('late_minus_early')}({d6.get('drift_sig')}s) "
            f"| T_dust={sed.get('bb_single',{}).get('T_K')}K T_2c={sed.get('two_comp',{}).get('T_dust_K')}K",
            flush=True,
        )
        return slug, "ok"
    except Exception as e:
        print(f"[ERR]   {slug}: {e}", flush=True)
        return slug, f"err: {e}"


def main():
    ranked = {r["designation"]: r for r in json.loads((BASE / "step2_ranked.json").read_text())}
    jobs = []
    for slug, desig, cat, z_lit in FINALISTS:
        r = ranked[desig]
        jobs.append((slug, desig, cat, z_lit, r["ra"], r["dec"], r["field"]))

    print(f"Launching Step 3 SPHEREx 102-ch + 90d LC extraction for {len(jobs)} Gold-Standard finalists (3 workers, per_half=1, lc_per_bin=4)...", flush=True)
    t_all = time.time()
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        for res in ex.map(run_one, jobs):
            results.append(res)
    print(f"\nALL {len(jobs)} FINALISTS FINISHED in {time.time()-t_all:.0f}s: {results}", flush=True)


if __name__ == "__main__":
    main()
