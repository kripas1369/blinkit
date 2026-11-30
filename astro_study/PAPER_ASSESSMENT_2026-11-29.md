# What could become a research paper (full recheck, 29 Nov 2026)

This document is the honest, referee-style assessment after a full recheck of every result file, a new 6-detector roll-locked run (step9t), DESI DR1 virial black-hole masses, and live ZTF/ALeRCE optical coverage through early 2026.

## Bottom line

**There is one science result that can become a research paper, and one methods result that can become a technical note.** Neither is a brand-new changing-look AGN discovery. The strongest science result is a **multi-mission confirmation and physical consistency check** of RX J1747.4+6626, a known X-ray Seyfert 1 that was already known to be optically fading. What is new is the combination of:

1. a cubic-detrended W1 dust lag that matches the Lyu+2019 prediction from a DESI DR1 virial black-hole mass to within the errors,
2. a 2025→2026 multi-detector SPHEREx roll-locked brightening from 0.9 µm to 4.7 µm,
3. an independent optical re-brightening in ZTF/ALeRCE over the same period.

That is publishable as a short letter or Research Note / ApJL-style case study. It is **not** a first discovery of a new AGN.

---

## Paper 1 (recommended): RX J1747.4+6626 case study

### Working title
**Dust-reverberation lag and 2025–2026 multi-wavelength re-brightening of the Seyfert 1 RX J1747.4+6626 with SPHEREx, ZTF, NEOWISE, and DESI**

### Why this is novel enough for a paper
| Claim | Evidence | Novelty |
|---|---|---|
| Rest-frame W1 lag 105.6 (−44/+35) d, FAP = 0, survives cubic/quadratic/quartic detrend, circular-shift nulls, injection-recovery, FR/RSS | `step12`–`step15` | First SPHEREx-extended lag for this object |
| DESI DR1 virial M_BH (Greene & Ho 2005 from broad Hα) gives log M_BH = 7.34, log L_5100 = 43.47, Lyu+2019 τ_W1 = **107.6 d** | DESI `emfit` + `agngal` (this session) | Matches measured lag to ~2%; first DESI-calibrated Lyu+19 test with SPHEREx |
| 2025→2026 roll-locked brightening in D1–D6 (independent dates, QA-kept) | step9t + D5/D6 reprocess | First multi-detector (0.9–4.7 µm) SPHEREx confirmation |
| Optical re-brightening in ZTF/ALeRCE: g ~0.42 mag, r ~0.30 mag from 2024.5→2026.0 | ALeRCE `ZTF18aawihcn` + `ZTF25aceqzsh` | Independent, not SPHEREx-dependent |
| Prior turn-off (2018–2024: −1.1 mag ZTF g, −1.0 mag W1) then re-ignition | NEOWISE + ZTF (earlier work) | Context for a CL-AGN cycle |

### Detector-by-detector roll-locked result (step9t; D5/D6 with MAD ≤ 0.12)

| Det | λ (µm) | z_cal | Δm (mag) | ΔF (µJy) | n_pairs | ap(df5/df3) | Star control |
|---|---|---|---|---|---|---|---|
| D1 | 0.92 | +2.46 | −0.230 | +62 | 6 | 1.62 | 0 star hits in D1 overall |
| D2 | 1.38 | +4.09 | −0.297 | +111 | 6 | 0.30 | 0 star hits in D2 overall |
| D3 | 2.04 | +6.81 | −0.501 | +281 | **2** | — | Only 2 pairs: not a single-det pass |
| D4 | 3.10 | +2.74 | −0.136 | +92 | 4 | 0.42 | 0 star hits in D4 overall |
| D5 | 4.12 | +3.71 | −0.388 | — | 6 | 1.30 | 8/1150 stars ≥ \|3.71\| (not unique) |
| D6 | 4.71 | +3.32 | −0.371 | — | 6 | 0.93 | **0/1121 stars ≥ \|3.32\|** |

Coherent 6-detector Z_coh (D1–D4 strict QA) = **+8.05**, rank 6 of 3,780 galaxies, SW and LW focal planes agree, **0 stars** at this \|Z_coh\|.

### Required caveats (must be in any paper)
1. **RX J1747 is a known Sy1** (ROSAT, Veron-Cetty). The novelty is the lag–mass consistency and the 2025–2026 re-brightening, not the AGN itself.
2. **D3 has only 2 independent pairs** under the 12-day spacing rule. Do not quote D3 as a single-detector detection.
3. **D5 QA** required a looser star-MAD cut (0.12 mag vs 0.06). Eight stars reach \|SNR\| ≥ 3.71 on D5; D5 is supportive, not decisive. D6 with the same cut has 0 stars at the RX J1747 level.
4. **Aperture ratios are mixed** (0.3–1.6), but the 30 Nov per-pair check (`step9u`) softens this: D1 (1.90), D5 (0.99), and D6 (1.08) are nuclear-stable with both apertures positive in nearly every pair. D2 (0.59) and D4 (0.40) are lower; lead the paper with D1/D5/D6 and caveat D2/D4. Absolute F5/F3 > 1 on every detector (PSF photometry is not broken).
5. **The earlier −10.9σ split-epoch coadd is withdrawn** (not roll-locked). Only the roll-locked numbers go in the paper.
6. **No new broad-line spectrum at the 2026 epoch.** DESI spectra are from 2021 (MJD ~59311–59343). A 2026 spectrum would upgrade the paper from “re-brightening” to “changing-look confirmation.”

