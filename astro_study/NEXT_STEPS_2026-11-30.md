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

### A2. Rebuild the D1–D6 difference SED (one QA policy) — DONE 30 Nov

**Output:** `results/step9v_rxj1747_sed_table.json` + `.csv`

| Det | λ | n | ΔF (µJy) | SNR | stars ≥\|SNR\| | Flag |
|---|---|---|---|---|---|---|
| D1 | 0.97 | 6 | +62 | +2.46 | 7/1153 | PRIMARY |
| D2 | 1.35 | 6 | +111 | +4.09 | 1/1164 | PRIMARY |
| D3 | 2.00 | 2 | +281 | +6.81 | 0/1044 | SUPPORTIVE_FEW_PAIRS |
| D4 | 3.37 | 4 | +92 | +2.74 | 3/1112 | PRIMARY |
| D5 | 4.09 | 6 | +298 | +3.71 | 8/1150 | SUPPORTIVE_STAR_TAIL |
| D6 | 4.77 | 6 | +280 | +3.32 | **0/1121** | PRIMARY_LW |

Z_coh (D1–D4) = +8.05, all positive. Paper should quote D1/D2/D4 + D6; caveat D3 (2 pairs) and D5 (star tail).

### A3. Overlay ZTF/ALeRCE and SPHEREx D1 — DONE 30 Nov

**Output:** `results/step9w_rxj1747_optical_spx_overlay.json` + `.csv` (+ raw ALeRCE LCs)

- 1,447 ZTF detections (2018.53–2026.10) from `ZTF18aawihcn` + `ZTF25aceqzsh`
- Re-brightening 2024.5 → 2026.0: **g −0.41 mag**, **r −0.29 mag**
- SPHEREx D1 roll-locked: **−0.23 mag** (2025→2026)
- Direction and timescale agree; absolute mag systems differ (ZTF PSF vs SPHEREx aperture AB) — state that in the figure caption

### A4. Literature / SIMBAD bibliography for RX J1747 — DONE 30 Nov (services partially down)

**Output:** `results/step9x_rxj1747_literature.json`

- arXiv: no hits for exact object names; no dust-lag / CL-AGN paper found for this object
- SIMBAD TAP/script and NED TAP: unavailable / 400; ADS: needs token
- Fink: empty (earlier)
- **Verdict for paper:** no prior dedicated dust-reverberation lag paper found on arXiv for RX J1747.4+6626. Retry SIMBAD when CDS is back; do not claim “first ever mention” of the AGN itself (it is a known ROSAT Sy1)

---

## Phase B — paper draft (after A1–A4)

### B1. Four figures — DONE 30 Nov

**Script:** `scripts/step9y_rxj1747_paper_figures.py`  
**Outputs:** `figures/paper1_fig{1..4}_*.png` + `figures/paper1_figure_captions.json`  
**Raw NEOWISE archive:** `results/raw/neowise_rxj1747.json`

1. Multi-mission light curve (ZTF g/r + NEOWISE W1/W2 + SPHEREx D1/D4/D6).
2. ICCF lag (cubic-detrended W1) with Lyu+19 DESI prediction marked.
3. Roll-locked D1–D6 difference SED with SNR labels.
4. Aperture ratio panel (df5 vs df3 per detector).

### B2. Draft letter skeleton — DONE 30 Nov

**File:** `PAPER1_DRAFT_RXJ1747.md` (abstract + §§1–8 + figure list; A1 host/noise paragraph included in §5).

Remaining for a submission-ready draft: expand Discussion timescales (t_th / t_front numbers), polish prose, add references, retry SIMBAD.

### B3. Optional upgrade — NOTE WRITTEN 30 Nov (does not block submission)

**File:** `B3_SPECTRUM_REQUEST_NOTE.md` — request text + facilities for a 2026 spectrum (DESI is 2021 only). Submission can proceed without it.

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

## Status of Phase A (30 Nov)

| Item | Status |
|---|---|
| A1 aperture | Partly done — D1/D5/D6 nuclear-stable; D2/D4 caveat remains for text |
| A2 SED table | **Done** |
| A3 optical–D1 overlay | **Done** |
| A4 literature | **Done** (arXiv clean; SIMBAD still down) |

## Phase B polish — DONE 30 Nov

- Submission-candidate AASTeX Letter: `paper/rxj1747_letter.tex` + `paper/rxj1747_letter.bib`
- Markdown twin updated: `PAPER1_DRAFT_RXJ1747.md`
- B3 spectrum request note already written

## Suggested order for the next working session

1. Fill real author list / affiliations; compile on Overleaf or local AASTeX.
2. Retry SIMBAD when CDS is back.
3. Optionally send B3 spectrum request.
4. Final figure polish if a journal requests changes.

**Immediate next action:** author metadata + Overleaf compile / coauthor review.
