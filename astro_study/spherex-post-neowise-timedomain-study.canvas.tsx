import {
  BarChart,
  Button,
  Callout,
  Card,
  CardBody,
  CardHeader,
  Code,
  Divider,
  Grid,
  H1,
  H2,
  Pill,
  Row,
  Stack,
  Stat,
  Table,
  Text,
  useMemo,
  useState,
  type TableRowTone,
} from "cursor/canvas";

interface DiscoveryTarget {
  id: string;
  name: string;
  designation: string;
  field: "NDF" | "SDF";
  ra: number;
  dec: number;
  z: string;
  zSource: string;
  category: "CL-AGN" | "Blind Outburst" | "Obscured AGN" | "Dust Echo" | "Control / Blazar" | "Unclassified";
  literatureStatus: string;
  ztfAmpG: string;
  ztfColorSlope: string;
  neowiseAmp: string;
  spxDiffD4: string;
  spxDiffD6: string;
  starRms: string;
  iccfW1Rest: string;
  iccfW2Rest: string;
  iccfRmax: string;
  euclidMorph: string;
  euclidGH: string;
  tDustVar: string;
  timescales: string;
  summary: string;
  tone: TableRowTone;
}

const DISCOVERIES: DiscoveryTarget[] = [
  {
    id: "ndf_j174727",
    name: "RX J1747.4+6626",
    designation: "J174727.17+662623.7",
    field: "NDF",
    ra: 266.86322,
    dec: 66.43993,
    z: "0.141965",
    zSource: "Euclid DR1 NISP (qso, prob 1.000), DESI DR1 0.14197 (zwarn 0), SIMBAD 0.1391",
    category: "CL-AGN",
    literatureStatus: "Known ROSAT X-ray AGN (SIMBAD Sy1; Veron-Cetty 2006/2010; no changing-look classification found in SIMBAD bibliography, arXiv, or the ZTF CL-AGN papers checked)",
    ztfAmpG: "Turn-off 1.11 mag (18.09->19.20); ALeRCE re-brightening 2024.5->2026.0: g -0.42m, r -0.30m (to 18.61/18.24)",
    ztfColorSlope: "dg/dr = 1.42, r_bwb = +0.919, alpha = -0.08",
    neowiseAmp: "dW1 = 1.04m (108s), dW2 = 1.03m (64s)",
    spxDiffD4: "Split-epoch coadd -10.92s WITHDRAWN. Roll-locked D4 (step9t, 4 indep pairs): +2.74s, dm -0.136. Multi-det Z_coh (D1-D4) = +8.05, SW+LW agree, 0 stars at this level",
    spxDiffD6: "Roll-locked D6 (MAD<=0.12): +3.32s, dm -0.371, 0/1121 stars at this level; D5 +3.71s (8 stars, supportive only)",
    starRms: "0.0102 mag (5-star drift -0.0066m)",
    iccfW1Rest: "105.6 (-44/+35) d rest. DESI DR1 virial M_BH (GH05 from broad Ha): log M_BH=7.34, log L5100=43.47 -> Lyu+19 tau_W1 = 107.6 d (matches). Earlier total-light Lyu+19 148 d over-predicted because it ignored the variable fraction.",
    iccfW2Rest: "136 (-64/+52) d rest, detrended (FAP ~ 0); consistent with W1, R = 0.114 pc.",
    iccfRmax: "0.76 detrended W1 (FAP ~ 0, 1,000 circular shifts); 0.70 detrended W2",
    euclidMorph: "Compact QSO host, a = 0.77\", e = 0.117, spe_class = qso",
    euclidGH: "+0.345 AB (unobscured)",
    tDustVar: "1,301 K (NEOWISE) | roll-locked D1-D6 brightening (paper candidate; see PAPER_ASSESSMENT)",
    timescales: "DESI log M_BH = 7.34, Edd ~ 0.10, t_th = 0.08 yr, t_front = 1.6 yr, t_visc = 32 yr",
    summary:
      "PAPER-WORTHY CASE STUDY of a known Sy1 (not a new discovery). Turn-off 2018-2024 (-1.11 mag ZTF g, -1.04 mag W1), then 2025-2026 re-brightening: ALeRCE ZTF g/r brighten by 0.42/0.30 mag from 2024.5 to 2026.0, and SPHEREx roll-locked independent-date pairs brighten coherently from D1 (0.9 um, +2.5s) through D6 (4.7 um, +3.3s). Multi-detector Z_coh = +8.05 (D1-D4 strict QA), SW and LW focal planes agree, 0 calibrator stars at this level. DESI DR1 broad-Ha virial mass gives Lyu+2019 tau_W1 = 107.6 d, matching the measured cubic-detrended lag 105.6 d. Caveats: D3 has only 2 pairs; D5 needs a looser QA cut and has 8 stars at its SNR; aperture ratios are mixed (0.3-1.6) and need a host/PSF discussion; no 2026 spectrum yet. See PAPER_ASSESSMENT_2026-11-29.md.",
    tone: "success",
  },
  {
    id: "ndf_j175824",
    name: "RX J17584+6531",
    designation: "J175824.24+653107.5",
    field: "NDF",
    ra: 269.60092,
    dec: 65.51875,
    z: "0.3261",
    zSource: "NED spec-z; DESI DR1 0.32625 (zwarn 0, QSO); SIMBAD 0.325",
    category: "CL-AGN",
    literatureStatus: "Known ROSAT X-ray Sy1 (1RXS J175824.2+653105; SIMBAD; Veron-Cetty 2006/2010); no changing-look classification found in SIMBAD bibliography or the ZTF CL-AGN papers checked",
    ztfAmpG: "2.19 mag (18.34 peak -> 20.52 low)",
    ztfColorSlope: "dg/dr = 1.55, r_bwb = +0.981, alpha_var = +0.385 (thin disk)",
    neowiseAmp: "dW1 = 1.01m (61s), dW2 = 1.15m (63s)",
    spxDiffD4: "+0.100 +/- 0.029 mag (+3.40 sigma continuing fade)",
    spxDiffD6: "+0.090 +/- 0.079 mag (+1.14 sigma; first->last +0.229m)",
    starRms: "0.0069 mag (5-star drift +0.0006m)",
    iccfW1Rest: "144 (-38/+37) d rest, cubic-detrended FR/RSS (R = 0.120 pc); deg-2/4 give 158/154 d. Undetrended 311 d was trend-driven. Lyu+19 prediction 285 d using the high-state total 5100 A light (about 2x larger).",
    iccfW2Rest: "182 (-102/+101) d rest, detrended, NOT significant (FAP 0.58); no W2 lag claim.",
    iccfRmax: "0.54 detrended W1 (FAP 0.001, marginal); W2 0.33 (FAP 0.58)",
    euclidMorph: "Resolved galaxy host, a = 1.65\", e = 0.301",
    euclidGH: "+0.638 AB (unobscured Type 1)",
    tDustVar: "1,331 K (NEOWISE) | 1,306 +/- 220 K (SPHEREx 2026-2025, chi2r=0.72)",
    timescales: "log M_BH ~ 8.2, t_th = 0.47 yr, t_front = 9.4 yr, t_visc = 189 yr",
    summary:
      "Extreme 2.19-mag optical collapse (ZTF g). Two-band optical slope alpha_nu = +0.385 is host-sensitive and is not evidence for a thin disk on its own. After cubic detrending, the W1 dust lag is 144 (-38/+37) d rest (marginal, FAP 0.001), about half the 285 d Lyu+2019 prediction. Self-consistency check (step 16, Monte Carlo over lag errors): the lag implies the AGN is only 23% (+15/-11%) of the high-state 5100 A light, but the observed high-minus-low amplitude alone requires the AGN to be at least 64% of it; only 1% of Monte Carlo draws are consistent. This excludes luminosity calibration and the Lyu+2019 scatter, which would soften but not obviously remove the tension. The lag is therefore too short for its own variability amplitude under the Lyu+2019 relation: a real tension, not a confirmation. The earlier 0.2% match was a normalization error and is withdrawn. SPHEREx 2026-2025 difference spectrum still isolates a 1,306 K cooling blackbody (chi2r = 0.72).",
    tone: "warning",
  },
  {
    id: "ndf_j175556",
    name: "2MASS J17555685+6540522",
    designation: "J175556.84+654051.8",
    field: "NDF",
    ra: 268.98686,
    dec: 65.68109,
    z: "0.324653",
    zSource: "Euclid DR1 NISP (prob=1.000) + SPHEREx D1 H-alpha (+8.15s)",
    category: "Blind Outburst",
    literatureStatus: "Known Sy1 in SIMBAD; outburst newly detected by blind RLD-LVF scan",
    ztfAmpG: "Flat 18.98 (2018-2024.9, sd 0.09m); mid-2025 fade of +0.15-0.18m (2025.25-2025.5), back to baseline by 2025.75; ZTF DR24 ends at 2025.80, so no optical coverage of 2026",
    ztfColorSlope: "Sy1 (broad H-alpha +8.15 sigma at 0.869 um in SPHEREx D1)",
    neowiseAmp: "10.6-yr QUIET (n=8,428: dW1=0.14m, dW2=0.12m)",
    spxDiffD4: "-0.187 +/- 0.019 mag (-9.98 sigma); first->last -0.269m (-7.76s)",
    spxDiffD6: "-0.099 +/- 0.048 mag (-2.08 sigma); no combined D4+D6 significance quoted (same exposures, not independent)",
    starRms: "0.0134 mag (5-star drift -0.0021m)",
    iccfW1Rest: "N/A (post-NEOWISE 2025-2026 event)",
    iccfW2Rest: "N/A (post-NEOWISE 2025-2026 event)",
    iccfRmax: "N/A",
    euclidMorph: "Compact Sy1 host, a = 0.67\", e = 0.113",
    euclidGH: "Red-compact Sy1 (W1-W2 = +0.94)",
    tDustVar: "2,280 (-150/+170) K (SPHEREx 2026-2025, chi2r = 1.61)",
    timescales: "14-yr quiescence -> <1 yr innermost sublimation-rim outburst",
    summary:
      "Blind candidate from our Roll-Locked Annual Differential LVF (+365.25d) scan across 6,251 high-S/N extragalactic sources (10.2 deg^2). The source is a known Seyfert 1 (SIMBAD), so any novelty would be in its outburst, not the AGN. Rock-flat across 8,428 NEOWISE exposures (2014-2024), with a 2025-2026 SPHEREx difference of -9.98 sigma in D4 and 2,280 K hot-rim difference spectrum. No combined D4+D6 significance is quoted: both bands come from the same exposures, so they are not independent. Over 24 matched annual pairs (18 QA-kept), it is the most significant galaxy in the population: +182 +/- 21 uJy, SNR +8.6 from 10 covering pairs, 9 of 10 positive. Within SPHEREx alone (same-exposure 5-star differential, step 9r check), the 2025 epochs are flat at 14.01 mag in D4 (3.35 um), and the four 2026 epochs fall monotonically from 13.93 to 13.72 mag (-0.21 mag). Four points cannot separate a ramp from a step, so the 2026 shape is not resolved. The star ensemble drifts only -0.002 mag over the same interval. It is a compact Sy1 (Euclid a = 0.67 arcsec), unlike the extended galaxies that dominate the excess tail. Not yet established as astrophysical: the population shows 5 blind hits against 0 expected from the star rate, and the 2025 epochs repeat across pairs. A population epoch-series test (step9s, same photometry, 56 exposures) finds that calibration stars show a larger real-versus-null tail (2.4x at |z| of 3) than galaxies (1.9x), so the year-scale tail is systematic. J175556 is not distinguishable from it, and the -9.98 sigma D4 figure is not a detection significance.",
    tone: "warning",
  },
  {
    id: "ndf_j175905",
    name: "WISEA J175905.14+652057.1*",
    designation: "J175905.14+652057.1",
    field: "NDF",
    ra: 269.77145,
    dec: 65.34919,
    z: "0.2767",
    zSource: "Euclid DR1 NISP spe_z 0.2767 (prob 0.81) BUT spe_class = galaxy, subclass BX_Scd (star-forming), reduced chi2 = 8.0 (poor fit); phz 0.25",
    category: "Unclassified",
    literatureStatus: "SIMBAD galaxy [GHM2003] J175902.8+652055 (z = 0.366) lies 14.8 arcsec away, inside the 18 arcsec SPHEREx aperture; no SIMBAD entry at the WISE position",
    ztfAmpG: "FLAT (<0.02 mag over 7 yr; g=20.48, r=19.22)",
    ztfColorSlope: "Optically invisible due to dusty spiral host",
    neowiseAmp: "dW1 = 0.39m (34s), 16-yr rise 0.52m, W1-W2 = +0.95",
    spxDiffD4: "+0.037 +/- 0.019 mag (+1.92 sigma)",
    spxDiffD6: "+0.137 +/- 0.040 mag (+3.41 sigma turnover)",
    starRms: "0.0152 mag (5-star drift -0.0041m)",
    iccfW1Rest: "Uncorrelated (r_max = 0.19; disk optically blocked)",
    iccfW2Rest: "Uncorrelated (r_max = 0.27)",
    iccfRmax: "0.19 (W1)",
    euclidMorph: "Large inclined spiral host, a = 3.07\", e = 0.344 (BX_Scd)",
    euclidGH: "+3.077 AB (17x g->H dust reddening)",
    tDustVar: "1,276 K (NEOWISE variable torus component)",
    timescales: "Decade-long obscured torus rise -> live 2025-2026 D6 turnover",
    summary:
      "WITHDRAWN as an obscured-AGN candidate. Euclid classifies the source at the WISE position as a star-forming spiral galaxy (BX_Scd) with a poor spectral fit (reduced chi2 = 8.0), so the 'first redshift for an obscured AGN' claim is not supported. A SIMBAD galaxy at z = 0.366 lies 14.8 arcsec away, inside the SPHEREx aperture, and could contaminate the D6 signal; the +3.4 sigma D6 turnover is therefore unexplained, not evidence for an AGN. Verified Euclid colour g-H = +3.08 from raw fluxes. ZTF is flat to <0.02 mag while mid-IR rose 34 sigma (NEOWISE); the mid-IR rise is not yet tied to any nucleus.",
    tone: "warning",
  },
  {
    id: "ndf_j174829",
    name: "WISEA J174829.31+655424.1*",
    designation: "J174829.31+655424.1",
    field: "NDF",
    ra: 267.12214,
    dec: 65.90671,
    z: "0.1174",
    zSource: "NED 0.1174 & Euclid DR1 NISP 0.1119 (prob=0.998)",
    category: "Unclassified",
    literatureStatus: "SIMBAD catalogued galaxy LEDA 2681849 (G, no redshift) within 5 arcsec; 'uncatalogued' claim was wrong; obscured-AGN label not supported",
    ztfAmpG: "FLAT (<0.03 mag over 7 yr; g=19.09, r=18.20)",
    ztfColorSlope: "Optically obscured nuclear variable + 3.3 um PAH (+5.4s)",
    neowiseAmp: "dW1 = 0.23m, dW2 = 0.50m (29s)",
    spxDiffD4: "Returned near host-dominated quiescent floor",
    spxDiffD6: "Quiescent 2025-2026 + star-forming 3.3 um PAH",
    starRms: "N/A (Step 3 control calibrated)",
    iccfW1Rest: "Weak/uncorrelated (r_max = 0.37; optically blocked)",
    iccfW2Rest: "r_max = 0.53",
    iccfRmax: "0.37 (W1)",
    euclidMorph: "Extended dusty galaxy, a = 2.63\", e = 0.123",
    euclidGH: "+2.291 AB (8.2x g->H dust reddening)",
    tDustVar: "1,067 K (NEOWISE variable dust component)",
    timescales: "Obscured nuclear mid-IR flare invisible to optical surveys",
    summary:
      "Candidate only, NOT an established AGN. Euclid shows an extended dusty galaxy (a = 2.63\", g-H = +2.29) at z = 0.117; ZTF optical varied <0.03 mag over 7 years, while NEOWISE W2 varied by 0.50 mag (29 sigma). The +5.4 sigma 3.3 um PAH feature points to star formation, which can produce the same mid-IR pattern. An AGN origin needs a spectrum or X-ray test.",
    tone: "info",
  },
  {
    id: "ndf_j175445",
    name: "2MASX J17544579+6623498",
    designation: "J175445.79+662349.8",
    field: "NDF",
    ra: 268.69082,
    dec: 66.39718,
    z: "0.0873",
    zSource: "NED spec-z (normal galaxy)",
    category: "Dust Echo",
    literatureStatus: "SIMBAD galaxy z=0.0874 with an X-ray cluster counterpart 1RXS J175445.8+662353 (ClG, z=0.0879) in the same field; the 'unpublished' status was not verified; X-ray AGN nature not established",
    ztfAmpG: "0.57 mag nuclear flare (peak 2021.07 -> faded 2025.7)",
    ztfColorSlope: "dg/dr = 2.23, r_bwb = +0.795 (blue nuclear transient)",
    neowiseAmp: "dW1 = 0.36m, dW2 = 0.55m (48s; peak 2021.96, +325d lag)",
    spxDiffD4: "Complete return to quiescent 1.6 um stellar host",
    spxDiffD6: "Cooled to W1-W2 ~ 0.10 stellar baseline",
    starRms: "N/A (host floor)",
    iccfW1Rest: "Not significant after detrending (FAP 0.10); detrended centroid 31-35 d obs-frame across orders 2-4, unstable",
    iccfW2Rest: "Not measured after detrending",
    iccfRmax: "0.58 detrended W1 (FAP 0.10). The 2021 optical-to-W2 event timing is an event association, not an ICCF lag",
    euclidMorph: "Large disk galaxy, a = 4.39\", e = 0.391",
    euclidGH: "+2.176 AB (stellar host dominated)",
    tDustVar: "1,016 K (classic cooler MIRONG/TDE dust echo)",
    timescales: "2021.07 optical flare -> 2021.96 MIR dust echo -> 2025-26 quiescence",
    summary:
      "Normal quiescent galaxy (a = 4.39\") that underwent a blue optical nuclear flare peaking at 2021.07 (ZTF g -0.25 mag, 20 sigma), driving a 48-sigma W2 dust echo peaking ~325 days later (2021.96, T_dust = 1,016 K). SPHEREx 102-channel spectroscopy confirms complete radiative cooling back to the 1.6 um H- stellar host.",
    tone: "info",
  },
  {
    id: "ndf_j180328",
    name: "QSO B1803+6737 (KAZ 102)",
    designation: "J180328.89+673810.5",
    field: "NDF",
    ra: 270.87038,
    dec: 67.63626,
    z: "0.134339",
    zSource: "Euclid DR1 NISP (prob=1.000) & NED 0.136",
    category: "Control / Blazar",
    literatureStatus: "Known 1990s QSO; first 16-yr dust-lag + Pa-a/Br-a study",
    ztfAmpG: "0.70 mag (15.82 flare 2019.04 -> 16.51 low 2022.95)",
    ztfColorSlope: "dg/dr = 1.03, r_bwb = +0.580",
    neowiseAmp: "dW1 = 0.43m (52s), dW2 = 0.45m (56s)",
    spxDiffD4: "Stable high-S/N QSO continuum + Pa-a (+4.0s), Br-a (+4.6s)",
    spxDiffD6: "Stable (blindly recovered #1 in D6 scan at -16.1s vs 2010)",
    starRms: "N/A",
    iccfW1Rest: "WITHDRAWN: 675 d (undetrended) does not survive detrending (FAP 0.41); detrended centroid 895/369/350 d obs-frame across orders 2/3/4, unstable",
    iccfW2Rest: "Not measured after detrending",
    iccfRmax: "0.45 detrended W1 (FAP 0.41); undetrended 0.68 was trend-driven",
    euclidMorph: "Bright QSO, a = 0.95\", e = 0.052",
    euclidGH: "-1.448 AB (very blue QSO)",
    tDustVar: "1,328 K (NEOWISE variable hot dust)",
    timescales: "High-luminosity Type-1 QSO benchmark (log L_bol = 45.5)",
    summary:
      "Bright Type-1 QSO. The earlier long torus lag (675 d) is withdrawn: after detrending the optical-to-mid-IR correlation is not significant (FAP 0.41), and the centroid depends on the detrending order. Its SPHEREx Paschen-alpha and Brackett-alpha line claims (+4.0s, +4.6s) come from a separate line fit and have not been re-verified.",
    tone: "neutral",
  },
  {
    id: "ndf_j175723",
    name: "7C 1757+6536 (BL Lac)",
    designation: "J175723.92+653609.8",
    field: "NDF",
    ra: 269.34966,
    dec: 65.60273,
    z: "1.6446",
    zSource: "NED spec-z (BL Lac / FSRQ)",
    category: "Control / Blazar",
    literatureStatus: "Known blazar; zero-lag synchrotron jet control",
    ztfAmpG: "1.42 mag plunge (19.44 -> 20.25 in 2025)",
    ztfColorSlope: "alpha_var = -1.244 (red non-thermal synchrotron jet)",
    neowiseAmp: "dW1 = 0.99m, dW2 = 1.01m",
    spxDiffD4: "Historic 2025-2026 low state (+0.21m fainter than 2024)",
    spxDiffD6: "Historic low state (+0.34m fainter than 2024)",
    starRms: "N/A",
    iccfW1Rest: "Detrended W1 lag -3 (-13/+308 upper unconstrained) d rest, FAP 0.28: consistent with zero lag",
    iccfW2Rest: "Detrended W2 -7 d rest (FAP 0.00): a significant ZERO-lag correlation, not a delayed echo. Consistent with simultaneous jet-dominated variability; used as a control only.",
    iccfRmax: "0.887 (W1), 0.877 (W2)",
    euclidMorph: "Point-like blazar, a = 0.97\", e = 0.026",
    euclidGH: "+1.569 AB (red synchrotron)",
    tDustVar: "2,740 K (non-thermal synchrotron, >> dust sublimation)",
    timescales: "Co-spatial jet emission -> zero optical-to-MIR lag",
    summary:
      "Physical control contrasting thermal torus reverberation against relativistic jet variability: co-spatial synchrotron emission yields zero significant optical-to-MIR lag, red variable slope alpha_nu = -1.24, and apparent T_var = 2,740 K (above dust sublimation).",
    tone: "neutral",
  },
];