### What still needs doing before submission
- [ ] Recompute the difference SED with a consistent MAD cut and report star percentiles per detector.
- [ ] Host-subtracted aperture test (or PSF photometry) to settle the df5/df3 ratios.
- [ ] Compare the 2026 ZTF brightening amplitude with the SPHEREx D1 amplitude on a common AB/Vega system.
- [ ] Literature search specifically for prior dust-lag papers on RX J1747 (SIMBAD bibliography still blocked as of this session).
- [x] Draft figures (B1, 30 Nov): `figures/paper1_fig1_multimission_lc.png`, `fig2_iccf_lag.png`, `fig3_difference_sed.png`, `fig4_aperture_ratios.png` (+ captions JSON).

### Estimated paper type
ApJL / MNRAS Letter / RNAAS (if shortened) / PASP technical+science note. Roughly 4–6 pages.

---

## Paper 2 (methods note): Roll-locked LVF differential photometry with SPHEREx

### Working title
**Roll-locked annual differential LVF photometry with SPHEREx: calibration, false-positive rates, and a 6-detector search of the NDF**

### Why this is novel
- Unpaired SPHEREx exposures show star-to-star scatter of ~0.16 mag; roll-matched +365.25 d pairs show ~0.03 mag. This is a concrete, quantitative warning for anyone doing SPHEREx time-domain work.
- Geometry-matched null (1–2 d) and year-scale star control give a reusable false-positive recipe.
- Independent-date, 6-detector coherent search (step9t): 0 star multi-detector SW+LW hits vs 1 galaxy hit in 3,241 galaxies.
- Nominal errors in unpaired epoch statistics are ~2.3× too small (step9s).

### Caveats
- The 1 galaxy multi-hit (J175104.89+672910.4) is a DESI **GALAXY** at z = 0.060 with W1−W2 = 0.159 (not an AGN). It is likely a supernova fade or residual; it is a worked example of the false-positive floor, not a discovery.
- D5/D6 need a detector-dependent QA threshold; the 0.06 mag cut calibrated on D4 rejects all D5/D6 pairs.

### Estimated paper type
PASP / AJ methods note, or a section of Paper 1.

---

## What is NOT a paper (explicitly)

| Claim | Why it fails |
|---|---|
| 2MASS J175556 as a confirmed new outburst | Population epoch test (step9s): stars share the year-scale tail; unpaired −9.98σ is not a detection significance. Roll-locked multi-det: Z_coh = +5.41, rank 14, only 2 detectors ≥ 2σ under the strict rule. Still a lead, not a claim. |
| WISEA J180306 as a transient | Withdrawn: +0.35σ over 9 pairs; multi-det Z_coh ≈ −0.8. |
| RX J17584 lag–mass consistency | Measured τ_W1 = 144 d vs Lyu+19 from DESI (244.5 d). Only 1% of Monte Carlo draws are consistent with the allowed AGN fraction. This is a tension to report, not a result. |
| Blind D6 16-yr AllWISE−SPHEREx offsets | Systematic −0.72 mag (MAD 0.18); not transients. |
| Combined D4+D6 > 11σ for J175556 | Removed: same exposures, not independent. |
| Split-epoch coadd −10.9σ for RX J1747 | Withdrawn: not roll-locked. |

---

## New data products from this recheck (29 Nov)

| Product | Path | Content |
|---|---|---|
| 6-detector roll-locked search | `scratch/gap_study/step9t_multidetector_roll_locked.json` | Per-detector + multi-det coherent stats for 3,780 galaxies, 1,166 stars, 4 named sources |
| Script | `scratch/gap_study/step9t_multidetector_roll_locked.py` | Reproducible; cache in `step9t_cache/` (60 pairs) |
| DESI DR1 virial masses | computed this session from `desi_dr1.emfit` + `agngal` | log M_BH, L_5100, Lyu+19 predictions for 3 AGN |
| ALeRCE 2026 optical | live API, through MJD 61076 (2026.10) | RX J1747 re-brightening; J175556 has no ALeRCE object |

---

## Recommended next 48 hours (to make Paper 1 submission-ready)

1. **Settle the aperture ratios for RX J1747** (host model or PSF photometry).
2. **Rebuild the D1–D6 difference SED** with one QA policy and star percentiles on every point.
3. **Overlay ZTF/ALeRCE and SPHEREx D1** on a common magnitude system.
4. **Retry SIMBAD bibliography** for RX J1747 (service was down).
5. **Draft the letter** with the four figures listed above.
6. Optional upgrade: request a 2026 optical spectrum (NOT, Palomar, or Keck).

## Verdict sentence for a collaborator

> We do not have a confirmed new AGN discovery. We do have a clean, multi-mission case study of RX J1747.4+6626 whose DESI-based Lyu+2019 lag prediction matches our SPHEREx-extended dust lag, and whose 2025–2026 re-brightening is seen from the optical through 4.7 µm in roll-locked SPHEREx pairs. That is the paper.
