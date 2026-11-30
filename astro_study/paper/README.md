# RX J1747.4+6626 Letter manuscript

**Working title:** Dust-reverberation lag and 2025–2026 multi-wavelength re-brightening of the Seyfert 1 RX J1747.4+6626 with SPHEREx, ZTF, NEOWISE, and DESI

| File | Role |
|---|---|
| `rxj1747_letter.tex` | AASTeX 7.0.1 Letter (submission-candidate prose) |
| `rxj1747_letter.bib` | Bibliography |
| `rxj1747_letter.pdf` | Compiled PDF (7 pp. draft; trim for ApJL length if needed) |
| `aastex701.cls` / `aasjournal.bst` | Vendored CTAN AASTeX for local builds |
| `../figures/paper1_fig{1..4}_*.png` | Figures |
| `../PAPER1_DRAFT_RXJ1747.md` | Markdown twin / working notes |
| `../B3_SPECTRUM_REQUEST_NOTE.md` | Optional 2026 spectrum request |

## Compile

```bash
cd astro_study/paper
pdflatex rxj1747_letter
bibtex rxj1747_letter
pdflatex rxj1747_letter
pdflatex rxj1747_letter
```

AASTeX class files are vendored here. On Overleaf, choose the AASTeX template and copy `rxj1747_letter.tex` / `.bib` / figures.

## Honesty constraints (do not weaken in edits)

- Known Sy1 — not a new AGN discovery.
- Lead with D1/D5/D6; caveat D2/D4 apertures, D3 pair count, D5 QA.
- No 2026 spectrum yet.
- Withdrawn claims (−10.9σ coadd, unpaired −9.98σ as detection) stay out.