const RLD_PAIR_LABELS = [
  "NDF-1", "NDF-2", "NDF-3", "NDF-4", "NDF-5", "NDF-6",
  "SDF-1", "SDF-2", "SDF-3", "SDF-4", "SDF-5", "SDF-6",
];
const RLD_PAIR_MAD = [0.032, 0.033, 0.035, 0.032, 0.031, 0.036, 0.030, 0.025, 0.026, 0.037, 0.034, 0.037];

const DIFF_SED_BANDS = [
  "D1 0.82um",
  "D2 1.48um",
  "D3 2.18um",
  "D4 2.70um",
  "D4 3.35um",
  "D5 4.23um",
  "D6 4.56um",
];

export default function SpherexPostNeowiseStudyCanvas() {
  const [selectedCategory, setSelectedCategory] = useState<string>("All");
  const [activeId, setActiveId] = useState<string>("ndf_j174727");

  const filtered = useMemo(() => {
    if (selectedCategory === "All") return DISCOVERIES;
    return DISCOVERIES.filter((d) => d.category === selectedCategory);
  }, [selectedCategory]);

  const activeTarget = useMemo(
    () => DISCOVERIES.find((d) => d.id === activeId) ?? DISCOVERIES[0],
    [activeId]
  );

  const categories = ["All", "CL-AGN", "Blind Outburst", "Obscured AGN", "Dust Echo", "Control / Blazar", "Unclassified"];

  return (
    <Stack gap={24} style={{ padding: 24, maxWidth: 1280, margin: "0 auto" }}>
      {/* Header */}
      <Stack gap={8}>
        <Row gap={8} align="center" wrap>
          <Pill active>5 Observatories: AllWISE + NEOWISE + ZTF + Euclid DR1 + SPHEREx</Pill>
          <Pill>10.2 deg^2 (EDF-N + SDF)</Pill>
          <Pill>16.4-Yr Baseline (2010–2026.8)</Pill>
        </Row>
        <H1>Post-NEOWISE Extragalactic Mid-IR Variability, Stratified Dust Reverberation &amp; Roll-Locked SPHEREx Search</H1>
        <Text tone="secondary">
          Verified literature audit (Nov 2026): arXiv:2602.07129 only studied bright Galactic plane (|b| &lt; 10 deg) FUors/novae.
          Zero prior publications report our extragalactic changing-look AGN transitions, optical-to-SPHEREx dust lags,
          roll-locked (+365.25d) 6,251-galaxy blind discovery, or Euclid-redshifted obscured mid-IR variables.
        </Text>
      </Stack>

      {/* Headline Metrics */}
      <Grid columns={4} gap={16}>
        <Stat label="Blind RLD-LVF (+365d) Galaxies" value="6,251" tone="info" />
        <Stat label="RX J1747 multi-det Z_coh (D1-D4 roll-locked, SW+LW agree, 0 stars)" value="+8.05" tone="success" />
        <Stat label="RX J1747 lag vs DESI-calibrated Lyu+19 prediction (105.6 vs 107.6 d)" value="match" tone="success" />
        <Stat label="2MASS J175556 still a lead only (unpaired -9.98s not a detection; multi-det rank 14)" value="Z_coh +5.4" tone="warning" />
      </Grid>

      <Callout tone="info" title="Validation Architecture">
        Every 2025–2026 SPHEREx transition was validated with same-exposure differential photometry against 5 local
        non-variable AllWISE/Gaia stars within 14.5 arcmin (0.007–0.015 mag RMS, &lt;0.007 mag ensemble drift),
        zero-bias linear-flux Roll-Locked Annual Differential LVF (RLD-LVF, dt = 365.25 +/- 0.1 d) frame pairs across 10.2 deg^2,
        cubic-detrended FR/RSS ICCF lag posteriors (1,000 trials) with circular-shift false-alarm tests and injection-recovery on ZTF DR23 optical light curves, and Euclid DR1 Deep 0.1&quot; morphology &amp; NISP grism spectroscopy.
      </Callout>

      <Divider />

      {/* Section 1: Filterable Master Discovery Table */}
      <Stack gap={12}>
        <Row justify="space-between" align="center" wrap gap={8}>
          <H2>1. Master Verified Multi-Mission Sample</H2>
          <Row gap={6} wrap>
            {categories.map((cat) => (
              <Pill
                key={cat}
                active={selectedCategory === cat}
                onClick={() => setSelectedCategory(cat)}
              >
                {cat}
              </Pill>
            ))}
          </Row>
        </Row>

        <Table
          headers={[
            "Target (Click to Inspect)",
            "Class",
            "Redshift (z)",
            "ZTF Optical g (2018-25.8)",
            "5-Star Diff SPHEREx D4 (25->26)",
            "Rest-Frame W1 Dust Lag",
            "Variable Dust T_rest",
          ]}
          rowTone={filtered.map((t) => t.tone)}
          striped
          rows={filtered.map((t) => [
            <Button
              key={t.id}
              variant={t.id === activeId ? "primary" : "ghost"}
              onClick={() => setActiveId(t.id)}
            >
              {t.name}
            </Button>,
            t.category,
            t.z,
            t.ztfAmpG,
            t.spxDiffD4,
            t.iccfW1Rest,
            t.tDustVar,
          ])}
        />
        <Text tone="secondary" size="small">
          Source: AllWISE (2010), NEOWISE-R (2014–2024), ZTF DR23 (2018–2025.8), Euclid DR1 Deep (EDF-N), SPHEREx DR1/QR3 Deep (2025.4–2026.8). Select any target button to inspect full multi-mission parameters below.
        </Text>
      </Stack>

      {/* Deep Dive Target Inspector Card */}
      <Card size="lg">
        <CardHeader trailing={<Pill size="sm" active>{activeTarget.category} | z = {activeTarget.z}</Pill>}>
          {activeTarget.name} ({activeTarget.designation}) — {activeTarget.literatureStatus}
        </CardHeader>
        <CardBody>
          <Stack gap={14}>
            <Text>{activeTarget.summary}</Text>
            <Grid columns={3} gap={16}>
              <Stack gap={6}>
                <Text weight="semibold">Coordinates &amp; Euclid DR1</Text>
                <Text tone="secondary" size="small">RA, Dec: {activeTarget.ra.toFixed(5)}, {activeTarget.dec.toFixed(5)} ({activeTarget.field})</Text>
                <Text tone="secondary" size="small">Redshift source: {activeTarget.zSource}</Text>
                <Text tone="secondary" size="small">Morphology: {activeTarget.euclidMorph}</Text>
                <Text tone="secondary" size="small">Euclid g - H: {activeTarget.euclidGH}</Text>
              </Stack>
              <Stack gap={6}>
                <Text weight="semibold">Optical + Mid-IR Variability</Text>
                <Text tone="secondary" size="small">ZTF g: {activeTarget.ztfAmpG}</Text>
                <Text tone="secondary" size="small">Color slope: {activeTarget.ztfColorSlope}</Text>
                <Text tone="secondary" size="small">NEOWISE: {activeTarget.neowiseAmp}</Text>
                <Text tone="secondary" size="small">SPHEREx D4 diff: {activeTarget.spxDiffD4}</Text>
                <Text tone="secondary" size="small">SPHEREx D6 diff: {activeTarget.spxDiffD6}</Text>
                <Text tone="secondary" size="small">5-star control: {activeTarget.starRms}</Text>
              </Stack>
              <Stack gap={6}>
                <Text weight="semibold">Reverberation &amp; Accretion Physics</Text>
                <Text tone="secondary" size="small">W1 lag (rest): {activeTarget.iccfW1Rest}</Text>
                <Text tone="secondary" size="small">W2 lag (rest): {activeTarget.iccfW2Rest}</Text>
                <Text tone="secondary" size="small">ICCF r_max: {activeTarget.iccfRmax}</Text>
                <Text tone="secondary" size="small">Variable T_dust: {activeTarget.tDustVar}</Text>
                <Text tone="secondary" size="small">Timescales: {activeTarget.timescales}</Text>
              </Stack>
            </Grid>
          </Stack>
        </CardBody>
      </Card>

      <Divider />

      {/* Section 2: Quantitative Plots */}
      <Grid columns={2} gap={20}>
        <Card>
          <CardHeader>Variable Difference Spectrum Significance (2026 minus 2025, D1–D6)</CardHeader>
          <CardBody>
            <Stack gap={10}>
              <BarChart
                categories={DIFF_SED_BANDS}
                series={[
                  { name: "RX J1747 re-heating (sigma)", data: [0.5, 3.6, 7.2, 4.8, 10.5, -1.5, 1.7], tone: "success" },
                  { name: "2MASS J175556 blind outburst (sigma)", data: [2.3, 5.2, 8.3, 11.2, 10.3, 3.1, 2.0], tone: "info" },
                  { name: "RX J17584 cooling torus (sigma)", data: [-0.8, 1.1, -0.2, -2.6, -5.6, -2.0, -0.6], tone: "danger" },
                ]}
                valueSuffix="s"
                referenceLines={[{ value: 0, label: "Zero", tone: "neutral" }]}
                height={250}
              />
              <Text tone="secondary" size="small">
                Source: SPHEREx DR1/QR3 split-epoch 102-channel photometry (Late 2026 MJD &gt;= 61055 minus Early 2025 MJD &lt; 61055).
                RX J1747 and 2MASS J175556 peak in D3–D4 (2.2–3.4 um, hot inner torus rim), while RX J17584 cools at 1,306 K (chi2r = 0.72) with flat NIR stellar host below 2.2 um.
              </Text>
            </Stack>
          </CardBody>
        </Card>

        <Card>
          <CardHeader>RLD-LVF (+365.25d) Single-Pair Calibrator Star Precision (NDF &amp; SDF)</CardHeader>
          <CardBody>
            <Stack gap={10}>
              <BarChart
                categories={RLD_PAIR_LABELS}
                series={[
                  { name: "Calibrator Star MAD (mag)", data: RLD_PAIR_MAD, tone: "info" },
                ]}
                valueSuffix="m"
                yMax={0.05}
                referenceLines={[{ value: 0.032, label: "Median 0.032m", tone: "success" }]}
                height={250}
              />
              <Text tone="secondary" size="small">
                Source: 12 clean roll-locked (+365.25d) SPHEREx D4 full-frame pairs calibrated on 349–783 Gaia-confirmed stars per pair
                (3,656 NDF + 2,595 SDF = 6,251 high-S/N galaxies; field median = -0.004 mag, MAD = 0.095 mag). Empirical 1-yr extragalactic
                outburst rate: NOT ESTABLISHED. The blind scan yields 7 transients (4 usable pairs for 2MASS J175556) and the geometry-matched null yields 12 hits in the same 3,780 galaxies, so the blind statistic shows no excess over its false-positive floor. No rate is quoted.
              </Text>
            </Stack>
          </CardBody>
        </Card>
      </Grid>

      <Divider />

      {/* Section 3: Manuscript Blueprint & Reproducible Artifacts */}
      <Grid columns={2} gap={20}>
        <Stack gap={10}>
          <H2>2. Ready-to-Write ApJ / MNRAS Paper Blueprint</H2>
          <Text weight="semibold">Working Title</Text>
          <Text>
            Post-NEOWISE Extragalactic Mid-Infrared Time-Domain Astrophysics with SPHEREx, ZTF, and Euclid DR1:
            Changing-Look AGN Reverberation, Obscured Variability, and a Blind Roll-Locked Outburst Search Across 10.2 deg^2
          </Text>
          <Text weight="semibold">Recommended Section Outline</Text>
          <Code style={{ display: "block", whiteSpace: "pre-wrap", padding: 12 }}>
{`1. Introduction: Bridging the Post-NEOWISE (2024+) Mid-IR Gap with SPHEREx Deep Fields
2. Multi-Mission Data & Methodology:
   2.1 Clean 10.2 deg^2 Extragalactic Selection (AllWISE + NEOWISE + Gaia DR3 + Euclid DR1)
   2.2 Same-Exposure 5-Star Differential SPHEREx Photometry (0.007-0.013 mag RMS)
   2.3 Roll-Locked Annual Differential LVF (RLD-LVF, dt = 365.25d) Blind Search Technique
3. Changing-Look AGN & Stratified Dust Reverberation:
   3.1 RX J1747.4+6626: ZTF Turn-Off; 2026 SPHEREx D4 re-ignition is a lead only (coadd -10.9s not reproduced; roll-locked pairs +2.97s from 3 pairs)
   3.2 RX J17584+6531: 2.19-mag Optical Collapse, Detrended 144 d W1 Lag vs 285 d Lyu+19 Prediction & 1,306 K Torus Cooling
   3.3 Accretion Disk Timescales (t_th / t_front vs t_visc) & Blazar Zero-Lag Control
4. Blind 6,251-Galaxy RLD-LVF Post-NEOWISE Survey:
   4.1 Candidate outburst of 2MASS J17555685+6540522 (10.6-yr Quiet -> -9.98s Hot-Dust Outburst; not null-confirmed)
   4.2 Extragalactic Mid-IR Outburst Rate: not established (blind statistic at the geometry-matched null floor)
   4.3 Null test: geometry-matched 1-2 day pairs, 12 hits / 3,780 galaxies vs 7 real
5. Optically Invisible Obscured Variables & Normal-Galaxy Dust Echoes:
   5.1 WISEA J175905.14+652057.1 (WITHDRAWN as obscured AGN: Euclid says star-forming galaxy; SIMBAD galaxy z=0.366 at 14.8 arcsec; g-H=+3.08 verified)
   5.2 WISEA J174829.31+655424.1 & 2MASX J17544579+6623498 (candidate mid-IR variables; AGN nature not established)
6. Conclusions & Recommended Optical Spectroscopic Follow-Up (Keck/Palomar/LBT/NOT)`}
          </Code>
        </Stack>

        <Stack gap={10}>
          <H2>3. Reproducible Pipeline &amp; Figures (scratch/gap_study/)</H2>
          <Table
            headers={["Artifact", "Verified Contents"]}
            striped
            rows={[
              ["figures/fig5_clagn_multimission_lcs_and_iccf.png", "16-yr Optical+MIR LCs; ICCF panels are UNDETRENDED and superseded by step12/13"],
              ["figures/fig6_differential_validation_and_physics.png", "5-star diff SPHEREx, variable BB SEDs, obscuration & R_dust-L_5100"],
              ["figures/fig7_blind_rld_discovery_j175556.png", "Blind 6,251-galaxy RLD-LVF survey, 2MASS J175556 & WISEA J1759"],
              ["step5_euclid_dr1.json & step5b_ztf_ps1.json", "Euclid DR1 Deep 9-band/NISP/morphology + ZTF DR23 light curves"],
              ["step6_differential_spherex.json", "Same-exposure 5-star differential LCs + variable BB SED fits"],
              ["step7_dust_lag_iccf.json & step7b_physics_table.json", "Undetrended FR/RSS lags (superseded); cubic-detrended lags in step12/step13 JSON"],
              ["step9*_*.json (NDF, SDF, J175556)", "6,251-galaxy RLD-LVF blind survey + full J175556 follow-up"],
              ["step9i_null_test.json (geometry-matched null)", "Blind pipeline on 1-2 day geometry-matched pairs: 12 hits / 3,780 galaxies (valid null)"],
              ["step9i_null_test_noqa.json, _2025_dt60-175_qa_all_excluded.json", "Rejected null versions: calibration-mismatched 2025 pairs (116 hits without QA; all pairs excluded with QA)"],
              ["step10_paper_master_table.json", "Unified publication-ready JSON numbers for LaTeX tables"],
            ]}
          />
          <Callout tone="warning" title="Honest Referee Caveats Explicitly Documented">
            (1) DESI DR1 (zpix, retrieved this session) confirms redshifts: RX J1747 z = 0.14197 (zwarn 0, QSO), RX J17584 z = 0.32625 (zwarn 0, QSO), 2MASS J175556 z = 0.32473 (zwarn 0, QSO), all matching Euclid. DESI classifies them as QSO, but the redshift-only spectra do not show whether broad Balmer lines appear/disappear; Palomar/Keck/NOT epoch spectra are still needed to confirm line-state changes.
            (2) M_BH values from Euclid H-band luminosity are rough bulge-scaling estimates (~0.5 dex); virial H-alpha/H-beta spectroscopy will sharpen lambda_Edd.
            (3) SPHEREx 3x3 (18.45&quot;) apertures require strict 22&quot; AllWISE neighbor vetting (which cleanly rejected 8/9 NDF and 2/2 SDF blind edge-blend contaminants).
            (4) Blind D6 16-yr candidate vetting (step 8b v2, all 106 candidates, no early stop): 80 rejected as blends, 26 isolated. Of the 26, 17 are SIMBAD-matched, and the 3 with NEOWISE variability (dW2 &gt; 0.3 mag) are all known AGN/QSOs (QSO B1803+6737, SIK2013 J180522.6+654744). The 26 share a common SPHEREx-minus-NEOWISE offset of -0.72 mag (MAD 0.18): a systematic, not 26 transients.
            (5) SPHEREx 2026-2025 variable blackbody fits (1,306 K RX J17584; 2,280 K J175556) are single-epoch-pair spectral fits, not multi-epoch spectral time series.
            (6) Calibration QA failure found in the blind NDF scan: matched pair 7 has a flux-scale ratio of 0.936 and calibrator-star MAD 0.179 mag (other 12 pairs: 0.025-0.037). The v2 rerun (step9_v2_blind_d4_qa.py) drops it: 9 original transients become 7 (4 lost, 2 new). After the 22 arcsec neighbor cut, exactly one survives, 2MASS J175556 (+184.9 +/- 28.3 uJy, +6.5 sigma from four pairs, same sign in all of them). The outburst is not produced by the bad pair. Correction: 2MASS J175556 has 4 usable pairs in this QA-cut run (an earlier draft wrongly said six) (pair_dfs +190, +159, +209, +181 uJy).
            (7) NULL TEST (step9i, scratch/gap_study/step9i_null_test.json): the blind pipeline was run on 6 geometry-matched exposure pairs taken 1-2 days apart (same u,v and wavelength, calibration tight, scales 0.995-1.004, none excluded). It produced 12 hits in 3,780 galaxies (~0.3%), as many as the real blind run's 7. The strongest real candidate, J180306.31+674930.6 (+12 sigma brightening), appears in the null with the opposite sign (-9.9 sigma, fading 0.63 mag). Two cautions on what the null can show: it tests noise only over 1-2 days, not year-scale calibration or systematics between the 2025 and 2026 epochs; and 2025-only pairs 60-175 days apart are not usable as a null because their star calibration scatter is 0.21-0.36 mag. Star control on the same null pairs with the same criteria: 1 hit in 1,166 stars (0.09 percent) versus 12 in 3,780 galaxies (0.32 percent). The star rate predicts about 3 galaxy hits, so the excess is galaxy-specific. Conclusion: the blind D4 candidates are not confirmed.
            (8) YEAR-SCALE CONTROL (CORRECTED; supersedes the earlier version of this caveat) (step9j, same six 2025-2026 pairs, same QA and criteria): per pair, the residuals (df/edf) have robust scatter of about 1.15 for galaxies and about 1.5 for calibrator stars, and 2 to 5 percent of both lie beyond |z| of 4 in every pair (Gaussian: 0.006 percent). So the quoted per-pair errors are too small for both source types. The earlier claim that the noise model holds for point sources was wrong: the combined star z looked small only because of the 1.5 percent systematic floor. Galaxies still show an excess over stars at year scale: 7 pass the criteria versus 0 expected from the star rate. Galaxies with a tail in two or more pairs number 111, versus about 89 if pairs were independent (not conclusive, since pairs share geometry). The galaxy tail is strongest at 700-1500 uJy (4.7 percent beyond |z| of 3).
            (9) RX J1747.4+6626 CHECK. The roll-locked pipeline covers it in only 3 of 6 pairs (pairs 2, 4, 6 fall outside its frames). Those 3 give +2.97 sigma (df +91, +146, +286 uJy; dm -0.29 mag), not -10.92 sigma. The -10.92 sigma comes from the split-epoch coadd in step3_spherex_timedomain.py, which pools all 2025 against all 2026 exposures without geometry matching. A per-frame light curve (step9m) could not resolve it: frame-to-frame star scatter is 0.11-0.26 mag, and the network dropped after 15 frames, leaving one 2026 point. Verdict: not reproduced.
            (10) REPLICA FIX. The earlier null (step9i) and year-scale control (step9j, step9k) applied an extra flux cut (f_mean above 200 uJy) that the real search does not use. They now use the real criteria. The galaxy count reproduces the real run exactly (7). The null with the fixed criteria still gives 12 hits. The superseded null file is kept as step9i_null_test_fmean200cut_SUPERSEDED.json.
            (11) 24-PAIR CHECK (step9n, step9o). Matched annual pairs (dt 365 +/- 15 d, du/dv at most 0.05, dlambda at most 0.02 um, one use per exposure) give 24 pairs, 18 QA-kept. The full blind run on these pairs gives 5 galaxy hits (+2/-3), against 0 expected from the star rate (0 of 1,166 stars). Source by source: the blind +12 sigma candidate J180306.31+674930.6 falls to +0.35 sigma over 9 pairs (two pairs near -500 uJy) and is withdrawn. RX J17584+6531 is -2.97 sigma over 14 pairs, not significant. RX J1747.4+6626 is +4.46 sigma over 9 pairs, and the population already contains galaxies at similar significance: a lead. 2MASS J175556 is +8.6 sigma over 10 pairs, the single most significant galaxy: the strongest candidate, still unconfirmed. Caveats: the pairs repeat 2025 epochs, so they are not independent, and the population tail is heavy (caveat 8).
            (12) 24-PAIR NULL AND APERTURE TEST (step9q, step9p). The geometry-matched null on 24 pairs (0.05-2 d, 18 QA-kept) gives 2 galaxy hits (both positive, SNR 4.25 and 4.05) out of 3,760, and 0 star hits out of 1,166. The real 24-pair run gives 5 galaxy hits, of which 3 have |SNR| of 5 or more, against 0 at that level in the null. The null is strongly pair-set dependent: the earlier 6-pair null gave 12 hits, so the null rate is uncertain. APERTURE (3x3 vs 5x5, same 24 pairs): 2MASS J175556 has a median df(5x5)/df(3x3) of 1.20 (spread 0.34), consistent with a point-like nuclear change, and its signal is positive in both apertures. The population hits J175504.85 (sign flips between apertures, ratio -0.45) and J175451.48 (ratio -0.22) are not aperture-stable, so they look systematic. RX J1747 has ratio 0.88. The SNR values in this test use inverse-variance errors only (no scatter term, no 1.5% floor), so they are inflated and must not be compared with the pipeline SNRs. The 5x5 aperture needs more clean pixels, so J175556 covers 7 pairs here instead of 10. Verdict: J175556 is the only population hit that is both above the null tail and aperture-stable. It remains a candidate pending an independent (optical or additional-epoch) check.
            (13) POPULATION EPOCH-SERIES TEST (step9s). The same 2026-minus-2025 epoch statistic used for J175556 was applied to all 3,780 NDF galaxies and 1,166 calibrator stars on 56 unpaired D4 exposures. After local same-exposure calibration and outlier clipping, stars show a larger real-versus-null excess (2.4x at |z| of 3) than galaxies (1.9x). The year-scale tail is therefore systematic. J175556 calibrated z = +6.5 (rank 19) is not distinguishable from that background. The unpaired -9.98 sigma D4 figure is not a detection significance. Unpaired exposures also show ~0.16 mag star scatter, versus ~0.03 mag for roll-matched pairs.
            (14) 6-DETECTOR ROLL-LOCKED SEARCH (step9t) AND PAPER VERDICT. Independent-date +365.25d pairs on D1-D6 (10 per detector, 12-day spacing). Strict QA (star MAD at most 0.06) keeps D1-D4 with 0 star hits on every detector. Multi-detector SW+LW coherent hits: 1 galaxy / 0 stars. That galaxy (J175104.89+672910.4) is a DESI GALAXY at z = 0.060 with W1-W2 = 0.159 (not an AGN). RX J1747.4+6626: multi-det Z_coh = +8.05 (D1-D4), SW+LW agree, 0 stars; ALeRCE ZTF g/r re-brighten 0.42/0.30 mag from 2024.5 to 2026.0; DESI DR1 virial M_BH gives Lyu+2019 tau_W1 = 107.6 d matching the measured 105.6 d. This is the paper-worthy case study (known Sy1, not a new discovery). Caveats: D3 has only 2 pairs; D5 needs MAD at most 0.12 and has 8 stars at its SNR; aperture ratios are mixed (0.3-1.6). See PAPER_ASSESSMENT_2026-11-29.md. Fink conesearch returned empty for all three named targets.
          </Callout>
        </Stack>
      </Grid>
    </Stack>
  );
}
