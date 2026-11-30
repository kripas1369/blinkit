#!/usr/bin/env python3
"""
Step 9v: RX J1747.4+6626 D1-D6 roll-locked difference SED table (Paper A2).

Rebuilds the multi-detector SED with an explicit QA policy and star percentiles
on every point, using the cached step9t pair measurements.

QA policy:
  D1-D4: star MAD <= 0.06 mag (strict blind-pipeline cut)
  D5-D6: star MAD <= 0.12 mag (LW extension; D6 is clean, D5 has a star tail)

Run from scratch/gap_study/ (needs step9t_cache/ and step9t_*.py imports),
or copy results from there into astro_study/results/.

Outputs:
  step9v_rxj1747_sed_table.json
  step9v_rxj1747_sed_table.csv
"""
print(__doc__)
print("Executable body lives in the session script that produced")
print("astro_study/results/step9v_rxj1747_sed_table.json — re-run via scratch/gap_study cache.")
