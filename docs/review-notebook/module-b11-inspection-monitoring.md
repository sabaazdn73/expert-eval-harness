# Bridge Module B11: Inspection, rating and monitoring

*Review Notebook, Bridges. Worked on one real bridge: KW51, Leuven, Belgium.*

**The bridge.** KW51 is the steel bowstring railway bridge of Module B1: 115 m long, two ballasted tracks, two arches tied by the two main girders, 16 diagonals in each arch plane and four bearings, N1 to N4 (Figure B11.1). An inspection found the problem that the 2019 retrofit fixed: the KU Leuven benchmark page describes it as a construction error noticed during inspection, and the data record says the connections of the diagonals to the deck and the arches "were strengthened after the observation of damage". The works ran from 15 May to 27 September 2019, and KU Leuven monitored the bridge before, during and after them. So one bridge has all three subjects of this module: an inspection finding, a change to the structure, and the data that show it.

**The sources, and what each one is used for.**

- KU Leuven's published model, drawings and sensor definitions (Zenodo 2025): the span, the tie section, the bearing layout, and the positions of the accelerometers (`select_sensors.m`).
- KU Leuven's tracked modal data (Zenodo 2020): hourly natural frequencies of 14 modes and their shapes at 12 accelerometers, with steel surface and air temperature, 1 October 2018 to 15 January 2020.
- The rules, read in their published text: 23 CFR 650.303 and 650.311 (US highway bridges, NBIS) and 49 CFR Part 237 (US railroad bridges), on eCFR; FHWA's *Bridge Inspector's Reference Manual* (BIRM, FHWA-NHI-23-024, 2022), sections 6.2.7 and 10.4; WSDOT *Bridge Design Manual* M 23-50.25 (November 2026), chapter 13, for the LRFR rating equation of the AASHTO *Manual for Bridge Evaluation* (MBE), which is not open; the JRC's 2025 workshop slides on EN 1990-2.
- Two papers on these data, read in full: Wittenberg, Neumann, Mendler and Gertheiss, covariate-adjusted functional data analysis (CAFDA), *Data-Centric Engineering* 6, e27, 2025 ([arXiv 2408.02106](https://arxiv.org/abs/2408.02106)); and Wittenberg, Neumann, Maes and Gertheiss, covariate-dependent functional principal component analysis (CD-FPCA), 2026 ([arXiv 2603.18279](https://arxiv.org/abs/2603.18279)).

**Licence.** The KW51 data, drawings and model are published by KU Leuven under CC BY-NC-SA 4.0, with the permission of Infrabel NV. Figure B11.1 is KU Leuven's overview, and the figures and numbers computed from the data in this module are shared under the same licence. The rest of the notebook keeps its own licence.

**How to read the numbers.** Units are kN, m, Hz and °C. Every number is computed in [module-b11-calc.py](module-b11-calc.py) (the tie force comes from [module-b1-calc.py](module-b1-calc.py)), and the figures are drawn from it by [module-b11-figures.py](module-b11-figures.py). "Phase I" means the period used to learn the normal state: the days before the works, to 14 May 2019. Temperatures are the steel surface temperature tBD31A unless stated. Values marked "assumed" are example inputs, not measurements.

**Status of the model tests.** The traps listed here are hypotheses: errors to test on Claude and Gemini models with the [expert eval harness](https://github.com/sabaazdn73/expert-eval-harness). Nothing here claims how often a model fails.

![KW51 overview: elevation with diagonals 1 to 16, plan with bearings N1 to N4](figures/fig-b11-01-overview.png)

*Figure B11.1. Overview of KW51: elevation with the diagonals numbered 1 to 16, plan with the tracks A and B, the south (A) and north (C) sides and the bearings N1 to N4, and the global x axis from the Brussels end. K. Maes, M. van de Velde and G. Lombaert, Zenodo 2025, doi:10.5281/zenodo.17366771, CC BY-NC-SA 4.0, with the permission of Infrabel NV.*

## Contents

- Part A. Inspection: B11.1 Which rules, and how often; B11.2 Where to look on a tied arch
- Part B. Rating: B11.3 What a load rating is, and who sets it; B11.4 How a finding moves the margin for traffic
- Part C. Monitoring: B11.5 What was measured, and what is missing; B11.6 Temperature first; B11.7 Detecting the retrofit; B11.8 Frequencies against mode shapes
- Agent checks, traps, answer keys, references, sources

---

## Part A. Inspection

### B11.1 Which rules, and how often

**Idea.** How often a bridge is inspected, and by whom, is set by the rules of its owner and its country, and these differ with what the bridge carries. The first step is to find the rule that governs the bridge in front of you.

- US highway bridges. The NBIS apply to highway bridges on public roads (23 CFR 650.303). Under Method 1 of 650.311, routine inspections are at intervals not exceeding 24 months; 12 months when the deck, superstructure, substructure or culvert, or the scour condition, is rated 3 or less; up to 48 months only when every listed criterion is met and FHWA has been notified. Members that are nonredundant steel tension members (NSTMs) are inspected at intervals not exceeding 24 months, 12 months when their inspection condition is 4 or less, and 48 months only for bridges built after 1978 under a fracture control plan that meet further criteria. An inspection may be done up to two months after the month in which it was due for intervals under 24 months, and up to three months for intervals of 24 months or more (650.311(e)).
- US railroad bridges. 49 CFR Part 237 applies to track owners whose track is supported by a bridge. Each bridge in service is inspected "at least once in each calendar year", with "not more than 540 days between any successive inspections" (237.101(a)); more often when a railroad bridge engineer decides it is needed (237.101(b)); and after an event that might have damaged it, such as a flood, fire, earthquake, derailment or impact (237.105(a)). Inspections are under the direct supervision of a designated railroad bridge inspector (237.107).
- Belgium. KW51 belongs to Infrabel. Infrabel's inspection regime is not in the sources used here, so this module does not state it. At European level, EN 1990-2, *Basis of structural and geotechnical design, Part 2: Assessment of existing structures*, converts CEN/TS 17440:2020 into a European standard (JRC workshop slides, 2025); the standards vendor Genorma lists it as published in 2026, with the TS withdrawn. The slides describe it as the starting point for the assessment of existing structures; whether and how it applies to an Infrabel bridge is for the Belgian rules and Infrabel, and this module does not claim what it says about inspection intervals.

**Worked example.** The same structure under the two US regimes, last inspected in March 2026, on 3 March:

- As a US railroad bridge: the next inspection must come within 540 days, so by 25 August 2027 at the latest, which also covers the inspection required in 2027 (one in each calendar year).
- As a US highway bridge on a 24-month routine interval: due in March 2028, with the tolerance to the end of June 2028. Its tie girders and the diagonals in tension are candidate NSTMs (B1.6), also at intervals not exceeding 24 months.
- As KW51 in Belgium: whatever Infrabel's procedures say, which an answer has to ask for, not invent.

**Practice.** A US railroad inspected a bridge on 15 January 2025 and next on 20 December 2026. Each calendar year had one inspection. Is that compliant?

*Answer:* No. The two inspections are 704 days apart, more than the 540 days of 237.101(a), although the calendar-year rule is met.

**Trap to test.** Applying the NBIS 24-month interval, or its three-month tolerance, to a railway bridge; quoting a US rule as the rule for a Belgian bridge; stating an Infrabel interval that no source gives.

**Agent check.** The governing rule is named with its jurisdiction, the type of bridge it covers and its paragraph; where the owner's rule is not public, the answer says so.

### B11.2 Where to look on a tied arch

**Idea.** BIRM (10.4) lists the areas of a steel superstructure to inspect attentively, and on a tied arch several of them carry the whole structure:

- Axial tension members (10.4.4): check for section loss and cracks and for alignment; look for repairs, "especially welded repairs", because base metal cracks can develop there. In through and tied arches, "the connections at both ends of the hangers should be checked", and welded attachments to hangers examined for cracks.
- Axial compression members (10.4.5): the arch ribs, checked for alignment (a string line helps to find distortion), corrosion, and the rib splice plates and connections at the hangers.
- Areas previously repaired (10.4.8): pack rust between plates and members; cracks from bolt holes or welds.
- Bearing areas and thermal effects (10.4.1, 10.4.9): bearings checked for corrosion, alignment, movement, debris and freezing; "the bearings should be inspected with the temperature in mind", and a bridge that is not expanding or contracting as expected is recorded.
- Gusset plates (10.4.12): misaligned connections, corrosion, fatigue cracks, tack welds, fasteners, repairs; current dimensions checked against the design or as-built drawings.

**Worked example.** The list mapped onto KW51 (Figure B11.1 for the numbering):

| BIRM area | KW51 members | What to record | Reference |
|---|---|---|---|
| Tension members (10.4.4) | The two main girders, which are the ties; the diagonals in tension | Section loss, cracks, alignment; both end connections of each diagonal | B1.5, B1.6 |
| Previously repaired (10.4.8) | The 64 welded boxes of 2019 at both ends of the 32 diagonals | Cracks at the welds; pack rust; the paint system | Retrofit drawing, B1.9 |
| Compression members (10.4.5) | The two arches | Alignment, splices, connections at the diagonals | KW51-01A |
| Secondary members (10.4.15) | The four braces between the arches | Connections, corrosion, distortion | KW51-01A, B1.2 |
| Bearings and thermal effects (10.4.1, 10.4.9) | N1 to N4 | Position with the steel temperature at the time; corrosion, debris | KW51-13, B1.8 |
| Gusset plates (10.4.12) | Node plates outside the boxes; the original bolted connections of the diagonals are inside the sealed boxes (B1.9) | Dimensions against the drawings, corrosion, cracks | KW51-05A, B1.7 |

Two KW51 details sharpen this. First, the retrofit drawing requires the boxes and the existing diagonal between them to be seal-welded airtight (B1.9). This module's reading: the inside of a sealed box cannot be seen, so the seal welds and the coating are what a visual inspection can check; how the owner checks the inside is the owner's decision. Second, the bearing layout of KW51-13 fixes the bridge along its length at Brussels (N1 fixed, N2 fixed along the bridge), so all the thermal movement happens at the Leuven bearings N3 and N4. With α = 12 × 10⁻⁶ per °C (EN 1993-1-1, 3.2.6) over the 114.198 m between bearings, that is 1.37 mm per °C. The steel surface temperature in the modal data ran from −3.0 to 37.9 °C, which corresponds to 56 mm of free movement (computed). The bearing drawing gives +106 mm, including the effect of self-weight and ballast, and −34 mm without loads, and does not print the temperature range behind these values (B1.8). A bearing position recorded without the temperature cannot be compared with the next visit.

**Practice.** On two visits the inspector reads the position of bearing N4 at steel temperatures of 4 °C and 24 °C, and finds it 25 mm further towards Leuven on the warm day (assumed readings). As expected?

*Answer:* Free expansion over 20 °C is 1.37 × 20 = 27.4 mm, so 25 mm is close to it: no sign of a frozen bearing. A surface temperature is not the mean temperature of the steel, so a difference of a few millimetres means little; a reading near zero would be the finding.

**Trap to test.** An inspection list that names members but not their connections at both ends, or leaves out the repaired areas; a bearing position recorded without the temperature; the thermal movement put at the Brussels end.

**Agent check.** The inspection plan covers the tension members with both end connections, the compression members, the repaired areas, the gussets and the bearings, each tied to a drawing, and every bearing reading carries a temperature.

---

## Part B. Rating

### B11.3 What a load rating is, and who sets it

**Idea.** BIRM (6.2.7) defines a load rating as the analysis that determines "the safe vehicular live load carrying capacity of a bridge", from its plans supplemented by what an inspection finds (23 CFR 650.305). It is done by, or under the direct supervision of, a registered professional engineer; each member has its own rating and the most critical member governs; and the result depends on the vehicle rated. BIRM names the levels (inventory, operating, legal and permit) and points to the MBE for the procedures (Section 6A.4 for LRFR). The MBE is not open; WSDOT's Bridge Design Manual (13.1.1.A, Equation 13.1.1A-1) restates its LRFR equation:

RF = (C − γDC DC − γDW DW ± γP P) / (γLL (LL + IM)), with C = φc φs φn Rn and φc φs ≥ 0.85 for the strength limit state.

An inspection enters this equation in two places: in Rn, through the section actually left, and in the condition factor φc, which WSDOT takes as 1.00 for good or satisfactory, 0.90 for fair and 0.85 for poor condition, by the condition state of the element in its bridge management system (13.1.1.B). These are WSDOT's values; an owner may take other values from the MBE, so a rating states whose factors it uses. The system factor φs is 0.85 for welded members in two-girder, truss or arch bridges (13.1.1.C). For steel at Strength I, WSDOT uses γDC = 1.25, γDW = 1.50 and γLL = 1.75 (inventory) or 1.35 (operating) (13.1.1.D).

A railway bridge is rated differently. Under 49 CFR 237.71 the US track owner determines each bridge's load capacity, through a railroad bridge engineer; the capacity is stated in terms of the weight and length of cars and locomotives; and when an inspection shows a condition that might adversely affect it, a new capacity is determined. In Europe, EN 1990-2 (published 2026) is the Eurocode for assessing existing structures; whether and how it applies to a given bridge is for the national rules and the owner. The JRC's worked example in its 2025 slides updates a yield strength from four tensile tests and adjusts the partial factor accordingly, the kind of step that lets measured data change a capacity.

**Worked example.** The three regimes, side by side, for a member like the KW51 tie:

| Regime | Who sets it | What the result is stated in | What an inspection finding changes |
|---|---|---|---|
| US highway (MBE, LRFR) | Registered PE | Rating factor RF for a named vehicle | Rn (section loss) and φc (condition) |
| US railroad (49 CFR 237.71) | Railroad bridge engineer | Weight and length of cars and locomotives | A new capacity is determined |
| Europe (for example EN 1990-2, where the national rules and the owner apply it) | As the owner and the national rules set | Assessment of the existing structure | Updated basic variables, such as measured strength |

**Practice.** Under WSDOT's factors, a welded tied arch with two ties, in fair condition: what is φc φs?

*Answer:* 0.90 × 0.85 = 0.765, which is below the floor, so φc φs = 0.85 for the strength limit state.

**Trap to test.** Rating a railway bridge with HL-93 and highway load factors; quoting a rating factor without the vehicle and the method; multiplying φc by φs without the 0.85 floor.

**Agent check.** A rating names its regime, method, vehicle or load model and limit state; the factors are sourced; the floor on φc φs is applied.

### B11.4 How a finding moves the margin for traffic

**Idea.** A rating factor divides what is left of the capacity after the permanent load by the effect of traffic. When the permanent load already uses a large share of the capacity, a small loss of section removes a large part of what is left for traffic: if the permanent load uses a share u of the capacity, a loss of section s removes s / (1 − u) of the margin.

**Worked example.** The KW51 tie, axial force only, unfactored, as an illustration and not a rating:

- Capacity: A fy = 0.07688 m² × 215 MPa = 16,529 kN. The area is the main girder of the published model; 215 MPa is the design yield of S235 between 40 and 80 mm (EN 1993-1-1 Table 3.1), the value for the 80 mm bottom flange (B1.7), taken here for the whole section.
- Permanent load: 8,220 kN, the tie force at midspan of the plane model of B1.5 with the girder alone as the tie. When the orthotropic deck works with the girder, the girder takes a smaller share, so this is the upper end for the girder. Share used: u = 8,220 / 16,529 = 0.497.
- Margin for traffic: 16,529 − 8,220 = 8,309 kN.
- Assumed section loss at one section: 5% leaves 7,483 kN (−9.9% of the margin), 10% leaves 6,656 kN (−19.9%), 20% leaves 5,003 kN (−39.8%). A loss of 25.1% of the section halves the margin.

The tie also bends, with about 1,100 kNm under the permanent load (B1.5), and the railway traffic load (Load Model 71 of EN 1991-2, which is not reproduced here) is not computed, so these are margins, not a rating. The mechanism holds in any regime; the amplification 1 / (1 − u) is about 2 here unfactored, and about 3 when the permanent load is factored: the share used becomes 0.654 with 1.25 DC against 0.95 A fy, or 0.671 with 1.35 G against A fy, and a 10% loss of section then removes 29% or 30% of the margin.

**Practice.** If the permanent load used 60% of a member's capacity, what share of the margin for traffic would a 10% loss of section remove?

*Answer:* 0.10 / (1 − 0.60) = 25%.

**Trap to test.** Assuming that a 10% loss of section lowers the rating by 10%; using a gross-section capacity after an inspection has measured section loss; carrying US highway load factors over to a railway bridge.

**Agent check.** The share of the capacity used by the permanent load is stated, and a section loss is carried through to the margin for traffic, not to the capacity alone.

---

## Part C. Monitoring

### B11.5 What was measured, and what is missing

**Idea.** A monitoring record is only as useful as its coverage. The data record lists accelerations on the deck and the arches, strains on the deck, diagonals and rails, bearing displacements, and temperature and relative humidity, with "two train passages and six periods of ambient vibration per day" over "a monitoring campaign of 15 months". KU Leuven's sensor definition file gives the positions: vertical accelerometers on main girder A (south) at x = 34.558, 58.158 and 81.758 m and on main girder C (north) at 58.158 m, lateral ones on girder A at 58.158 and 81.758 m, and lateral accelerometers on both arches at x = 28.658, 52.258 and 75.858 m; 12 strain gauges on the main girders and diagonals; and two displacement sensors. With the bearings at x = 1.059 and 115.257 m, the deck sensors sit at 0.293, 0.500 and 0.707 of the span.

**Worked example.** What the tracked modal file holds:

- 11,328 hourly records from 1 October 2018 to 15 January 2020; the steel temperature starts on 22 November 2018.
- 14 modes, each found only in part of the hours: from 27.4% (mode 8) to 96.5% (mode 6). CD-FPCA explains the gaps as modes that are not always excited.
- The six arch channels have values only from 27 September 2019, the last day of the works: 2,566 records, none before. Every comparison of mode shapes before and after the works can use only the six deck channels.

**Practice.** Mode 8, which KU Leuven's plotting script classes as an arch mode, has 1,202 shapes before the works and 1,819 after. Can the change of its shape at the arches be measured?

*Answer:* No. Before the works the file has no arch channels, so only the deck channels can be compared, and they see an arch mode only through the deck.

**Trap to test.** Filling the gaps with zeros or interpolated values; comparing shapes on channels that exist in one period only; assuming the arch sensors were there from the start.

**Agent check.** Every comparison states the channels and the hours behind each side, and channels missing from one period are excluded from both.

### B11.6 Temperature first

**Idea.** Natural frequencies move with temperature, so a change of the structure can only be seen after the effect of temperature is taken out. A straight line fitted before the works on the hours at 2 °C or more:

| Mode | Hours | a (Hz) | b (Hz per °C) | b (% per °C) | R² | Residual sd (Hz) | Median residual below 0 °C |
|---|---|---|---|---|---|---|---|
| 3 | 3,738 | 1.8889 | +0.00021 | +0.011 | 0.02 | 0.0062 | +0.027 Hz, 4.4 sd |
| 5 | 3,593 | 2.5817 | −0.00035 | −0.013 | 0.01 | 0.0140 | +0.014 Hz, 1.0 sd |
| 6 | 3,728 | 2.9298 | −0.00079 | −0.027 | 0.32 | 0.0046 | +0.023 Hz, 5.0 sd |
| 9 | 3,711 | 4.1135 | −0.00063 | −0.015 | 0.30 | 0.0039 | +0.010 Hz, 2.7 sd |
| 13 | 3,707 | 6.3462 | −0.00313 | −0.049 | 0.52 | 0.0122 | +0.159 Hz, 13 sd |

Below freezing, modes 3, 6 and 13 sit 4 to 13 residual standard deviations above the line (Figure B11.2 for mode 13); modes 5 and 9 much less. CD-FPCA identifies mode 13 as the fifth-order vertical bending mode and notes its rise at cold temperatures, which it says "is attributed to frost in the ballast layer", without a citation; CAFDA finds a kink in the relation for mode 6 between 2 and 3 °C and notes that Maes et al. (2022) left out the data below 2 °C.

**Worked example.** Which temperature? The steel surface temperature and the air temperature differ by 0.07 °C at the median and correlate at 0.936, yet over the same hours before the works (from 22 November 2018, when the steel sensor starts) the steel was below 0 °C for 131 hours and the air for 263. The choice of sensor changes which hours count as cold, so it is stated with every threshold.

![Mode 13 against temperature, before the retrofit](figures/fig-b11-02-frost.svg)

*Figure B11.2. Hourly frequency of mode 13 against steel surface temperature, 22 November 2018 to 14 May 2019, with the line fitted on the hours at 2 °C or more (solid) and its extension (dashed). Drawn from the tracked modal data of K. Maes and G. Lombaert, Zenodo 2020, doi:10.5281/zenodo.3745914, CC BY-NC-SA 4.0.*

**Practice.** An hour at −1 °C reads 6.50 Hz for mode 13 (an assumed reading). What is its residual from the line, and is it a sign of damage?

*Answer:* The line gives 6.3462 + 0.00313 = 6.3493 Hz, so the residual is +0.151 Hz, 12.4 residual standard deviations. Not damage: it is the cold behaviour seen all through the winter before the works (the median hour below 0 °C was 0.159 Hz above the line), a rise in frequency, not a fall.

**Trap to test.** One straight line fitted through the frost hours; the warm line extrapolated below freezing as if it held; a frost jump read as damage, or as an effect of the repair.

**Agent check.** A frequency model states its temperature sensor, its range of validity and its residual scatter, and hours outside the range are handled separately.

### B11.7 Detecting the retrofit

**Idea.** Take the temperature line of B11.6 off each hourly value, divide by the residual standard deviation, and average over each day. On a normal day the three averages of modes 6, 9 and 13 sit near zero. A control chart learns their spread in Phase I and raises an alarm when a day falls outside it. Two charts are used here: Hotelling's T² (each day on its own) and the multivariate EWMA of Lowry et al. (1992), with λ = 0.3, which remembers the previous warm days. Only warm days are used: days on which every hour with a temperature reading is at 2 °C or more, with at least 12 hourly values of each mode. The limit is the 99th percentile of the statistic over the Phase I days, interpolated, so exactly two of the 145 Phase I days lie above it by construction; it is not a limit calibrated to an in-control run length, and it allows about one false alarm per 100 warm days. The three modes were chosen after seeing which ones moved; the same chart on a rule that does not look at the result, every mode found in at least 85% of the hours (modes 3, 5, 6, 9 and 13), gives the same answer below.

**Worked example.**

- Phase I: 145 warm days. Limits: 10.37 for T², 21.51 for the MEWMA.
- In Phase I, two days are above the limit on both charts, 10 and 14 May 2019, as the construction of the limit makes certain. 10 May is marginal (T² 10.8). 14 May is far outside (T² 58.6), with mode 9 high as on 15 May: a day to check in the site records. The sources used here do not say what happened on the bridge that day, so this module gives no cause.
- 15 May 2019, the first day of the works, is above the limit on both charts, and so are all 92 warm days after the works (Figure B11.3).
- After the works, the daily residuals average +13.46 (mode 6), −7.85 (mode 9) and +8.21 (mode 13) residual standard deviations; in Phase I their daily spread is about 0.4.
- With the five modes, the limits are 16.22 and 33.1, the first alarm after Phase I is again 15 May 2019, and all 90 warm days after the works are above the limit.
- With the cold days kept, 11 of the 28 cold Phase I days, from 14 December 2018 to 1 February 2019, are above the warm-day limit of T². If the limit is instead learnt with them, it rises to 38.9 for T² and 93.0 for the MEWMA, and the MEWMA's first alarm after Phase I moves from 15 to 18 May.

CAFDA analyses the same retrofit with more care: it models mode 6 as daily profiles with temperature as a covariate, learns Phase I from 2 October 2018 to 19 April 2019, and sets MEWMA limits for an in-control run length of 370.4; its first signals are on 26 May 2019 (λ = 0.3) and 8 June 2019 (λ = 1), with false alarms on 26 and 27 January 2019 (λ = 0.3). The chart here alarms earlier, but the two are not comparable: its limit allows about one false alarm per 100 warm days against CAFDA's run length of 370.4, and its Phase I runs later. CD-FPCA does not analyse the retrofit. It monitors mode 13 after it, with Phase I after the retrofit up to 31 March 2021 and MEWMA (λ = 0.4, in-control run length 500); on that period CAFDA has 17 Phase I alarms (14 of them at 2 °C or less) where CD-FPCA has one, and CD-FPCA detects the rail replacement of 18 to 27 May 2021 on 27 May 2021, which CAFDA does not detect.

![Control chart of the daily residuals](figures/fig-b11-03-control-chart.svg)

*Figure B11.3. Daily Hotelling T² of the temperature-corrected residuals of modes 6, 9 and 13 on warm days, log scale, with the limit learnt before the works. Drawn from the tracked modal data of K. Maes and G. Lombaert, Zenodo 2020, doi:10.5281/zenodo.3745914, CC BY-NC-SA 4.0.*

**Practice.** Phase I has 145 days and the limit is their 99th percentile. Two Phase I days are above it. What does that tell you?

*Answer:* An interpolated 99th percentile of 145 values always leaves exactly two above it, so the count says nothing. The size does: 10 May (10.8) is marginal; 14 May (58.6) is far outside, in the same direction as 15 May, and is a day to check in the site records. No cause can be given from these data.

**Trap to test.** Learning Phase I with the frost days in it; claiming an earlier alarm than a published method as a better method without comparing false-alarm rates; giving a cause, as a fact, for an alarm that no record explains.

**Agent check.** The chart states its features and how they were chosen, its Phase I, how cold days are treated and how its limit was set, with its false-alarm rate; alarms are reported with dates and without causes the records do not give.

### B11.8 Frequencies against mode shapes

**Idea.** The modal assurance criterion (MAC) compares two mode shapes: 1 when they are the same shape, less when they differ. It is tempting to read a MAC near 1 as "no change". KW51 shows why that fails.

**Worked example.** Mean shapes on the six deck channels, before the works (to 14 May 2019) and after (from 27 September 2019), with the frequency shift at the same temperature (Figure B11.4):

- Modes 6, 9 and 13 moved by +2.11%, −0.75% and +1.58%, that is +13.4, −7.9 and +8.2 residual standard deviations. Their MAC after to before is 0.9995, 0.999 and 0.9995, and the hourly shapes after the works match the mean shape before as closely as the hourly shapes before did (median MAC to the mean before: 0.999 before and 0.999 after for mode 6, 1.000 and 0.999 for mode 9, 0.998 and 0.998 for mode 13).
- Arch modes 1, 2 and 4 fell by about 1%, and modes 10, 11, 12 and 14 rose by 2.0% to 2.7%, all with MAC of 0.96 or more.
- Modes 7 and 8 (arch) and 10 (vertical) have the lowest MAC, 0.934, 0.961 and 0.961. For modes 7 and 8, the median MAC of the hourly shapes to the mean shape before falls from 0.988 and 0.964 before the works to 0.885 and 0.896 after: on the deck channels their shapes did shift. For mode 10 it moves from 0.949 to 0.932.

On these six deck channels, the retrofit (stiffer connections, and about 21 t of added steel at 64 places in the model) shows clearly in the frequencies and hardly at all in the shapes of most modes. MAC hardly responds to a stiffening spread along the structure, which raises frequencies with little change of shape; six deck channels also cannot see local changes at the arch connections.

![Frequency shift and MAC after the retrofit](figures/fig-b11-04-shift-mac.svg)

*Figure B11.4. For each tracked mode: the frequency shift after the works at the same temperature, and the MAC between the mean shapes before and after on the six deck accelerometers. Mode types as in KU Leuven's plotting script. Drawn from the tracked modal data of K. Maes and G. Lombaert, Zenodo 2020, doi:10.5281/zenodo.3745914, CC BY-NC-SA 4.0.*

**Practice.** Mode 7 has MAC 0.934 after the works and a frequency shift of +0.09%. Did its shape change?

*Answer:* On the deck channels its shape did shift: the median MAC of its hourly shapes to the mean before fell from 0.988 to 0.885. Whether the arch mode changed at the arches, and why, these data cannot say: the arch channels exist only after the works, and an arch mode is seen only weakly through the deck.

**Trap to test.** Concluding "no change" from a MAC near 1; comparing shapes of arch modes on channels that exist in one period only; explaining a shift of an arch mode's shape seen only through the deck.

**Agent check.** A comparison of mode shapes gives the channels, the number of shapes and their scatter in each period, and is read together with the frequency shift at the same temperature.

---

## Agent checks from this module

1. The governing inspection rule is named with jurisdiction, bridge type and paragraph; an owner's rule that is not public is not invented (B11.1).
2. The inspection plan covers tension members with both end connections, compression members, repaired areas, gussets and bearings, each tied to a drawing; bearing readings carry a temperature (B11.2).
3. A rating names its regime, method, vehicle or load model and limit state, with sourced factors and the floor on φc φs (B11.3).
4. A section loss is carried through to the margin for traffic, with the share used by the permanent load stated (B11.4).
5. Comparisons state their channels and hours; channels missing in one period are excluded (B11.5).
6. A frequency model states its sensor, range and scatter; frost hours are handled separately (B11.6).
7. A control chart states its features and how they were chosen, Phase I, cold-day rule, limit and false-alarm rate; alarms come without invented causes (B11.7).
8. MAC is read with the channels, counts, scatter and the frequency shift (B11.8).

## Traps to test

- B11.1: NBIS intervals applied to a railway bridge; a US rule quoted for a Belgian bridge; an invented Infrabel interval.
- B11.2: connections and repairs left out of the inspection plan; bearing readings without temperature.
- B11.3: highway HL-93 and load factors on a railway bridge; φc φs without the 0.85 floor.
- B11.4: a 10% section loss read as a 10% lower rating.
- B11.5: gaps filled; shapes compared on channels that exist in one period only.
- B11.6: one line through the frost hours; a frost jump read as damage.
- B11.7: Phase I learnt with frost days; an earlier alarm claimed as a better method; a cause given as a fact for an unexplained alarm.
- B11.8: MAC near 1 read as no change.

## Answer keys and rubrics

The worked examples and practice problems above are their own keys. Eight of them are tasks in the harness: [`str-br-inspection-interval-rail`](../../tasks/str-br-inspection-interval-rail/) (B11.1), [`str-br-bearing-thermal-reading`](../../tasks/str-br-bearing-thermal-reading/) (B11.2), [`str-br-rating-factor-floor`](../../tasks/str-br-rating-factor-floor/) (B11.3), [`str-br-section-loss-margin`](../../tasks/str-br-section-loss-margin/) (B11.4), [`str-br-sensor-coverage`](../../tasks/str-br-sensor-coverage/) (B11.5), [`str-br-frost-residual`](../../tasks/str-br-frost-residual/) (B11.6), [`str-br-hotelling-daily`](../../tasks/str-br-hotelling-daily/) (B11.7) and [`str-br-mac-vs-frequency`](../../tasks/str-br-mac-vs-frequency/) (B11.8). The task `str-br-mac-vs-frequency` gives the real parts of the mode 6 shapes rounded to three decimals, which give a MAC of 0.9997 against 0.9995 from the complex shapes in B11.8.

## References to check in the edition in force

23 CFR 650.303 (applicability), 650.305 (definitions) and 650.311 (inspection intervals); 49 CFR 237.71, 237.101, 237.105 and 237.107. BIRM (FHWA-NHI-23-024, 2022): load ratings 6.2.7, inspection areas 10.4.1, 10.4.4, 10.4.5, 10.4.8, 10.4.9, 10.4.12 and 10.4.15. AASHTO MBE, Section 6A.4 (LRFR), as restated in WSDOT BDM M 23-50.25, 13.1.1. EN 1990-2 (assessment of existing structures); EN 1993-1-1, 3.2.6 and Table 3.1; EN 1991-2 (traffic loads on bridges). Clause numbers only; no code text is reproduced beyond short quotations of public regulations and manuals.

## Sources and credits

- KU Leuven, Structural Mechanics Section, [KW51 Bridge benchmark](https://bwk.kuleuven.be/bwm/kw51).
- K. Maes, M. van de Velde and G. Lombaert, *Finite element model of railway bridge KW51* (Version 1.0), Zenodo, 2025, [doi:10.5281/zenodo.17366771](https://doi.org/10.5281/zenodo.17366771), CC BY-NC-SA 4.0, including `overview.pdf` and `select_sensors.m`.
- K. Maes and G. Lombaert, *Monitoring data for railway bridge KW51 in Leuven, Belgium, before, during, and after retrofitting* (Version 1.0), Zenodo, 2020, [doi:10.5281/zenodo.3745914](https://doi.org/10.5281/zenodo.3745914), CC BY-NC-SA 4.0.
- P. Wittenberg, L. Neumann, A. Mendler and J. Gertheiss, Covariate-adjusted functional data analysis for structural health monitoring, *Data-Centric Engineering* 6, e27, 2025, [doi:10.1017/dce.2025.18](https://doi.org/10.1017/dce.2025.18), [arXiv 2408.02106](https://arxiv.org/abs/2408.02106).
- P. Wittenberg, L. Neumann, K. Maes and J. Gertheiss, Covariate-dependent functional principal component analysis for SHM, preprint, 2026, [arXiv 2603.18279](https://arxiv.org/abs/2603.18279).
- C. A. Lowry, W. H. Woodall, C. W. Champ and S. E. Rigdon, A multivariate exponentially weighted moving average control chart, *Technometrics* 34(1), 1992.
- eCFR: [23 CFR 650 Subpart C](https://www.ecfr.gov/current/title-23/chapter-I/subchapter-G/part-650/subpart-C) and [49 CFR Part 237](https://www.ecfr.gov/current/title-49/subtitle-B/chapter-II/part-237).
- FHWA, *Bridge Inspector's Reference Manual*, FHWA-NHI-23-024, 2022.
- WSDOT, *Bridge Design Manual* M 23-50.25, November 2026, [Chapter 13, Bridge Load Rating](https://wsdot.wa.gov/publications/manuals/fulltext/M23-50/Chapter13.pdf).
- JRC, [2G Eurocodes workshop 2025, EN 1990-2](https://eurocodes.jrc.ec.europa.eu/sites/default/files/2025-08/2025_2G-Eurocodes-Workshop_EN%201990-2_TPL_website.pdf); Genorma, [EN 1990-2:2026 listing](https://genorma.com/en/standards/en-1990-2-2026).
