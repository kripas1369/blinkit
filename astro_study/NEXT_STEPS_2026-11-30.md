# Next steps for the RX J1747 paper (30 Nov 2026)

## Where we are

The paper-worthy result is **RX J1747.4+6626** (known Sy1): DESI-calibrated Lyu+19 lag match + 2025–2026 multi-detector SPHEREx re-brightening + ALeRCE optical confirmation. Full assessment: `PAPER_ASSESSMENT_2026-11-29.md`. Status ledger: `STATUS_2026-11-29.md`.

**Not next:** chasing J175556 as a discovery claim (still a weakened lead). Secondary only.

---

## Phase A — close the last science blockers (do now)

### A1. Aperture ratios for RX J1747 — STARTED 30 Nov

**Why:** mixed df5/df3 (0.3–1.6) was the main pre-submission concern.

**New result (`step9u_rxj1747_aperture_detail.json`):**

| Det | n pairs | med df3 | med df5 | med df5/df3 | both apertures positive | Verdict |
|---|---|---|---|---|---|---|
| D1 | 6 | +54 | +100 | **1.90** | 6/6 | Nuclear-stable |
| D2 | 6 | +91 | +33 | 0.59 | 5/6 | Positive but ratio low |
| D3 | 3 | +264 | +186 | 1.64 | 3/3 | OK (few pairs) |
| D4 | 4 | +74 | +39 | 0.40 | 2/4 | Weakest aperture test |
| D5 | 6 | +307 | +387 | **0.99** | 5/6 | Nuclear-stable |
| D6 | 6 | +261 | +261 | **1.08** | 6/6 | Nuclear-stable |

Absolute F(5×5)/F(3×3) is >1 on every detector (1.01–1.46), as expected for a PSF. So the photometry is not broken; D2/D4 have a smaller *differential* in 5×5, but D1/D5/D6 are consistent with a nuclear point-source change.

**Remaining for A1:**
- [ ] Add a short host model: constant extended host + variable nuclear point source predicts df5/df3 ≈ 1; show D2/D4 are consistent with noise given their pair scatter.
- [ ] In the paper, lead with D1 + D5 + D6 aperture results; treat D4 as supportive mid-IR with a caveat.

### A2. Rebuild the D1–D6 difference SED (one QA policy)

**Why:** D1–D4 used MAD ≤ 0.06; D5–D6 used 0.12. The paper needs one table with star percentiles on every point.

**Do:**
- [ ] Produce a single SED table: λ, ΔF, σ, z_cal, n_pairs, mad_cut, n_stars_with_|z|≥this, ap_ratio.
- [ ] Quote **D6** as the clean LW anchor (0/1,121 stars at |SNR| ≥ 3.32).
- [ ] Mark D3 as “2–3 pairs only”.
- [ ] Script: extend `step9t` or add `step9v_rxj1747_sed_table.py`; output JSON + CSV for the figure.

### A3. Overlay ZTF/ALeRCE and SPHEREx D1

**Why:** optical and D1 (0.9 µm) should be shown on one timeline.

**Do:**
- [ ] Pull full ALeRCE light curve for `ZTF18aawihcn` + `ZTF25aceqzsh` (already partially done).
- [ ] Convert SPHEREx D1 differential mags to a common system (note Vega vs AB).
- [ ] Plot 2018–2026: turn-off then re-brightening; mark SPHEREx 2025/2026 epochs.

### A4. Literature / SIMBAD bibliography for RX J1747

**Why:** must confirm no prior dust-lag paper on this object.

**Do:**
- [ ] Retry SIMBAD (was down).
- [ ] arXiv phrase search: “RX J1747.4+6626”, “J174727”, dust lag / reverberation.
- [ ] NED references if TAP allows.
- [ ] Fink returned empty (already checked) — note “no public ZTF alert” in methods.

---

## Phase B — paper draft (after A1–A4)

### B1. Four figures
1. Multi-mission light curve (ZTF g/r + NEOWISE W1/W2 + SPHEREx D1/D4/D6).
2. ICCF lag posterior (cubic-detrended W1) with Lyu+19 DESI prediction marked.
3. Roll-locked D1–D6 difference SED with star-percentile error bars.
4. Optional: aperture ratio panel (df5 vs df3 per detector).

### B2. Draft structure (ApJL / MNRAS Letter)
1. Intro: CL-AGN / dust lag / SPHEREx opportunity.
2. Data: NEOWISE, ZTF/ALeRCE, SPHEREx DR1 Deep, DESI DR1.
3. Lag analysis + DESI virial mass → Lyu+19 match.
4. Roll-locked multi-detector 2025–2026 re-brightening + optical confirmation.
5. Discussion: turn-off then re-ignition; timescales vs t_th / t_front.
6. Caveats: D3 pair count, D5 QA, aperture, no 2026 spectrum.

### B3. Optional upgrade (does not block submission)
- Request a **2026 optical spectrum** (NOT / Palomar / Keck) for a spectroscopic CL confirmation.

---

## Phase C — methods note (parallel / later)

Roll-locked vs unpaired systematics (0.03 vs 0.16 mag), multi-det false-positive recipe, J175104 as worked non-AGN example. Can be §2 of Paper 1 or a separate PASP note.

---

## What not to do next

- Do not claim J175556 as a confirmed outburst.
- Do not revive the −10.9σ split-epoch coadd.
- Do not quote unpaired −9.98σ as a detection significance.
- Do not wait on IRSA ZTF TAP if ALeRCE already covers the needed 2026 epochs for RX J1747.

---

## Suggested order for the next working session

1. Finish A1 host/noise note for D2/D4 ratios (1–2 h).
2. Build A2 SED table + CSV (1–2 h).
3. Build A3 combined light-curve figure data (2–3 h).
4. A4 literature check (30–60 min).
5. Draft B2 text skeleton + B1 figure scripts.

**Immediate next action:** finish A1 (host/noise interpretation of D2/D4) and produce A2 SED table — then the science content is ready to write.
