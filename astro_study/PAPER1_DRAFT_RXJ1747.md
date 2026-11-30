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

The 2018–2024 optical and W1 fade followed by 2025–2026 re-brightening is consistent with a CL-AGN cycle in a known Sy1. The lag–mass match argues that the mid-IR response is dust reprocessing at the expected hot-dust scale (~0.09 pc from τ_rest). Timescales should be compared to thermal and front-propagation estimates in the final draft (t_th / t_front; numbers TBD from STATUS §9).

**What we do not claim:** a new AGN; a spectroscopic CL confirmation in 2026 (no new spectrum yet); that D3 or D5 alone drive the result.

---

## 7. Caveats

1. D3 has only 2 QA-kept pairs.
2. D5 uses MAD ≤ 0.12; 8/1150 stars reach |SNR| ≥ 3.71 — supportive only.
3. D2/D4 aperture ratios are low; see §5.
4. No 2026 optical spectrum yet (optional upgrade).
5. SIMBAD bibliography still unavailable at drafting; arXiv shows no prior dust-lag paper naming this object (`step9x`).

---

## 8. Conclusions

RX J1747.4+6626 shows a DESI-calibrated Lyu+19-consistent W1 lag and a coherent SPHEREx multi-detector 2025–2026 re-brightening confirmed in the optical. This is a publishable case study of dust reverberation and re-ignition in a known Sy1, not a discovery paper.

---

## Figure list

1. Multi-mission light curve — `paper1_fig1_multimission_lc.png`
2. ICCF lag + Lyu+19 — `paper1_fig2_iccf_lag.png`
3. Difference SED D1–D6 — `paper1_fig3_difference_sed.png`
4. Aperture ratios — `paper1_fig4_aperture_ratios.png`

Captions: `figures/paper1_figure_captions.json`
