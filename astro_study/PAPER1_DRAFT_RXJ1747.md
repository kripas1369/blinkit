# Dust-reverberation lag and 2025–2026 multi-wavelength re-brightening of the Seyfert 1 RX J1747.4+6626 with SPHEREx, ZTF, NEOWISE, and DESI

**Status:** submission-candidate prose — 30 Nov 2026  
**LaTeX manuscript:** `paper/rxj1747_letter.tex` (+ `paper/rxj1747_letter.bib`)  
**Target venue:** ApJL (AASTeX) or MNRAS Letter  
**Figures:** `figures/paper1_fig{1..4}_*.png`  
**Not claimed:** new AGN discovery (known ROSAT Sy1)

This Markdown file mirrors the polished Letter. Prefer the LaTeX file for submission edits.

---

## Abstract

We present a multi-mission time-domain study of the known Seyfert 1 galaxy RX J1747.4+6626 (z = 0.142). Using ZTF/ALeRCE optical photometry and NEOWISE mid-infrared light curves, we measure a cubic-detrended W1 dust reverberation lag of 105.6 (−44/+35) d in the rest frame (circular-shift false-alarm probability = 0). A DESI DR1 virial black-hole mass (log M_BH = 7.34 from broad Hα; Greene & Ho 2005) implies a Lyu et al. (2019) predicted τ_W1 of 107.6 d, matching the measurement to within the uncertainties. Roll-locked SPHEREx DR1 Deep annual pairs on detectors D1–D6 (+365.25 d) show coherent 2025→2026 brightening with Z_coh(D1–D4) = +8.05 (all positive); on D6, 0/1121 local stars reach the source |SNR|. Independent ALeRCE photometry confirms optical re-brightening (Δg ≈ −0.41 mag, Δr ≈ −0.29 mag from 2024.5 to 2026.0) after a prior 2018–2024 fade. We interpret the sequence as a changing-look cycle in a known Sy1—turn-off followed by re-ignition—with a hot-dust lag consistent with the virial mass. Principal caveats: D3 has only two quality-kept pairs, D5 uses a looser quality cut, D2/D4 aperture ratios are low, and no 2026 optical spectrum is yet available.

---

## 1. Introduction

Changing-look AGN (CL-AGN) show large continuum and broad-line changes on year timescales. Mid-infrared dust reverberation provides a geometric size for the hot dust and a check on luminosity and black-hole mass scalings (Lyu et al. 2019). SPHEREx multi-detector LVF photometry of deep fields, combined with NEOWISE and ZTF, enables both lag measurements and annual differential photometry at matched spacecraft roll.

RX J1747.4+6626 is a known X-ray-selected Seyfert 1 (Gioia et al. 2003; Véron-Cetty & Véron 2010). This Letter does not claim discovery of the AGN. The new elements are: (i) a DESI-calibrated Lyu+19 lag consistency test; (ii) SPHEREx roll-locked multi-detector confirmation of 2025–2026 re-brightening; (iii) contemporaneous optical re-brightening from ALeRCE (Förster et al. 2021).

---

## 2. Data

**NEOWISE-R.** W1/W2 epoch photometry for AllWISE J174727.17+662623.7 (2014–2024.5; 32 quality-filtered epochs).

**ZTF / ALeRCE.** Objects ZTF18aawihcn + ZTF25aceqzsh; 1,447 detections (2018.53–2026.10), extending past ZTF DR24.

**SPHEREx DR1 Deep.** Roll-locked +365.25 d pairs on D1–D6; dual 3×3/5×5 apertures; star-MAD QA ≤ 0.06 mag (D1–D4) and ≤ 0.12 mag (D5–D6).

**DESI DR1.** Virial mass from emfit/agngal with Greene & Ho (2005) broad Hα.

---

## 3. Dust lag and Lyu+19 consistency

Cubic-detrended ICCF of optical vs W1 (FR/RSS, circular-shift nulls, injection-recovery; Peterson et al. 1998). Nominal τ_cent = 125.2 d observed → **105.6 (−44/+35) d** rest; FAP = 0 (Figure 2). DESI log M_BH = 7.34 → Lyu+19 τ_W1 = **107.6 d** (~2% match). R_dust = c τ_rest ≈ 0.089 pc. The earlier total-light Lyu+19 estimate (~148 d) over-predicted because it ignored the variable AGN fraction.

---

## 4. Roll-locked multi-detector re-brightening

Fixed-roll annual pairs suppress LVF systematics (star MAD ~0.03 vs ~0.16 unpaired). Figures 1 and 3; table:

| Det | λ (µm) | n | ΔF (µJy) | SNR | Role |
|---|---|---|---|---|---|
| D1 | 0.97 | 6 | +62 | +2.46 | Primary |
| D2 | 1.35 | 6 | +111 | +4.09 | Primary |
| D3 | 2.00 | 2 | +281 | +6.81 | Supportive (few pairs) |
| D4 | 3.37 | 4 | +92 | +2.74 | Primary |
| D5 | 4.09 | 6 | +298 | +3.71 | Supportive (star tail) |
| D6 | 4.77 | 6 | +280 | +3.32 | Primary LW (0 stars) |

Z_coh(D1–D4) = +8.05. Optical: Δg = −0.41 mag, Δr = −0.29 mag; D1 Δm = −0.23 mag (directionally consistent; systems differ).

---

## 5. Aperture consistency

Absolute F5/F3 > 1 on every detector. Differential df5/df3: D1 = 1.90, D5 = 0.99, D6 = 1.08 (nuclear-stable); D2 = 0.59, D4 = 0.40 (Figure 4). Lead with D1/D5/D6; caveat D2/D4 as host/noise dilution.

---

## 6. Discussion

**Changing-look cycle.** 2018–2024 fade (−1.11 mag g; −1.04 mag W1) then 2025–2026 re-brightening; multi-band and multi-detector coherent.

**Dust size.** R_dust ≈ 0.089 pc matches DESI-calibrated Lyu+19.

**Disk timescales** (100 R_g, α = 0.05, H/R = 0.05): t_dyn ~ 1.5 d; t_th ~ 0.08 yr; t_front ~ 1.6 yr; t_visc ~ 32 yr. Year-scale fade favors a propagating front (or year-scale accretion change) over local thermal or viscous times at 100 R_g. The MIR lag is geometric light travel.

**Not claimed.** New AGN; 2026 spectroscopic CL confirmation; D3/D5 as sole drivers. NED/arXiv: no prior dedicated dust-lag or CL time-domain paper (8 NED catalog refs only).

---

## 7. Conclusions

DESI-calibrated Lyu+19-consistent W1 lag plus coherent SPHEREx multi-detector 2025–2026 re-brightening confirmed optically. Case study of dust reverberation and re-ignition in a known Sy1—not a discovery paper. A 2026 spectrum would be an upgrade (see `B3_SPECTRUM_REQUEST_NOTE.md`) but does not block submission.

---

## References

See `paper/rxj1747_letter.bib`.

## Figures

1. `paper1_fig1_multimission_lc.png`
2. `paper1_fig2_iccf_lag.png`
3. `paper1_fig3_difference_sed.png`
4. `paper1_fig4_aperture_ratios.png`
