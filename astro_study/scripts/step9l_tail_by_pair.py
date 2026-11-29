#!/usr/bin/env python3
"""
Step 9l: Is the galaxy z-tail driven by individual frame pairs or by source type?

Uses the per-pair matrices saved by step9k (no new downloads).
For each pair p and source class (galaxies, stars):
  z_pj = df_pj / edf_pj  (per-pair residual in units of its own error)
Reports robust sigma, count |z|>=3 and >=4, and the same for each flux bin (galaxies).
Also tests for a per-pair common-mode offset (median residual of galaxies in each pair).
Also lists galaxies whose tail (|z|>=3) occurs in >=2 pairs, which is the signature of a source-level effect
rather than a single bad frame.
"""
from __future__ import annotations

import json
import sys

import numpy as np

sys.path.insert(0, "/Users/kripaskhatiwadaicloud.com/blinkit/scratch/gap_study")
import step9_v2_blind_d4_qa as s9  # noqa: E402

NPZ = s9.OUT_DIR / "step9k_matrices.npz"
OUT = s9.OUT_DIR / "step9l_tail_by_pair.json"


def rstats(z):
    z = z[np.isfinite(z)]
    if z.size == 0:
        return {"n": 0}
    med = float(np.median(z))
    sig = 1.4826 * float(np.median(np.abs(z - med)))
    return {"n": int(z.size), "median": round(med, 3), "sigma_MAD": round(sig, 3),
            "n_abs_ge3": int(np.sum(np.abs(z) >= 3)), "n_abs_ge4": int(np.sum(np.abs(z) >= 4))}


def main():
    d = np.load(NPZ, allow_pickle=True)
    Gdf, Gedf = d["G_df"], d["G_edf"]
    Sdf, Sedf = d["S_df"], d["S_edf"]
    fmean = d["fmean"]
    des = d["designations"]
    n_gal = int(np.sum(~np.isin(np.arange(des.size), np.arange(des.size - 6, des.size))))
    n_p = Gdf.shape[0]

    Gz = Gdf / Gedf
    Sz = Sdf / Sedf
    out = {"per_pair": [], "galaxy_flux_bins": [], "multi_pair_tail_galaxies": []}
    for p in range(n_p):
        out["per_pair"].append({
            "pair": p + 1,
            "galaxies": rstats(Gz[p, :n_gal]),
            "stars": rstats(Sz[p, :]),
        })

    fbins = [200, 400, 700, 1500, 3000, 1e9]
    for lo, hi in zip(fbins[:-1], fbins[1:]):
        m = np.isfinite(fmean[:n_gal]) & (fmean[:n_gal] >= lo) & (fmean[:n_gal] < hi)
        zz = Gz[:, :n_gal][:, m]
        cnt_ge3_per_gal = np.sum(np.abs(zz) >= 3, axis=0)
        out["galaxy_flux_bins"].append({
            "flux_ujy": f"{lo}-{hi if hi < 1e8 else 'inf'}",
            "n_galaxies": int(m.sum()),
            "per_pair_pooled": rstats(zz.ravel()),
            "galaxies_with_tail_in_ge2_pairs": int(np.sum(cnt_ge3_per_gal >= 2)),
            "galaxies_with_tail_in_1_pair_only": int(np.sum(cnt_ge3_per_gal == 1)),
        })

    # galaxies whose |z|>=3 occurs in >=2 pairs (source-level signature)
    cnt = np.sum(np.abs(Gz[:, :n_gal]) >= 3, axis=0)
    idx = np.where(cnt >= 2)[0]
    idx = idx[np.argsort(-cnt[idx])][:25]
    for gi in idx:
        out["multi_pair_tail_galaxies"].append({
            "designation": str(des[gi]), "flux_ujy": round(float(fmean[gi]), 1),
            "n_pairs_with_abs_z_ge3": int(cnt[gi]),
            "z_per_pair": [round(float(v), 2) if np.isfinite(v) else None for v in Gz[:, gi]],
        })

    # common-mode offset per pair (median galaxy residual, in flux units, for faint galaxies)
    faint = np.isfinite(fmean[:n_gal]) & (fmean[:n_gal] < 400)
    out["per_pair_common_mode_faint_galaxy_median_z"] = [
        round(float(np.nanmedian(Gz[p, :n_gal][faint])), 3) for p in range(n_p)]

    OUT.write_text(json.dumps(out, indent=2))
    print(f"saved {OUT.name}")
    for pr in out["per_pair"]:
        print(pr["pair"], "gal", pr["galaxies"], "| stars", pr["stars"])
    for b in out["galaxy_flux_bins"]:
        print(b["flux_ujy"], b["n_galaxies"], b["per_pair_pooled"], "ge2pairs", b["galaxies_with_tail_in_ge2_pairs"],
              "1pair", b["galaxies_with_tail_in_1_pair_only"])
    print("multi-pair tail galaxies:", len(idx))
    for g in out["multi_pair_tail_galaxies"][:12]:
        print(g["designation"], g["flux_ujy"], g["n_pairs_with_abs_z_ge3"], g["z_per_pair"])
    print("common-mode faint median z per pair:", out["per_pair_common_mode_faint_galaxy_median_z"])


if __name__ == "__main__":
    main()
