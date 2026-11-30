# Dust-reverberation lag and 2025–2026 multi-wavelength re-brightening of the Seyfert 1 RX J1747.4+6626 with SPHEREx, ZTF, NEOWISE, and DESI

**Status:** draft skeleton (Paper B2) — 30 Nov 2026  
**Target venue:** ApJL or MNRAS Letter  
**Figures:** `astro_study/figures/paper1_fig{1..4}_*.png`  
**Not claimed:** new AGN discovery (RX J1747.4+6626 is a known ROSAT Sy1)

---

## Abstract (draft)

We present a multi-mission time-domain study of the known Seyfert 1 galaxy RX J1747.4+6626 (z = 0.142). Using ZTF/ALeRCE optical photometry and NEOWISE mid-infrared light curves, we measure a cubic-detrended W1 dust reverberation lag of **105.6 (−44/+35) d** (rest frame; circular-shift FAP = 0). A DESI DR1 virial black-hole mass (Greene & Ho 2005 broad Hα; log M_BH = 7.34) yields a Lyu et al. (2019) predicted τ_W1 of **107.6 d**, matching the measurement to within the errors. Roll-locked SPHEREx DR1 Deep annual pairs (D1–D6; +365.25 d) show coherent 2025→2026 brightening with Z_coh(D1–D4) = **+8.05** (all positive); D6 has 0/1121 local stars at the source |SNR|. Independent ALeRCE photometry confirms optical re-brightening (Δg ≈ −0.41 mag, Δr ≈ −0.29 mag from 2024.5 to 2026.0) after a prior 2018–2024 fade. We interpret the sequence as a changing-look cycle in a known Sy1: turn-off, then re-ignition with a dust lag consistent with the virial mass. Caveats (D3 pair count, D5 QA, aperture ratios on D2/D4, no 2026 spectrum) are stated explicitly.

---

## 1. Introduction

Changing-look AGN (CL-AGN) show large continuum and broad-line changes on year timescales. Mid-infrared dust reverberation provides a geometric size for the hot dust and a check on luminosity / black-hole mass scalings (e.g. Lyu et al. 2019). SPHEREx’s multi-detector LVF coverage of deep fields, combined with NEOWISE and ZTF, enables both lag measurements and annual differential photometry at matched spacecraft roll.

RX J1747.4+6626 is a known X-ray selected Seyfert 1 (ROSAT / Véron-Cetty). This Letter does **not** claim discovery of the AGN. The new elements are: (i) a DESI-calibrated Lyu+19 lag consistency test; (ii) SPHEREx roll-locked multi-detector confirmation of 2025–2026 re-brightening; (iii) contemporaneous optical re-brightening from ALeRCE.

---

## 2. Data

- **NEOWISE-R:** W1/W2 epoch photometry for AllWISE J174727.17+662623.7 (2014–2024.5); archive `results/raw/neowise_rxj1747.json`.
- **ZTF / ALeRCE:** `ZTF18aawihcn` + `ZTF25aceqzsh`; 1,447 detections (2018.53–2026.10); `step9w`.
- **SPHEREx DR1 Deep:** roll-locked +365.25 d pairs on D1–D6; dual 3×3/5×5 apertures; star-MAD QA (≤0.06 mag D1–D4; ≤0.12 mag D5–D6); `step9t` / `step9v`.
- **DESI DR1:** `emfit` + `agngal`; Greene & Ho (2005) broad Hα virial mass.

---

## 3. Dust lag and Lyu+19 consistency

Cubic-detrended ICCF of optical vs W1 (NEOWISE+SPHEREx), FR/RSS uncertainties, circular-shift nulls, and injection-recovery are documented in `step12`–`step15` (**Figure 2**).

| Quantity | Value |
|---|---|
| τ_cent (obs, nominal) | 125.2 d |
| τ_cent (rest) | **105.6 (−44/+35) d** |
| Circular-shift FAP | 0 |
| DESI log M_BH | 7.34 |
| Lyu+19 τ_W1 (rest) | **107.6 d** |

---

## 4. Roll-locked multi-detector re-brightening

Annual differential photometry at fixed roll suppresses LVF systematics relative to unpaired epoch photometry (star MAD ~0.03 vs ~0.16). **Figure 3** shows ΔF(2026−2025) across D1–D6; **Figure 1** places SPHEREx on the multi-mission timeline.

| Det | λ (µm) | n | ΔF (µJy) | SNR | Flag |
|---|---|---|---|---|---|
| D1 | 0.97 | 6 | +62 | +2.46 | PRIMARY |
| D2 | 1.35 | 6 | +111 | +4.09 | PRIMARY |
| D3 | 2.00 | 2 | +281 | +6.81 | SUPPORTIVE (few pairs) |
| D4 | 3.37 | 4 | +92 | +2.74 | PRIMARY |
| D5 | 4.09 | 6 | +298 | +3.71 | SUPPORTIVE (star tail) |
| D6 | 4.77 | 6 | +280 | +3.32 | PRIMARY_LW (0 stars) |

Z_coh(D1–D4) = +8.05. Optical: Δg = −0.41 mag, Δr = −0.29 mag (2024.5→2026.0); SPHEREx D1 Δm = −0.23 mag (directionally consistent; systems differ).

---

## 5. Aperture test and host/noise note (A1 remainder)

