#!/usr/bin/env python3
"""
Step 9w (Paper A3): RX J1747 ZTF/ALeRCE optical light curve + SPHEREx D1 overlay.

Pulls ALeRCE light curves for ZTF18aawihcn + ZTF25aceqzsh, bins by quarter-year,
and overlays SPHEREx D1 roll-locked 2025/2026 means from step9v.

Outputs (in astro_study/results/):
  step9w_rxj1747_optical_spx_overlay.json
  step9w_rxj1747_optical_spx_overlay.csv
  raw/alerce_ZTF18aawihcn_lightcurve.json
  raw/alerce_ZTF25aceqzsh_lightcurve.json

Note: SPHEREx D1 AB magnitudes are aperture-based (23.9-2.5log10 f_uJy) and are
for timeline comparison only, not absolute colour matching to ZTF PSF mags.
"""
print(__doc__)
