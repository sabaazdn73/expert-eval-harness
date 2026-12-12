# Bridge Module B1: Bridge types and choosing the system

*A Review Notebook for Civil Engineers to Evaluate Frontier Models*, by Saba Azadegan

The building modules followed load from the slab to the footing. The bridge modules follow one real bridge, from the choice of its system to inspection, monitoring and repair: **railway bridge KW51 in Leuven, Belgium**. Its drawings, a finite element model and fifteen months of monitoring data are published openly, so every number here can be checked against the source. This first module reads the bridge from its drawings, places it among the bridge types, shows what its system does with the load, and ends with what the retrofit and the monitoring show. Each section has the idea, a worked example with a figure, a practice problem with its answer, a trap to test on AI models, and the check an AI review agent should run.

**The bridge.** KW51 is a steel bridge of the bowstring type, 115 m long and 12.4 m wide, on railway line L36N between Leuven and Brussels, where it crosses the Leuven-Dijle Canal. It carries two curved ballasted tracks used by passenger trains. The Structural Mechanics Section of KU Leuven monitored it from September 2018 to 1 September 2024. From 15 May to 27 September 2019 the bridge was retrofitted to resolve a construction error noticed during inspection: steel boxes were welded around the original bolted connections of the diagonals to the arches and the deck. These facts are from the [KU Leuven KW51 benchmark page](https://bwk.kuleuven.be/bwm/kw51).

**The sources, and what each one is used for.**

- The blueprints (12 drawings and a list), the overview of the geometry and the finite element model: K. Maes, M. van de Velde and G. Lombaert, *Finite element model of railway bridge KW51* (Version 1.0), Zenodo, 2025, [doi:10.5281/zenodo.17366771](https://doi.org/10.5281/zenodo.17366771). The model is written in Stabil (S. François et al., *Computer Applications in Engineering Education* 29(5), 2021, [doi:10.1002/cae.22391](https://doi.org/10.1002/cae.22391)).
- The tracked natural frequencies and temperatures: K. Maes and G. Lombaert, *Monitoring data for railway bridge KW51 in Leuven, Belgium, before, during, and after retrofitting* (Version 1.0), Zenodo, 2020, [doi:10.5281/zenodo.3745914](https://doi.org/10.5281/zenodo.3745914). The data paper that describes it is K. Maes and G. Lombaert, *ASCE Journal of Bridge Engineering* 26(3), 2021, [doi:10.1061/(ASCE)BE.1943-5592.0001668](https://doi.org/10.1061/(ASCE)BE.1943-5592.0001668). Nothing in this module is taken from the papers, which are not open access; only from the open records and the KU Leuven page.
- The US side: the *Bridge Inspector's Reference Manual* (BIRM, FHWA-NHI-23-024, 2022) and the AASHTO LRFD Bridge Design Specifications, checked in the 9th edition (2020). The 10th edition (2024) is the one in force and each clause is to be checked again in it. AASHTO LRFD is a highway specification; US railway bridges are designed to the AREMA Manual, which is not used here.
- The European side: the steel product standards behind the grades on the drawings (EN 10025-2, EN 10164) and EN 1993-1-1, read through open sources named where they are used. Code clauses are pointers to check in the edition in force; no code text is reproduced.

**Licence.** KU Leuven published the KW51 data, blueprints and model under the Creative Commons Attribution NonCommercial ShareAlike 4.0 licence (CC BY-NC-SA 4.0), with the permission of Infrabel NV. The figures taken from the blueprints, the figures and numbers computed from the model and the data, and this module are therefore shared under the same licence: free for non-commercial use, with credit, and under the same terms. Figure B1.2 is FHWA's (public domain). The rest of the notebook keeps its own licence.

**How to read the numbers.** Units are kN and m. Levels are as printed on the drawings. Every number was computed in a script ([module-b1-calc.py](module-b1-calc.py)); the thrust in the tie is computed two ways, by hand and with the frame solver of Module 3 ([frame2d.py](frame2d.py)) on the real geometry of one arch plane. The blueprint figures are crops of the published drawings, not redrawings; the other figures are drawn by [module-b1-figures.py](module-b1-figures.py) from the computed numbers, to scale. Values marked "assumed" are example inputs, not code values.

**Status of the model tests.** The traps listed here are hypotheses: errors to test on Claude and Gemini models with the [expert eval harness](https://github.com/sabaazdn73/expert-eval-harness). Nothing here claims how often a model fails.

## Contents

- Part A. The bridge on paper: B1.1 and B1.2
- Part B. Why a tied arch at this site: B1.3 to B1.6
- Part C. Materials and supports: B1.7 and B1.8
- Part D. The bridge in service: B1.9
- Agent checks, traps to test, answer keys, references

---

## Part A. The bridge on paper

### B1.1 Reading the general arrangement drawing

**Idea.** Before any calculation, the general arrangement drawing says what the site fixes: the span, the level of the rail, the level under the structure and the water or road below. On KW51 this is blueprint KW51-01A, *Algemeen plan* (general plan), a study by TUC RAIL for the Belgian railways (NMBS) under contract TR 98/014, revision A dated 04/07/00, with an elevation at 1:200. (The date 09.09.2014 in Infrabel's title block is its issue date, Uitgavedatum, not the date of the design.) The plan view prints the span, *Overspanning: 11419.8 cm*, and the elevation prints five kinds of level: the top of rail at the bearings (*Rail oplegging*), the underside of the girder flange (*Onderkant flensplaat*), the abutment footings (16.373), the canal water level (*Waterpeil kanaal*) and a level at the crown of the arch. The finite element model, whose geometry is "according to the blueprints", puts the bearings at the same span.

**Worked example.** From the levels on KW51-01A:

- Construction depth, top of rail to underside of flange: Leuven 26.938 − 25.034 = 1.904 m; Brussels 25.981 − 24.073 = 1.908 m.
- Underside of the flange above the canal water level (17.600): 7.434 m at the Leuven end and 6.473 m at the Brussels end.
- The deck is not level. The span is 114.198 m (11,419.8 cm on the plan; bearings at x = 1.059 m and 115.257 m in the model). The rail levels at the two ends differ by 0.957 m over that length, 0.838%, and the flange levels by 0.961 m, 0.842%: the same gradient read two ways.
- The crown level, 44.728, is 18.27 m above the mean rail level at midspan (26.460).

![KW51 elevation, blueprint KW51-01A](figures/fig-b1-01-kw51-elevation.png)

*Figure B1.1. Elevation (Vooraanzicht) of blueprint KW51-01A, scale 1:200 on the original, cropped. Leuven is on the left in this view. Blueprint published by K. Maes, M. van de Velde and G. Lombaert, Zenodo 2025, doi:10.5281/zenodo.17366771, CC BY-NC-SA 4.0, with the permission of Infrabel NV.*

**Practice.** In the model, the neutral axis of each arch is the parabola z = −0.0056679878 x² + 0.659277672 x + 0.341695 (m), with arch ends at x = 0.658 m and 115.658 m. What is the rise of the arch above its ends, and the ratio of rise to chord?

*Answer:* z = 0.773 m at the ends and 19.513 m at x = 58.158 m, so the rise is 18.74 m over a chord of 115.0 m: 0.163, about 1 in 6.1.

**Trap to test.** Treating the deck as level and using one rail level for both ends (an error of 0.96 m at one end), or scaling a distance off the 1:200 print instead of reading a printed level or dimension.

**Agent check.** Every level used in a calculation is quoted with its label from the drawing; differences between levels are computed, not estimated; a dimension scaled off a drawing is flagged as scaled.

### B1.2 The parts and the load path

**Idea.** BIRM (10.1.7) lists the primary members of a tied arch as the arch ribs, the tie members, the rib bracing truss (if present, the webbing inside a braced rib), the hangers and the floor system. KW51 has solid arch ribs, so no rib bracing truss; the rest it has in its own form. The ballast (0.6 m of porphyry in the model) lies on an orthotropic steel deck: a deck plate (15 mm in the model) stiffened by 12 U-shaped ribs at 750 mm, carried by 33 cross beams at about 3.93 m. The cross beams span 11.75 m between the two main girders, which are also the ties. Each tie is joined to its arch by 16 inclined diagonals, the hangers of this bridge. The four braces between the two arches are lateral bracing, which BIRM (10.1.14) counts among the secondary members. Four bearings carry everything to the abutments, which stand on piles (KW51-01A).

**Worked example.** The permanent load in the finite element model, from its section areas, lengths and densities (steel 7,850 kg/m³, ballast 1,700 kg/m³):

| Member group (model) | Mass, t |
|---|---|
| Main girders (2), 116.316 m | 140.4 |
| Arches (2), 122.69 m each along the axis | 403.9 |
| Diagonals (32), 10.78 to 19.46 m | 83.0 |
| Braces (4), 11.75 m | 12.1 |
| U-ribs (12) | 146.7 |
| Cross beams (33), 11.75 m | 159.6 |
| Deck plate, 15 mm × 11.75 m | 160.9 |
| Ballast, 0.6 m × 10.15 m | 1,204.5 |
| Total | 2,311.2 |

- Weight: 2,311.2 t × 9.81 = 22,673 kN, or 194.9 kN per metre of deck.
- By symmetry each of the four bearings carries 22,673 / 4 = 5,668 kN of it.
- Ballast: 0.6 × 1,700 × 9.81 = 10.01 kN/m². A typical cross beam, 3.933 m of deck, carries 39.35 kN/m of ballast over 10.15 m, an end shear of 199.8 kN into each main girder.
- Load-path closure: in the plane model of B1.5, the two bearings of one arch plane carry 11,336 kN, exactly the load put on that plane.

The model has no elements for the rails, sleepers, walkways, the ballast retaining plates or the overhead line equipment, so this sum is the permanent load of the model, not the full dead load of the bridge.

![Deck cross-section, blueprint KW51-06](figures/fig-b1-03-deck-section.png)

*Figure B1.3. Half cross-section of the deck away from the ends (Dwarsdoorsnede in het dek, niet aan de uiteinden), blueprint KW51-06, cropped: walkway, main girder, ballast retaining plate, ballast with a 2% cross-fall, U-ribs at 750 mm and the deck neutral axis (−0.429). Blueprint published by K. Maes, M. van de Velde and G. Lombaert, Zenodo 2025, doi:10.5281/zenodo.17366771, CC BY-NC-SA 4.0, with the permission of Infrabel NV.*

**Practice.** The bearing drawing KW51-13 gives a vertical reaction of 12,225 kN for each bearing. Can it be compared with the 5,668 kN above?

*Answer:* Not directly. The drawing gives the bearing reaction without saying which actions and which combination it covers, or whether it is a characteristic or a factored value. 5,668 kN is the unfactored weight of what the model contains, 46% of the drawing value. The two can be compared only once the design note says what the 12,225 kN is.

**Trap to test.** Comparing a permanent-load reaction with a bearing reaction from the drawing as if both were the same quantity, or spreading the ballast over the full 11.75 m between girder axes instead of the 10.15 m between the ballast retaining plates.

**Agent check.** Inventory closure: the masses are summed by member group with their lengths stated, the reactions add up to the weight, and what the model leaves out is named.

---

## Part B. Why a tied arch at this site

### B1.3 Deck type or through type: the construction depth

**Idea.** The construction depth is the height from the top of rail to the underside of the structure. It holds two things: the track on the deck (rail, sleepers, ballast) and the structure under the deck. A deck-type girder puts the whole structure under the track; a through type, an arch or a truss, puts most of it above, so only the floor system stays below the deck. AASHTO LRFD Table 2.5.2.6.3-1 gives traditional minimum depths for highway superstructures; for a simple span of steel, 0.040L overall for a composite I-beam, 0.033L for the I-beam portion and 0.100L for a truss. The table is a guide for highway bridges, and the Eurocodes have no such table, so it is used here only to measure the problem, structure against structure.

**Worked example.** KW51 has 1.90 m from rail to underside at the bearings (B1.1). Of that, the structure below the deck is 1.202 m: KW51-06 prints the top of the deck plate at the centreline as (0.000) and the underside of the main girder flange as (−1.202). The rest is the track on the deck. With L = 114.198 m, a deck girder would need 0.040L = 4.57 m overall, or 0.033L = 3.77 m for the steel alone: 3.80 times the structure KW51 has under its deck. With the same track on top, a deck girder of that depth would put the rail about 4.57 − 1.20 = 3.37 m higher, or take that much out of the 6.47 m to 7.43 m between the underside and the canal water level. The published material does not record why the designer chose a tied arch; these numbers show why a deck girder of the usual depth does not fit under this track at this site.

![Structure depth against a deck girder](figures/fig-b1-04-construction-depth.svg)

**Practice.** A through truss of the same span at 0.100L: how deep, and how does it compare with the arch?

*Answer:* 11.42 m. The arch crown is 19.24 m above the girder axis at midspan: the arch is taller, and its height follows the moment diagram of a uniform load, as B1.5 shows.

**Trap to test.** Quoting the AASHTO table as a requirement for a railway bridge, or as a Eurocode rule; comparing a girder depth with the rail-to-underside depth, which also holds the track.

**Agent check.** A depth comparison names the source of the minimum depth and its scope (highway, traditional, optional), compares structure with structure, and takes the available depth from the drawing.

### B1.4 Arch types: deck, through and tied

**Idea.** BIRM (10.1.7) separates three steel arches. A deck arch carries the roadway above it. A through arch has the roadway between the arches and sends its horizontal thrust into large foundations. A tied arch "transfers the horizontal reactions through a horizontal tie that connects the ends of the arch, like the string on an archer bow"; the tie is a tension member, and BIRM notes that design plans are generally needed to tell a through arch from a tied arch, and that the piers of a tied arch are smaller. BIRM gives steel arches spans of up to 1,700 ft (518 m). KU Leuven calls KW51 a bowstring bridge: the same idea, the arch is the bow and the tie is its string.

**Worked example.** The bearing data on KW51-13 say which type it is. The two bearings at the Leuven end are free to move along the bridge (horizontal reaction x = 0). The two at the Brussels end take 1,800 kN each along the bridge, while the thrust of one arch under the permanent load of the model alone is about 8,300 kN (B1.5). The abutments are not holding the arch: the tie is. The bearing span, 114.198 m or 374.7 ft, is well inside BIRM's range for steel arches.

![Tied arch primary members, BIRM Figure 10.1.63](figures/fig-b1-02-tied-arch-birm.jpg)

*Figure B1.2. Tied arch primary members: A arch ribs, B hangers, C tie girder. BIRM (FHWA-NHI-23-024, 2022) Figure 10.1.63, credited to FHWA. This bridge has vertical hangers; KW51 has inclined diagonals.*

**Practice.** Which KW51 bearings restrain movement along the bridge, and what would it mean for the arch if one of the Leuven bearings could not slide?

*Answer:* N1 (fixed) and N2 (longitudinally fixed), both at the Brussels end. If a Leuven bearing could not slide, the abutments would start to take the thrust that the tie is meant to carry; B1.5 computes how much.

**Trap to test.** Calling KW51 a through arch whose thrust goes into the abutments, or designing the abutments for the arch thrust.

**Agent check.** For an arch, the horizontal reactions on the bearing drawing are compared with the thrust; the type (deck, through, tied) is stated with the evidence.

### B1.5 The tie carries the thrust

**Idea.** Cut a tied arch at midspan. The moment of the simply supported span, M0, is carried by a couple: compression H in the arch and tension H in the tie, a lever arm f apart, so H ≈ M0 / f. Under a load spread like the permanent load, the tie and the arch carry almost all of M0 this way, and the bending left for the tie is small. This only works if one end can slide: with both ends held, the abutments take the thrust instead.

**Worked example.** The permanent load of the model on one arch plane, 11,336 kN, put where it acts: the deck system and ballast as 76.4 kN/m on the tie over the 116.316 m deck (1.059 m beyond each bearing), and the arch, the diagonals and half of each brace, 2,448 kN in all, as loads at the arch nodes and the diagonal ends.

- Hand: M0 = 160,051 kNm at midspan; f = 19.513 − 0.272 = 19.241 m (arch axis to girder axis); H = 160,051 / 19.241 = 8,318 kN.
- frame2d, one plane: tie (main girder, 0.07688 m², on its axis), arch (its neutral axis), the 16 diagonals at their real ends, stiff offsets from the girder axis to the connection level 0.773 m, fixed bearing at Brussels and sliding bearing at Leuven. Tie force at midspan 8,220 kN (98.8% of the hand value), arch force at the crown 8,366 kN. The couple 8,220 × 19.241 = 158,160 kNm leaves 1,890 kNm of M0 to bending; the largest sagging moment in the tie is 1,103 kNm. The reactions add up to the 11,336 kN of load on the plane.
- Where the tie is matters. If the deck plate and the U-ribs work in tension with the girder (0.2453 m² per plane instead of 0.0769 m²), the centroid of the tie rises from 0.272 m to about 0.831 m, f falls to 18.68 m, and H = M0 / f rises by 3%, to 8,567 kN. How the tension is then shared between the girder and the deck is a question for a model that has the deck in it.
- Both ends held along the bridge, on rigid supports on the girder axis (an idealisation: the real split depends on the stiffness of the bearings and abutments): the abutment takes 7,997 kN and the tie only 241 kN. The published model pins all four bearings by default (fixed = 1); its option fixed = 0 frees N3 and N4 along the bridge but adds a longitudinal spring kxx, 10¹³ N/m by default, so the sliding of the bearing drawing needs fixed = 0 with kxx = 0. The published modal analysis example uses the pinned condition, and KU Leuven studied friction in the bearings in a separate paper (van de Velde, Maes and Lombaert, ASCE *Journal of Bridge Engineering* 28(6), 2023).

![The tie carries the arch thrust](figures/fig-b1-05-tie-thrust.svg)

**Practice.** How far does the sliding bearing move under the permanent load? The tie elongates by about N L / (E A), with E = 200 GPa (the model's value) and L = 114.198 m.

*Answer:* girder alone, 8,220 × 114.198 / (200×10⁶ × 0.07688) = 61.1 mm (frame2d: 58.9 mm, a little less because the tie force falls towards the ends of the span). With the deck working, the tie has 0.2453 m² and its higher centroid gives H ≈ 8,567 kN: 8,567 × 114.198 / (200×10⁶ × 0.2453) = 19.9 mm. The answer, about 20 to 61 mm, depends on how much of the deck works with the girder.

**Trap to test.** Designing the tie as a beam for the whole simply supported moment (160,051 kNm instead of an axial force of about 8,300 kN and about 1,100 kNm of bending), or analysing a tied arch with both ends held and reading the small tie force as the design force.

**Agent check.** The support conditions of the analysis model match the bearing drawing; the tie force at midspan is within a few per cent of M0 / f, with the lever arm measured to the centroid of what actually works as the tie; the share of M0 left to bending is reported.

### B1.6 Redundancy: two ties and their connections

**Idea.** BIRM (10.1.7) is blunt about the tie: "if the arch tie fails, the ends of the arch are no longer supported horizontally, causing the arch to collapse." Under the NBIS, a nonredundant steel tension member (NSTM) is a primary steel member fully or partially in tension, without load path, system or internal redundancy, whose failure may cause a portion of or the entire bridge to collapse (23 CFR 650.305; BIRM 10.2.1 paraphrases it as "would probably cause"). BIRM (10.2.1) lists tie girders, diagonals and gusset plates among the common NSTMs where they are in tension without load path redundancy. NSTMs are inspected at intervals not exceeding 24 months unless other criteria apply (23 CFR 650.311(c)). KW51 is in Belgium and the NBIS does not apply to it; the question is how a US owner would treat the same system.

**Worked example.** In the plane model:

- Under the permanent load every diagonal is in tension: they work as hangers. With the girder alone as the tie they carry 18 to 1,253 kN; with the deck area working in the tie, 67 to 1,181 kN. The low end depends on how stiff the tie is.
- With an assumed 50 kN/m on the Brussels half of the span only (an illustration, not a code load), 9 of the 16 diagonals are in tension and 7 in compression, from +786 to −496 kN: they also work as the web of a truss between arch and tie.
- Each arch plane has one tie, carrying about 8,300 kN of tension under the permanent load. The thrust of an arch has no path but its own tie: the main girder and whatever part of the deck works with it. Whether the deck could carry the thrust if the girder fractured is exactly what a redundancy analysis would have to show.

Each diagonal is joined to the tie and to the arch by a bolted gusset connection, the connections that were boxed in 2019 (B1.9). Figure B1.6b shows one at the deck.

![Node 5 at the deck, blueprint KW51-05A](figures/fig-b1-06b-node5.png)

*Figure B1.6b. Detail of node 5 (Detail knoop 5), where two diagonals meet the main girder, blueprint KW51-05A, scale 1:10 on the original, cropped: the 45 mm gusset, the preloaded HT 10.9 M27 bolts in 30 mm holes, and the diagonal geometry 5,900 by 18,542.5 mm along 19,458.5 mm. Blueprint published by K. Maes, M. van de Velde and G. Lombaert, Zenodo 2025, doi:10.5281/zenodo.17366771, CC BY-NC-SA 4.0, with the permission of Infrabel NV.*

BIRM (10.5.6) records a US case worth reading next to KW51: on the Sherman Minton Bridge, a tied arch truss, cracks were found in both tie girders in 2011 that had been present since construction. The two cases have different causes; what they share is a defect from construction found later, in a member type with no spare load path.

**Practice.** List the KW51 members that a US inspector would examine as candidate NSTMs, with the reason for each.

*Answer:* the two tie girders (in tension, about 8,300 kN per tie under permanent load shared with whatever part of the deck works with them; no other path for the thrust of their arch); the diagonals (tension under permanent load, tension or compression under traffic); the gusset plates and bolted connections of the diagonals (they carry the diagonal forces). Whether each one is an NSTM is settled by the owner's analysis of load path, system and internal redundancy, not by a list.

**Trap to test.** Calling the tie system redundant because there are two ties (each carries the thrust of its own arch), or treating the deck's share of the tension as a second load path without an analysis of the deck after a tie fracture.

**Agent check.** Every member in tension is listed with its force and its alternative load path, or "none"; the NSTM decision is attributed to an analysis, with the definition of 23 CFR 650.305 in force.

---

## Part C. Materials and supports

### B1.7 Reading the materials list

**Idea.** The materials list on KW51-01A (Figure B1.7, revision of 2000) names the steel by the designations of the 1993 edition of EN 10025, and the 2019 retrofit drawing uses those of the 2004 edition. Reading a grade fully means its strength, its toughness sub-grade and test temperature, its delivery condition and any through-thickness class:

- S235, S355: specified minimum yield strength in MPa for the thinnest material; it falls with thickness. For S355 in EN 10025-2: 355 MPa up to 16 mm, 345 MPa over 16 up to 40 mm, 335 MPa over 40 up to 63 mm ([SteelConstruction.info](https://www.steelconstruction.info/Steel_material_properties)). EN 1993-1-1 Table 3.1 uses two bands for design: for S235, 235 MPa up to 40 mm and 215 MPa over 40 up to 80 mm; for S355, 355 MPa up to 40 mm and 335 MPa over 40 up to 80 mm ([eurocodeapplied.com](https://eurocodeapplied.com/design/en1993/steel-design-properties)). A National Annex may take the product standard's value for the thickness instead, as the UK one does (SteelConstruction.info), so the design value depends on the country.
- J0, J2, K2: minimum Charpy V-notch energy and test temperature, J0 27 J at 0 °C, J2 27 J at −20 °C, K2 40 J at −20 °C ([SteelConstruction.info, Steel material properties](https://www.steelconstruction.info/Steel_material_properties)).
- G3, G4: delivery conditions of the 1993 edition. ArcelorMittal's correspondence table maps S235J2G3 to S235J2+N, S235J2G4 to S235J2, S355K2G3 to S355K2+N and S355K2G4 to S355K2 in EN 10025-2:2004 ([ArcelorMittal A30 structural steels](https://industry.arcelormittal.com/catalogue/A30/EN)). The same sheet lists +C as the option for suitability for cold forming.
- Z15, Z25, Z35: through-thickness quality classes of EN 10164, an average reduction of area of 15%, 25% and 35% in a through-thickness tensile test (SCI Guidance Note 3.02, *Through thickness properties*, on SteelConstruction.info).

The US side sets toughness differently: AASHTO LRFD 6.6.2.1 requires Charpy V-notch testing for primary members, or parts of them, in net tension under Strength I, to the energy of AASHTO M 270 for the temperature zone of Table 6.6.2.1-2, with stricter values for fracture-critical members.

![Materials list, blueprint KW51-01A](figures/fig-b1-06-materials.png)

*Figure B1.7. Materials list (Materialenlijst) of blueprint KW51-01A, cropped. Blueprint published by K. Maes, M. van de Velde and G. Lombaert, Zenodo 2025, doi:10.5281/zenodo.17366771, CC BY-NC-SA 4.0, with the permission of Infrabel NV.*

**Worked example.** The KW51 list, read in full:

- All parts S235 J2 G3, that is S235J2+N today: 27 J at −20 °C, normalized or normalized rolled; 235 MPa for thin plates, but 215 MPa in design (EN 1993-1-1 Table 3.1) for the 80 mm bottom flange of the main girder on KW51-06.
- Arches S235 J2 G3 - Z25: the same steel with a through-thickness class of 25% reduction of area.
- Box stiffeners (the U-ribs) under the orthotropic plate S235 J2 G4 - C: S235J2, suitable for cold forming.
- Box sections of the diagonals and the gusset plates fixed in them S355 K2 G3: S355K2+N, 40 J at −20 °C; the 45 mm gussets of Figure B1.6b have a minimum yield of 335 MPa, not 355.
- Fixing angles of folded plate S355 K2 G4 - C; handrails S235 JR (27 J at +20 °C).
- Bolts: fitted bolts 8.8 M22 in 22.2 mm holes and 8.8 M12 in 12.1 mm holes; preloaded bolts HT 10.9 M27 and HT 12.9 M27 in 30 mm holes and HT 12.9 M22 in 24 mm holes.
- The drawings do not agree with each other everywhere. The node details on KW51-05A label the fitted bolts at node 5 "Pasbouten 8.8 - M20 - boorgaten ø 22.2mm", while the materials list on the same sheet gives fitted bolts as 8.8 M22 in 22.2 mm holes, and M20 only as non-fitted bolts in 22 mm holes. An M20 bolt in a 22.2 mm hole is not a fitted bolt unless its shank is 22 mm. This is a question to put to the designer, not one to settle by guessing.
- Concrete C25/30 for the foundations and abutments, blinding C16/20, reinforcement BE400S, cover 30 to 35 mm (precast) and 30 to 40 mm (cast in place).

**Practice.** The 2019 retrofit drawing specifies its new plates as S355J2 Z15 + N (45 mm gusset extensions) and S355J0 Z15 + N (25 mm top and bottom plates, 16 mm walls, 20 mm stiffeners). Read them.

*Answer:* all S355, normalized or normalized rolled, with a 15% through-thickness class; the gusset extensions at 27 J at −20 °C, the other plates at 27 J at 0 °C. Minimum yield in EN 10025-2: 355 MPa for the 16 mm walls, 345 MPa for the 20 and 25 mm plates and 335 MPa for the 45 mm gusset extensions. For design under EN 1993-1-1 Table 3.1: 355 MPa up to 40 mm and 335 MPa for the 45 mm plates, unless the National Annex takes the product standard's values. The 2019 drawing uses the 2004 designations; the general plan of 2000 the 1993 ones.

**Trap to test.** Reading Z25 as a strength or G3 as a quality grade; reading S355 as the yield strength of a 45 mm plate; ordering a 1993 designation from a mill today without its current equivalent; taking the bolt size from whichever drawing is read first when two drawings disagree.

**Agent check.** Each grade is parsed into yield strength for the thickness used, Charpy energy and temperature, delivery condition and through-thickness class, with the edition of the standard named and the current equivalent sourced.

### B1.8 Bearings and articulation

**Idea.** The bearing layout decides where the bridge may move. KW51-13 (Figure B1.8) shows four bearings: at the Brussels end a fixed bearing (vast, N1, south) and a bearing fixed along the bridge (langsvast, N2, north); at the Leuven end a bearing fixed across the bridge (dwarsvast, N3, south) and a free one (los, N4, north). The bridge expands away from Brussels, and the south line guides it sideways. The published model can follow this pattern (fixed = 0: N1 restrained in x, y and z, N2 in x and z, N3 in y and z, N4 in z, with kxx = 0 for free sliding), but its default pins all four bearings (B1.5). The drawing leaves the bearings themselves to the contractor: "Oplegtoestel, details hoeklassen, afmetingen platen zijn te bepalen door de aannemer" (the bearing, the fillet weld details and the plate sizes are to be determined by the contractor), with shop drawings submitted for approval.

**Worked example.** The design data on KW51-13 and what they mean:

- Vertical reaction 12,225 kN at each bearing; horizontal 1,800 kN along the bridge at the two Brussels bearings; 1,500 kN across the bridge at the two south bearings; rotations 0.0016 rad about the X axis and 0.0092 rad about the y axis.
- Movement along the bridge at the Leuven bearings: +106 mm "inbegrepen effect eigen gewicht + ballast" (including the effect of self-weight and ballast) and −34 mm "zonder belastingen" (without loads), a range of 140 mm. Movement across the bridge at the two north bearings (N2 and N4), which the south line guides: +11 / −4 mm.
- Temperature alone over the 114.198 m from the fixed to the free end, per 10 K: 13.36 mm with AASHTO's coefficient for steel (6.4.1: 6.5 × 10⁻⁶ per °F, 11.7 × 10⁻⁶ per °C) and 13.70 mm with 12 × 10⁻⁶ per K (EN 1993-1-1 3.2.6).
- The tie stretches under the permanent load: about 20 to 61 mm by the estimate of B1.5, depending on how much of the deck works with the girder. That is why the drawing says the +106 mm includes the effect of self-weight and ballast. The drawing does not split the rest between temperature and other actions.

![Bearing layout, blueprint KW51-13](figures/fig-b1-07-bearings.png)

*Figure B1.8. Schematic layout of the bearings (Schematische voorstelling van de oplegtoestellen), blueprint KW51-13, cropped. Blueprint published by K. Maes, M. van de Velde and G. Lombaert, Zenodo 2025, doi:10.5281/zenodo.17366771, CC BY-NC-SA 4.0, with the permission of Infrabel NV.*

**Practice.** The materials list on the general plan KW51-01A includes "Opleggingen: gefretteerd elastomeerrubber" (bearings: laminated elastomeric rubber), in a list that covers both the concrete works and the steel. The bearing drawing of the superstructure leaves the bearing to the contractor. KU Leuven's paper on the built bridge is titled *Modelling the non-linear behaviour of the pot bearings of railway bridge KW51*. Which tells you what is under the arch?

*Answer:* not the general list: it does not say which bearings it means. The bearing drawing is the document for the superstructure bearings, and it hands the type to the contractor and his approved shop drawings; the research on the built bridge names pot bearings. For a check of the existing bridge, the as-built record (approved shop drawings, inspection) governs, and a model should not assume elastomeric bearings under the arch from the general plan.

**Trap to test.** Fixing both ends along the bridge; reading +106 mm as thermal movement only; taking the bearing type from a general materials list when the bearing drawing hands it to the contractor.

**Agent check.** The restraint pattern of the model is compared bearing by bearing with the bearing drawing; a movement budget states which actions it includes, with the source; the bearing type is taken from the document that governs the bearings, and from the as-built record for an existing bridge.

---

## Part D. The bridge in service

### B1.9 The retrofit and what the monitoring shows

**Idea.** A construction error noticed during inspection was resolved in 2019 by welding steel boxes around the original bolted connections of the diagonals to the arches and the deck (KU Leuven). The retrofit drawing (Figure B1.9a, dated 27/02/2019) is titled *Aanpassing verbindingen hangers* (modification of the hanger connections). It gives the plates and grades of B1.7, a four-coat paint system (C5-I + H), and two notes: the whole of the strengthening elements with the existing hanger between them must be seal-welded airtight, and all dimensions of the existing structure must be verified on site. The monitoring ran before, during and after the work, so the data show what the retrofit changed.

**Worked example.**

- Added mass: boxes at both ends of the 16 diagonals in both planes, 64 boxes of 333 kg each in the model, 21.31 t, 0.92% of the permanent mass of the model. That is an upper bound: the real bridge has mass the model leaves out (B1.2), and the calibrated model of the published modal analysis uses 0.66 m of ballast rather than 0.6 m. If the added mass were spread like the existing mass, with no change of stiffness, every natural frequency would fall by 1 − 1/√1.0092 = 0.46%. The boxes sit at the diagonal ends, so the real shift differs from mode to mode; the model's addmass option computes it.
- Measured, median of the hourly values before (to 15 May 2019) and after (from 27 September 2019): mode 5 from 2.5797 to 2.5709 Hz (−0.34%), mode 6 from 2.9231 to 2.9847 Hz (+2.11%). KU Leuven's plotting script classes both as global vertical modes.
- Temperature changes frequencies too, so the same comparison within one band of steel surface temperature, 0 to 10 °C: mode 5 −0.30% (2,609 hourly values before, 1,282 after), mode 6 +2.10% (2,696 and 1,525). The median steel temperature was 8.0 °C before (the sensor's record starts on 22 November 2018) and 8.6 °C after.
- Mode 6 rose by about 2.1% where added mass would have lowered it slightly: its stiffness went up, consistent with stiffer connections. Mode 5 hardly moved. The published model says the same in its own terms: the diagonal connections, calibrated before the retrofit at 0.78 of the tube's axial stiffness and 0.06 of its out-of-plane bending stiffness (modal_analysis.m), are 0.94 and 0.085 after it (section 10 of model_kw51.m). Module B11 takes these data apart with a temperature model.

![Retrofit drawing, bridge view and steel table](figures/fig-b1-08-retrofit.png)

*Figure B1.9a. Retrofit drawing ST_229_302_-0369_026787_SDE_001 (Aanzicht brug, scale 1:100 on the original), cropped: the two parts of each box around the diagonal ends, the steel table and the notes. Published by K. Maes, M. van de Velde and G. Lombaert, Zenodo 2025, doi:10.5281/zenodo.17366771, CC BY-NC-SA 4.0, with the permission of Infrabel NV.*

![Natural frequencies before, during and after the retrofit](figures/fig-b1-09-frequencies.svg)

*Figure B1.9b. Daily median of the hourly natural frequencies of modes 5 and 6, with the steel surface temperature below, drawn from the tracked modal data of K. Maes and G. Lombaert, Zenodo 2020, doi:10.5281/zenodo.3745914, CC BY-NC-SA 4.0.*

**Practice.** Mode 9, which KU Leuven's script classes as torsional, went from 4.1086 to 4.0771 Hz. Compare with the effect of mass alone.

*Answer:* −0.77% against about −0.46% for the added mass spread like the rest; without a temperature model and the real distribution of the mass, this is too small to call a change of stiffness either way.

**Trap to test.** Reading a frequency change as a change of stiffness without the change of mass and without comparing at the same temperature; reading a drop in frequency during the works as damage.

**Agent check.** Before and after comparisons of natural frequencies are made within a temperature band, with the number of values in each, and against the frequency change that the added mass alone would cause, computed with the mass where it is.

---

## Agent checks from this module

1. Every level used is quoted with its drawing label; a scaled dimension is flagged (B1.1).
2. Inventory closure: masses by member group with lengths, reactions equal to weight, omissions named (B1.2).
3. A design reaction on a drawing is compared only with the same combination (B1.2).
4. A minimum-depth rule is quoted with its scope, and structure is compared with structure (B1.3).
5. For an arch, the horizontal bearing reactions are compared with the thrust (B1.4).
6. The analysis model's supports match the bearing drawing; tie force ≈ M0 / f, with f to the centroid of what works as the tie (B1.5).
7. Members in tension are listed with their alternative load path, or "none" (B1.6).
8. Steel grades are parsed fully, with the yield strength for the thickness used, and mapped to the current standard with a source; conflicts between drawings are raised, not resolved by guessing (B1.7).
9. A movement budget names its actions; the bearing type comes from the governing document (B1.8).
10. Frequency comparisons are made at the same temperature and against the mass change (B1.9).

## Traps to test

- B1.1: one rail level for both ends of a sloping deck.
- B1.2: the drawing's bearing design reaction compared with an unfactored permanent load; ballast over the full girder spacing.
- B1.3: AASHTO's traditional depth quoted as a rule for a railway bridge or a Eurocode; a girder depth compared with a rail-to-underside depth.
- B1.4: a tied arch read as a through arch with thrust in the abutments.
- B1.5: the tie designed for the whole simply supported moment; a model with both ends held giving a small tie force.
- B1.6: two ties read as redundancy.
- B1.7: Z25 or G3 read as a strength; S355 used as the yield of a 45 mm plate; one of two disagreeing bolt callouts taken without a question.
- B1.8: +106 mm read as thermal only; bearing type taken from the general list.
- B1.9: a frequency change read as stiffness without mass and temperature.

## Answer keys and rubrics

The worked examples and practice problems above are their own keys. Eight of them are tasks in the harness: [`str-br-kw51-levels`](../../tasks/str-br-kw51-levels/) (B1.1), [`str-br-kw51-inventory`](../../tasks/str-br-kw51-inventory/) (B1.2), [`str-br-depth-choice`](../../tasks/str-br-depth-choice/) (B1.3), [`str-br-tied-arch-thrust`](../../tasks/str-br-tied-arch-thrust/) (B1.5), [`str-br-tie-elongation`](../../tasks/str-br-tie-elongation/) (B1.5, B1.8), [`str-br-steel-grades`](../../tasks/str-br-steel-grades/) (B1.7), [`str-br-bearing-articulation`](../../tasks/str-br-bearing-articulation/) (B1.8) and [`str-br-retrofit-frequency`](../../tasks/str-br-retrofit-frequency/) (B1.9).

## References to check in the edition in force

AASHTO LRFD (9th edition, 2020, to be checked in the 10th): traditional minimum depths Table 2.5.2.6.3-1; structural steel E and thermal coefficient 6.4.1; Charpy V-notch requirements 6.6.2.1 and Table 6.6.2.1-2. 23 CFR 650.305 (definitions: bridge, NSTM) and 650.311(c) (NSTM inspection interval). BIRM (FHWA-NHI-23-024, 2022): arch bridges 10.1.7, Figure 10.1.63; NSTMs 10.2.1; Sherman Minton Bridge 10.5.6. EN 1993-1-1: material coefficients 3.2.6. EN 10025-2 (non-alloy structural steels) and EN 10164 (through-thickness properties). Clause numbers only; no code text is reproduced.

## Sources and credits

- KU Leuven, Structural Mechanics Section, [KW51 Bridge benchmark](https://bwk.kuleuven.be/bwm/kw51).
- K. Maes, M. van de Velde and G. Lombaert, *Finite element model of railway bridge KW51* (Version 1.0), Zenodo, 2025, [doi:10.5281/zenodo.17366771](https://doi.org/10.5281/zenodo.17366771), CC BY-NC-SA 4.0. Blueprints published with the permission of Infrabel NV.
- K. Maes and G. Lombaert, *Monitoring data for railway bridge KW51 in Leuven, Belgium, before, during, and after retrofitting* (Version 1.0), Zenodo, 2020, [doi:10.5281/zenodo.3745914](https://doi.org/10.5281/zenodo.3745914), CC BY-NC-SA 4.0.
- S. François, M. Schevenels, D. Dooms, M. Jansen, J. Wambacq, G. Lombaert, G. Degrande and G. De Roeck, Stabil: an educational Matlab toolbox for static and dynamic structural analysis, *Computer Applications in Engineering Education* 29(5), 2021, [doi:10.1002/cae.22391](https://doi.org/10.1002/cae.22391).
- FHWA, *Bridge Inspector's Reference Manual*, FHWA-NHI-23-024, 2022 (Figure 10.1.63, credited to FHWA).
- SteelConstruction.info, [Steel material properties](https://www.steelconstruction.info/Steel_material_properties), and SCI Guidance Note 3.02, *Through thickness properties*.
- ArcelorMittal, [A30 Structural steels](https://industry.arcelormittal.com/catalogue/A30/EN), brand correspondence table.
- eurocodeapplied.com, [Steel design properties (EN 1993-1-1 3.2.6)](https://eurocodeapplied.com/design/en1993/steel-design-properties).