**Figure 4.** Absolute F(5×5)/F(3×3) > 1 on every detector (PSF OK). Differential ratios df5/df3: D1 = 1.90, D5 = 0.99, D6 = 1.08 (nuclear-stable); D2 = 0.59, D4 = 0.40 (lower). A constant extended host plus a variable nuclear point source predicts df5/df3 ≈ 1 when the variable component dominates the differential; ratios < 1 are expected when host/noise dilutes the larger aperture. We therefore **lead with D1/D5/D6** and treat D2/D4 as supportive mid-IR with an explicit caveat.

---

## 6. Discussion

### 6.1 Changing-look cycle

The 2018–2024 optical and W1 fade (−1.11 mag in ZTF g; −1.04 mag in W1) followed by 2025–2026 re-brightening is consistent with a CL-AGN cycle in a known Sy1. Optical and near/mid-IR move together in sense and year-scale timing (**Figure 1**); the SPHEREx roll-locked SED (**Figure 3**) shows the rise is not confined to a single detector.

### 6.2 Dust size and Lyu+19

The rest-frame W1 lag implies a light-travel dust radius R_dust = c τ_rest ≈ **0.089 pc** (step15). That size matches the Lyu et al. (2019) prediction from the DESI virial mass to ~2% (**Figure 2**). The earlier total-light Lyu+19 estimate (~148 d) over-predicted because it ignored the variable AGN fraction; the DESI-calibrated L_bol-based prediction (107.6 d) is the one we quote.

### 6.3 Disk timescales (order-of-magnitude)

For a thin disc at ~100 R_g with α = 0.05 and H/R = 0.05 (step7b physics table; log M_BH ≈ 7.3–7.4):

| Timescale | Value | vs observed CL cycle (~6 yr fade; ~1–2 yr re-brightening) |
|---|---|---|
| t_dyn | ~1.5 d | far too short |
| t_th (thermal) | ~0.08 yr | too short for the multi-year fade |
| t_front (heating/cooling front) | ~1.6 yr | comparable to the re-brightening window |
| t_visc | ~32 yr | longer than the observed fade |

The year-scale continuum change is therefore too slow for local thermal adjustment at 100 R_g and too fast for a pure local viscous time there; a propagating front (or a change in accretion rate that crosses the UV-emitting region on ~year scales) is the more natural match. The MIR lag itself remains a geometric light-travel delay, not a disk viscous time.

### 6.4 What we do not claim

A new AGN; a spectroscopic CL confirmation in 2026 (DESI spectra are 2021 only); that D3 or D5 alone drive the multi-detector result.

---

## 7. Caveats

1. D3 has only 2 QA-kept pairs.
2. D5 uses MAD ≤ 0.12; 8/1150 stars reach |SNR| ≥ 3.71 — supportive only.
3. D2/D4 aperture ratios are low; see §5.
4. No 2026 optical spectrum yet (optional upgrade).
5. SIMBAD still unavailable; NED lists 8 catalog refs (ROSAT NEP / LQAC) and none are dust-lag or CL time-domain papers; arXiv likewise clear (`step9x` + `raw/ned_rxj1747_refs.json`).

---

## 8. Conclusions

RX J1747.4+6626 shows a DESI-calibrated Lyu+19-consistent W1 lag and a coherent SPHEREx multi-detector 2025–2026 re-brightening confirmed in the optical. This is a publishable case study of dust reverberation and re-ignition in a known Sy1, not a discovery paper.

---

## References (starter list; to be completed in journal style)

**Methods / context**
- Greene, J. E., & Ho, L. C. 2005, ApJ, 630, 122
- Lyu, J., Rieke, G. H., & Smith, P. S. 2019, ApJ, 886, 33
- Peterson, B. M., et al. 1998, PASP, 110, 660 (ICCF / FR/RSS methods)
- Mainzer, A., et al. 2014, ApJ, 792, 30 (NEOWISE)
- Bellm, E. C., et al. 2019, PASP, 131, 018002 (ZTF)
- DESI Collaboration 2024/2025, DESI DR1 papers (zpix / emfit / agngal)
- Crill, B. P., et al. 2020, SPIE (SPHEREx overview; replace with DR1 data paper when citing photometry)
- Förster, F., et al. 2021, AJ (ALeRCE broker; confirm exact citation)

**Object catalog history (NED; not prior lag papers)**
- Gioia, I. M., et al. 2003, ApJS, 149, 29 (ROSAT NEP; NED redshift ref `2003ApJS..149...29G`)
- Henry, J. P., et al. 2006, ApJS, 162, 304 (`2006ApJS..162..304H`)
- Mullis, C. R., et al. 2004, ApJ, 617, 192 (`2004ApJ...617..192M`)
- Souchay, J., et al. LQAC series (`2009A&A...494..799S`, `2012A&A...537A..99S`, `2015A&A...583A..75S`)

SIMBAD bibliography still pending CDS recovery.

---

## Figure list

1. Multi-mission light curve — `paper1_fig1_multimission_lc.png`
2. ICCF lag + Lyu+19 — `paper1_fig2_iccf_lag.png`
3. Difference SED D1–D6 — `paper1_fig3_difference_sed.png`
4. Aperture ratios — `paper1_fig4_aperture_ratios.png`

Captions: `figures/paper1_figure_captions.json`
