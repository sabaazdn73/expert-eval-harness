# A Review Notebook for Civil Engineers to Evaluate Frontier Models

A structural engineering review, module by module, written for two readers: the engineer who wants the fundamentals back in hand, and the evaluator who needs to know where an AI model's structural reasoning can go wrong and how to check it.

Each module has the same parts:

- the idea, in plain words;
- a worked example with a figure, every number computed in a script, checked two ways and checked again by an independent reviewer;
- a practice problem with its answer;
- a trap to test on AI models;
- the check an AI review agent should run, computed by a tool rather than recalled.

Selected examples become tasks in this harness, with numerical checks, a rubric and the expert's notes, so the traps can be measured on Claude and Gemini models. The traps are hypotheses: errors to test on Claude and Gemini models.

Code clauses are pointers to check in the edition in force. No code text is reproduced.

## Modules

| # | Module | Status | Harness tasks |
|---|---|---|---|
| 1 | [Load path and static equilibrium](module-01-load-path.md) | Written, 31 sections with 34 figures | [`str-lp-*`](../../tasks/) (8) |
| 2 | [Loads and load combinations](module-02-loads.md) | Written, 28 sections with 28 figures (ASCE 7-22 and Eurocodes) | [`str-ld-*`](../../tasks/) (8) |
| 3 | [Structural analysis](module-03-analysis.md) | Written, 23 sections with 23 figures (ACI 318-19 and Eurocodes) | [`str-an-*`](../../tasks/) (8) |

## Bridge modules

The bridge modules follow one real bridge, railway bridge KW51 in Leuven, Belgium, from its published drawings, finite element model and monitoring data (KU Leuven, CC BY-NC-SA 4.0, with the permission of Infrabel NV). The US side uses AASHTO LRFD and FHWA's Bridge Inspector's Reference Manual; the European side the Eurocodes and the EN product standards.

| # | Module | Status | Harness tasks |
|---|---|---|---|
| B1 | [Bridge types and choosing the system](module-b1-bridge-types.md) | Written, 9 sections with 10 figures | [`str-br-*`](../../tasks/) (8) |
| B11 | [Inspection, rating and monitoring](module-b11-inspection-monitoring.md) | Written, 8 sections with 4 figures | [`str-br-*`](../../tasks/) (8) |
| B2 to B10, B12 | Loads, analysis, deck, prestressed girders, composite steel and fatigue, bearings and joints, substructure, seismic, construction, rehabilitation | Planned | |

Modules B1 and B11, their figures (except the FHWA photograph in B1, which is public domain) and their tasks are shared under CC BY-NC-SA 4.0: see [LICENSE-KW51.md](LICENSE-KW51.md).

Also on the web: [tnega.app/notebook](https://www.tnega.app/notebook/).
