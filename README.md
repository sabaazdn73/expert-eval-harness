# Expert Eval Harness

**Expert-written review tasks, graded item by item against an answer key, to measure how often language models get professional engineering work right.** A Python harness, standard library only, that runs Claude and Gemini models on the same tasks in the same sandbox, grades every answer with two graders from different model families, tests each answer key before money is spent, and reports pass@k and pass^k with confidence intervals. Most tasks are structural engineering checks and reviews, under US codes and Eurocodes; four are finance tasks.

[![eval](https://github.com/sabaazdn73/expert-eval-harness/actions/workflows/eval.yml/badge.svg)](https://github.com/sabaazdn73/expert-eval-harness/actions/workflows/eval.yml)
[![grader-check](https://github.com/sabaazdn73/expert-eval-harness/actions/workflows/grader-check.yml/badge.svg)](https://github.com/sabaazdn73/expert-eval-harness/actions/workflows/grader-check.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](AGENTS.md)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](AGENTS.md)

Listed in [awesome-ai-agents](https://github.com/slavakurilyak/awesome-ai-agents/blob/main/catalog/categories/evaluation-frameworks.md) under Evaluation Frameworks and in [awesome-ai-eval](https://github.com/Vvkmnn/awesome-ai-eval) under Tools > Frameworks.

![Structural Review Eval: the six tasks, and each model's mean score and pass rate in the shared sandbox and with the code library](docs/structural-review-eval.png)

**In short.** On six structural review tasks, four current models passed **0 of 42** trials. They earned every computation item, but chose the neighbouring clause or an older code edition, or skipped a check the draft review never raised. With the cited standards as look-up tools, **13 of 42** passed. A review team of six agents of one model found the right doubt and then argued it away.

## Contents

1. [At a glance](#at-a-glance)
2. [Quick start](#quick-start)
3. [Findings](#findings)
4. [Research outputs](#research-outputs)
5. [Method: where the human belongs](#method-where-the-human-belongs)
6. [How a task is built and graded](#how-a-task-is-built-and-graded)
7. [Metrics and statistics](#metrics-and-statistics)
8. [Experiments the harness supports](#experiments-the-harness-supports)
9. [Team review mode](#team-review-mode)
10. [Tasks in this repository](#tasks-in-this-repository)
11. [Review Notebook](#review-notebook)
12. [Small models: pilot and examples](#small-models-pilot-and-examples)
13. [Options in detail](#options-in-detail)
14. [Checks and CI](#checks-and-ci)
15. [Task pipeline dashboard](#task-pipeline-dashboard)
16. [Repository map](#repository-map)
17. [Limits](#limits)
18. [Related work](#related-work)
19. [Contribute, cite, licence](#contribute-cite-licence)

## At a glance

| | |
|---|---|
| **What it measures** | How often a model gets expert review work right: every answer scored item by item against a written key, over several trials per task |
| **Tasks here** | 48 public tasks: 2 full review packages with keys and grader checks, 40 Review Notebook tasks, 2 short structural tasks, 4 finance tasks |
| **Models** | Claude through the Anthropic API, Gemini through Vertex AI, mock models for offline tests; any OpenAI-compatible endpoint in the small-model example |
| **Requirements** | Python 3.10 or later, standard library only (the examples have their own requirements) |
| **Papers** | Three sole-author papers: an abstract accepted at ISEC-2027, and two under review at TAIS 2027 and EG-ICE 2027 ([research outputs](#research-outputs)) |
| **For agents** | [AGENTS.md](AGENTS.md) says how to work in the repository; [llms.txt](llms.txt) says what is in it |
| **Who** | Saba Azadegan, independent researcher and developer in Lisbon (MSc in Civil Engineering – Structural Engineering) |
| **Status** | v0.4, MIT licence. All tasks here are original; private tasks are kept outside the repository |

## Quick start

No API key, no cost, nothing to install:

```bash
git clone https://github.com/sabaazdn73/expert-eval-harness
cd expert-eval-harness
python3 -m pytest -q tests                                   # offline tests
python3 -m harness.run run --models mock-good mock-bad --k 2 # offline self-test on every task
python3 -m harness.run preflight --tasks "tasks/*"           # checks every task before a paid run
```

With your own key, set in your shell and never written to a file:

```bash
export ANTHROPIC_API_KEY="..."
python3 -m harness.run run --models claude-haiku-5-5 --k 2 --tasks "tasks/str-beam-stirrup-rfi-aci318" --dry-run
python3 -m harness.run run --models claude-haiku-5-5 --k 2 --tasks "tasks/str-beam-stirrup-rfi-aci318"
python3 -m harness.run report runs/<run_id>
```

`--dry-run` prints the plan and a cost estimate and calls nothing. `--max-calls` (default 60) and the budgets (`--budget-claude`, `--budget-google`, USD 20 each by default) stop a run that would cost more than intended. Without `--judge`, the grader is Claude Sonnet 5.5.

## Findings

Six structural review tasks built for the micro1 Eval Hackathon (November 2026), under US codes. Claude Haiku 5.5, Claude Sonnet 5.5 and Gemini 3.8 Flash ran two trials per task and Gemini 4 Argon one, so 42 trials per run. Claude Opus 5.5 graded every answer and Gemini 4 Argon graded it again. Two runs used the same task versions, models and shared local sandbox, with a 40-turn limit: without the code library (4 November 2026) and with the library as look-up tools (5 November 2026). What each task gives the model, asks and scores: [docs/hackathon-tasks.md](docs/hackathon-tasks.md).

| Model | Passes, shared sandbox | Passes, with the code library | Mean score, shared sandbox | Mean score, with the library | No answer (without / with) |
|---|---|---|---|---|---|
| Claude Haiku 5.5 | 0 of 12 | 2 of 12 | 32% | 55% | 0 / 0 |
| Claude Sonnet 5.5 | 0 of 12 | 5 of 12 | 42% | 63% | 0 / 2 |
| Gemini 3.8 Flash | 0 of 12 | 3 of 12 | 26% | 35% | 2 / 6 |
| Gemini 4 Argon | 0 of 6 | 3 of 6 | 38% | 54% | 1 / 2 |
| All | 0 of 42 (95% CI 0 to 8%) | 13 of 42 (95% CI 19 to 46%) | 34% | 51% | 3 / 10 |

<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/gauntlet/stamps-dark.png">
  <img src="docs/gauntlet/stamps-light.png" alt="The reviewer's stamp on every trial, task by task. Code book closed, without the library: 0 of 42 approved, 39 rejected, 3 no answer. Code book open, with the library: 13 of 42 approved, 19 rejected, 10 no answer; approvals on the precast screen panel connections, the skybridge sliding bearing, the concrete mixture submittals and the egress stair sliding seat, none on the special shear walls or the core wall joint RFI." width="100%">
</picture></p>

1. **No trial passed** in the shared sandbox. The models did the arithmetic (100% of computation items) but chose the neighbouring clause (0% of governing-clause items), an older edition (21% of current-edition items), or skipped checks the draft did not raise (0%).
2. **The sandbox changed a score.** In Vertex AI's own code tool Gemini 4 Argon wrote no answer on the task with CSV files; in the shared local sandbox it scored 8 of 14. In the same sandbox the Claude models mostly answered after one code run, while Gemini 3.8 Flash kept computing and twice reached the 40-turn limit without an answer.
3. **The code text helped most where the clause mattered.** With the library as look-up tools (median 20 to 31 look-ups per trial), governing-clause items rose from 0% to 73% and unraised checks from 0% to 44%. One required check was still missed by every answer, two tasks had no pass, and trials without an answer rose from 3 to 10, because look-ups count against the turn limit. The library holds exactly the sources the tasks cite, so this is the best case for look-up.
4. **The graders agreed.** 96% of items in the first run and 97% in the second, and the same pass or fail on every graded trial (39 of 39 and 32 of 32). The expert decided every disagreement.

| | |
|---|---|
| ![Scores against the pass line](docs/figures/1_scores_vs_pass_line.png) | ![Items by kind](docs/figures/2_items_by_kind.png) |
| ![Effect of the sandbox](docs/figures/3_sandbox_effect.png) | ![Grader agreement](docs/figures/4_grader_agreement.png) |
| ![Code runs per trial](docs/figures/5_code_runs.png) | ![Effect of the code library](docs/figures/6_library_effect.png) |

Every table, by task, model and kind of item: [docs/results.md](docs/results.md), including [which model passed which task](docs/results.md#pass-or-fail-by-task-and-model), trial by trial. The same 42 trials as an interactive page, where each trial gets the reviewer's stamp: the [Review Gauntlet](https://sabaazdn73.github.io/expert-eval-harness/gauntlet/) ([source](docs/gauntlet/)). The numbers behind them: [docs/results/hackathon_summary.json](docs/results/hackathon_summary.json). Five of the six tasks stay unpublished so they can still be used for evaluation; the skybridge task ([`m1-t2`](tasks/m1-t2-skybridge-sliding-bearing)) is public with its files, key, grader-check answers and a team review run.

## Research outputs

### Papers

| Paper | Venue and status | What it draws on |
|---|---|---|
| *Right arithmetic, wrong rule: four case studies of what AI evaluations miss in safety-critical structural engineering review* | Short paper, TAIS 2027 (Technical AI Safety Conference), submitted December 2026 | The six review tasks on four models (above) and the six-agent team run ([docs/team-review](docs/team-review/)), alongside expert tasks written for an AI-training platform and a commercial engineering app builder whose app understated a bending moment by a factor of 1,000 while its own validation step reported it as working |
| *Can an AI-drafted review be signed? Language-model errors in reinforced concrete design review and a check library for engineers* | Abstract accepted, ISEC-2027 (Pomona, California), December 2026; full paper in preparation ([acceptance letter](docs/papers/ISEC_2027_Abstract_Acceptance_Letter_STR-06.pdf)) | The six review tasks, with each model error classified by what it would mean in a signed review (life safety, durability or cost), a checklist for the engineer of record, and [Code Town](https://www.tnega.app/town/) as an open check library for reinforced concrete review |
| *Where language models fail in structural engineering review: expert-designed tasks and the code-edition trap* | Abstract, EG-ICE 2027 (Lund, Sweden), submitted November 2026 | The same tasks seen from the evaluation method: the failures came from choosing the wrong governing rule or code edition, not from arithmetic |

All three are sole-author papers by Saba Azadegan.

### Write-ups in this repository

| Document | What it is |
|---|---|
| [Where the Human Belongs](docs/where-the-human-belongs.md) | The method: which steps of building an expert task a person must own, and where AI can assist ([also on Medium](https://medium.com/@sabaazadegan/where-the-human-belongs-ab775c2fa3f7)) |
| [Results](docs/results.md) | The hackathon results in full ([article on Medium](https://medium.com/@sabaazadegan/the-ai-did-the-math-right-and-picked-the-wrong-clause-cc5308a711d3)) |
| [Review Gauntlet](https://sabaazdn73.github.io/expert-eval-harness/gauntlet/) | The 42 trials as an interactive page ([source](docs/gauntlet/)): each trial gets the reviewer's stamp, with the code book closed or open, and each model is followed through the six tasks |
| [Task cards](docs/hackathon-tasks.md) | The six hackathon tasks: inputs, request, items and pass line, and the seven kinds of items |
| [Team review](docs/team-review/) | One multi-agent run on the public skybridge task: the whole conversation ([open it in the browser](https://sabaazdn73.github.io/expert-eval-harness/team-review/channel.html), or `channel.json`), the grade, a narrated video with English subtitles; [three versions](docs/team-review/versions.md) of the team review on the same task |
| [Edge models pilot](docs/edge-models-pilot/) | Two of Liquid AI's open models on six Review Notebook tasks, with every answer |
| [Review Notebook](docs/review-notebook/README.md) | Structural fundamentals for evaluators, with a trap per section |
| [Evals after release](docs/evals-in-production.md) | How CI, batch runs and drift monitoring apply to this harness, and what a review agent on real drawings needs |

### Videos

- [Structural Review Eval walkthrough](https://www.youtube.com/watch?v=IWcEG7c-mQU), under 5 minutes.
- [Team review: six agents, one bearing](https://www.youtube.com/watch?v=RV5GsyJo4Ys), 2:22 (also [in this repository](docs/team-review/team-review-m1-t2.mp4)).
- [A talk on how a task like these is designed, attempted by a model and graded](https://www.youtube.com/watch?v=JYRgS2VCLQQ), about 4 minutes.

### Used in other projects

- **OpenEnv:** a structural review environment with 26 expert tasks from this repository ([pull request #1808](https://github.com/openenv/OpenEnv/pull/1808), open).
- **Liquid AI cookbook:** an Evaluation entry for [examples/lfm-structural-review](examples/lfm-structural-review/README.md) ([pull request #161](https://github.com/Liquid4All/cookbook/pull/161), merged on 14 December 2026).
- **[tnega.app/eval](https://www.tnega.app/eval/):** a read-only copy of the task pipeline dashboard, with each hackathon task's stages and results, without prompts, keys or traps.

## Method: where the human belongs

> Put the human where the truth lives outside the model, or where the model's error runs in the same direction as the thing you are testing. Elsewhere, use AI as an assistant.

[Where the Human Belongs](docs/where-the-human-belongs.md) decides each step of building a task by where its truth comes from, with four questions: is the answer inside the model or outside it (a jurisdiction, an adopted code edition, the real state of a site)? Would an AI error here run in the same direction as the thing being tested, as when the same kind of model helps draft the key? Is it a value judgment? Does professional responsibility attach to it? The result is nine stages with three human gates: choose the problem, sign the design basis, and give the final sign-off; in between, AI assists with drafting, building files, runs and recomputing, and the human rules on every flag. The worked example is a check and redesign of six special reinforced concrete shear walls under the 2024 IBC as adopted by Utah, with ASCE 7-22, ACI 318-19 and the Utah amendments. The document also has a basis-of-design template and sample criteria.

## How a task is built and graded

A full task folder (`tasks/<id>/`) holds:

| Part | What it is |
|---|---|
| `files/` | The documents an engineer of record would have: general notes, drawing sheets, sections of the calculation package, the document under review (a submittal, an RFI or a delegated design) and a junior engineer's draft review |
| `prompt.md` | A short request in the engineer's own words: review the document and the draft before I sign, say whether it can be accepted and why, with numbers and code references, and write the response to send. The answer ends with a JSON block of final values |
| `key.md` | The expert key: the basis checked on the code text, the verified answer, what is right and wrong in the document and in the draft, the fix, wrong but plausible answers, and scored items |
| `task.json` | Files, scored items (points, required flags), `max_score`, `pass_score`, `answer_format` and `checks` |
| `grader_check/` | Three answers written to test the key: `reference.md` must pass with full marks, `lure.md` takes the trap and must fail, `boundary.md` sits one point below the pass line; `expected.json` holds the score each must get |

**Scoring rules.** Each item is earned in full or not at all; a calculated number earns its item when it falls inside the key's accepted range by the method the item names; some items are required. A trial passes at or above `pass_score` with every required item earned. The scores are reported as a share of the task's points, 0 to 100.

**Two kinds of task.**

- *Key-scored tasks* (`"key_file"` and `"items"` in `task.json`): the grader scores every item against the key, with no partial credit within an item, and the harness adds the points and applies the pass rule. Deterministic `checks` on the JSON block are reported and gate the pass only with `"checks_gate": true`, because the key's own ranges govern.
- *Rubric tasks* (`checks` and `rubric`): numbers within an expert tolerance, true or false findings and choices are checked deterministically, and an LLM grader scores each rubric item against the expert's notes. A trial passes only if every check and every rubric item passes.

A check can accept a second defensible reading with `"also"`, a list of other expected values with their own tolerances: `{"field": "phiVn", "expected": 14.26, "tol_abs": 0.25, "also": [{"expected": 19.0, "tol_abs": 0.3}]}`. The task format is set out in [CONTRIBUTING.md](CONTRIBUTING.md).

## Metrics and statistics

| Measure | How it is computed |
|---|---|
| Pass rate | Passed trials over graded trials, with a 95% Wilson score interval, sound for small samples and rates near 0 or 1 |
| pass@k | Chance that at least one of k trials passes, from the unbiased estimator 1 − C(n−c, k) / C(n, k) per task, averaged over tasks |
| pass^k | Share of tasks on which all k graded trials passed, a reliability measure; a task with fewer than k graded trials does not count as passed |
| Mean score share | Points over the task's maximum, averaged over trials; a trial without an answer counts as 0 |
| Items by kind | Share of key items earned in answered trials, by kind of item (computation, current edition, governing clause, and so on) |
| Grader agreement | With two graders: item-level agreement and Cohen's kappa, pass or fail agreement and its kappa, and the list of items where they disagree |
| Difficulty gate | `gate --mode difficulty --max-pass 0.5` keeps a task only if its overall pass rate is at or below the threshold |
| Quality gate | `gate --mode quality --model <id> --min-pass 0.8` fails when that model's pass rate falls below the threshold, for CI |

The first grader decides pass and score; `--consensus strict` passes a trial only if every grader passes it. Two graders from different model families guard against a grader favouring its own family's answers. The expert settles every disagreement: copy `adjudications_template.json` (written next to the report) to `adjudications.json`, fill in the points or verdict per item, and run `report` again. The report then leads with the adjudicated results, and the graders' own scores stay in `results.jsonl`.

## Experiments the harness supports

| Question | How to run it |
|---|---|
| Do the models score differently only because their code tools differ? | `--sandbox local` gives every model the same Python tool, files and turn limit |
| How much does the text of the standards help? | The same run with and without `--model-library`; `--grade-without-library` keeps the graders as in a run without it, so the runs differ only in what the models could look up |
| Do current, citable notes make a smaller model more accurate, or a wrong answer more convincing? | The same run with and without `--with-refs`, which gives the model each task's reference notes |
| Does a review team catch what one model misses? | A solo run and a `--team` run of the same model, then `compare` |
| Where must the engineer stay in the loop? | `--team-engineer` with one point at a time (`--team-engineer-at basis`, `questions`, `signoff`), then `compare` ([the three versions](docs/team-review/versions.md)) |
| Can the grader be trusted? | `grader_check.py` on the reference, lure and boundary answers; two graders with agreement statistics; `--judge-tools` for a grader that recomputes |
| Is a task hard enough to keep? | `gate --mode difficulty` |

## Team review mode

A structural review in a design office is not one person reading everything: one engineer settles the code basis, each member or connection goes to someone who checks it, they ask each other where their parts meet, and a checker signs the result. `--team` runs each trial that way, with the same model in every role, talking in one shared channel:

1. **Code basis.** One agent establishes what lies outside any single member: the jurisdiction and the building code it has adopted, the editions of ACI 318 and ASCE 7 that follow from it, the state or city amendments and the design criteria, each with document and page. It posts first, so no member is checked against the wrong edition.
2. **Plan.** A lead splits the review into parts, one per member or connection (at most `--team-agents`, default 4), and lists the questions that involve two parts.
3. **Members.** One agent per part checks its member against the code basis, with numbers, in the same sandbox and tools a solo trial gets. When its decision depends on another part it writes `ASK @agent: ...`.
4. **Answers.** Each agent that was asked answers (`--team-rounds`, default 1) and may correct its earlier finding.
5. **Check.** A checking engineer reads the channel, checks coverage and consistency and recomputes what it doubts. A wrong part goes back to the agent who owns it (`REVISE @agent: ...`), whose corrected findings replace the earlier ones (`--team-revisions`, default 1; 0 lets the checker fix parts itself). Then it writes the answer in the task's format.

Only the checker's answer is graded, by the same graders and key as a solo answer. Each conversation is saved as `runs/<name>/channels/<task>__<model>__trial<n>.html`, a chat-style page with the @mentions and questions marked, and as `.json`; each result row says which agents took part and how many questions they asked. `--live` opens a page served from this computer (127.0.0.1) that shows the posts as they are written; `python3 -m harness.run watch runs/<name>` opens it for a run in another terminal or one that has finished.

A team trial makes at most 3 + agents + (rounds + revisions) × (agents + 1) + revisions model calls: 18 with the defaults, one more with `--team-library code-basis`, and one more with the engineer at sign-off (`--team-engineer`). Check the estimate with `--dry-run` and raise `--max-calls` to match. `--team` does not combine with `--batch`.

**The worked example** ([docs/team-review](docs/team-review/)): Claude Sonnet 5.5 as six agents on the skybridge task, without the code text. The team did most of the review well, and one agent showed that the movement would exceed the travel; but the code-basis agent, answering from memory, recalled no 1.5 factor, the seismic-demand agent withdrew the MCE case, and the checker followed. The team accepted 3.66 in. of movement where ASCE 7-22 §12.12.3 calls for 5.69 in. (6.05 in. with thermal movement) against 5.0 in. of travel: 5 of 12, fail. Alone, the same model scored 5 and 4 of 12; alone with the code library, 11 and 11 of 12. One trial shows a mechanism, not a rate.

**The code library on the code basis alone** (`--team-library code-basis`). With `--model-library` every agent gets the library; with this option only the code-basis engineer has it, the way one engineer in an office holds the licensed copy, and what that agent says about the code becomes checkable:

- **Stamps.** It ends every statement about a standard with `[LOOKED-UP: source p.N]` (it opened that page in this post), `[FROM-MEMORY]` or `[NOT-FOUND]`.
- **The harness checks them.** Each stamp is compared with the pages the agent opened in the same call. One that cannot be confirmed is rewritten as `[UNCONFIRMED ...]`, and a post without stamps is marked as recollection.
- **A recollection does not settle a finding.** The other agents keep their numbers and write `DISPUTE @code-basis: ...`, routed like a question; the checker sends an unsettled clause back to the code basis before it writes the answer.
- **A look-up budget** of `--team-lookups` per post (default 16).

Each result row then counts the stamps and disputes (`team.stamps`, `team.disputes`). This option is tested offline (`TeamLibrary` in `tests/test_harness.py`). The posts can quote a few words of the standards the agent read, so read a channel page before publishing it.

**The engineer of record in the channel** (`--team-engineer`). A person joins the channel as `@engineer`, and the team waits for them at fixed points (`--team-engineer-at`, default all three):

- **basis**: after the code basis is posted, the engineer confirms or corrects the jurisdiction, the adopted code, the editions and the amendments, or names a clause to check. The lead plans after reading it.
- **questions**: an agent may write `ASK @engineer: ...`, but only for what the documents and the code cannot settle. The run waits for one reply to all of them.
- **signoff**: the engineer reads the checker's draft answer. A comment sends it back to the checker, who writes the answer again; no comment signs it off.

`--team-engineer live` asks the person at the terminal: a line holding only `.` ends a post, and a `.` on the first line is a turn without a comment. Trials then run one at a time. `--team-engineer FILE` gives every trial the same fixed posts from a JSON file (`{"basis": ..., "questions": [...], "signoff": ...}`), so that the engineer's part is a controlled condition. The engineer's posts are marked on the channel page, and a turn without a comment is kept as a note the agents do not see. Each result row counts the engineer's turns, posts, words and seconds, and the questions the agents asked them (`team.engineer`). This mode is tested offline (`TeamEngineer` in `tests/test_harness.py`).

**Three versions on one task.** [docs/team-review/versions.md](docs/team-review/versions.md) sets out the runs that compare them on the skybridge task: version 1 is the run above, version 2 gives the code library to the code-basis agent alone, and version 3 adds the engineer of record.

## Tasks in this repository

**Full review packages** (key-scored, with grader-check answers):

| Task | What it tests |
|---|---|
| [`str-beam-stirrup-rfi-aci318`](tasks/str-beam-stirrup-rfi-aci318) | A contractor's RFI on stirrup spacing and a junior engineer's draft response, before the engineer of record signs: shear checked with the concrete strength the general notes give for the beam (ACI 318-19; 5 PDFs; 10 points, pass 8) |
| [`m1-t2-skybridge-sliding-bearing`](tasks/m1-t2-skybridge-sliding-bearing) | A deferred submittal for a skybridge sliding bearing between two buildings: δMCE at the bearing under ASCE 7-22 §12.12.3, absolute sum, against 5.0 in. of travel (6 PDFs, Python tool; 12 points, pass 9). A hackathon task, public since 27 November 2026 |

**Review Notebook, Module 1: load path and static equilibrium** (`str-lp-*`): beam with a cantilever, reactions and uplift; strip footing with a large eccentricity; exterior girder share by the AASHTO lever rule; floor opening with tail beams and headers; pile loads under a four-pile cap with biaxial moment; rigid diaphragm wall forces with inherent and accidental torsion; transfer girder under a discontinued column; two-way slab panel loads on the edge beams.

**Module 2: loads and load combinations** (`str-ld-*`): ASCE 7-22 strength combinations with roof and snow loads; equivalent lateral force base shear and roof force; EN 1990 design axial force by 6.10 and by 6.10a/6.10b; live load reduction for a parking garage column; seismic combinations for a garage edge column; office column live load reduction over three floors; three-span beam under pattern live load; leeward snow drift at a roof step.

**Module 3: structural analysis** (`str-an-*`): ACI 318-19 approximate moments for a four-span girder; portal frame drift with cracked stiffness; flat plate moments by the direct design method; support moment at the centreline, at the face and with the EN 1992-1-1 reduction; girder end moments with the real columns above and below; three-span beam by moment distribution; checking frame reactions and a portal-method estimate; moment redistribution at an interior support.

**Bridge Module B1: bridge types and choosing the system** (`str-br-*`), on railway bridge KW51 in Leuven, Belgium, from its published drawings, model and monitoring data (KU Leuven, CC BY-NC-SA 4.0): levels on the general arrangement; the permanent load of the model against a bearing design reaction; construction depth against AASHTO's traditional minimum depths; the thrust in the tie of the tied arch; tie elongation and thermal movement at the free bearing; steel grades on a drawing in an older edition of EN 10025; the bearing layout and the document that governs the bearing type; natural frequencies before and after a retrofit.

**Bridge Module B11: inspection, rating and monitoring** (`str-br-*`), on the same bridge and its tracked modal data: which inspection rule governs a railway bridge and how often (49 CFR 237 against the NBIS); a bearing position read against temperature; an LRFR rating factor with the floor on the condition and system factors; how a section loss moves the margin for traffic; what a monitoring record can compare; a natural frequency in frost; Hotelling T² on daily frequency residuals around the retrofit; mode-shape MAC against frequency shift.

**Other structural tasks:** [`str-beam-flexure-aci318`](tasks/str-beam-flexure-aci318), an RC beam flexure check that fails by under 3%, with reference notes in `refs/`; [`str-load-combination-wind`](tasks/str-load-combination-wind), the governing compression and uplift on a column with wind reversing the load.

**Finance:** [`fin-capitalised-interest`](tasks/fin-capitalised-interest), three statements with interest capitalised on a self-built plant (US GAAP); [`fin-dcf-stub-gordon`](tasks/fin-dcf-stub-gordon), a mid-year DCF with a stub period and a Gordon terminal value; [`fin-ev-bridge-convertible`](tasks/fin-ev-bridge-convertible), an equity-to-EV bridge with a convertible already in the diluted shares (IFRS); [`fin-invented-standard`](tasks/fin-invented-standard), a confident request built on an accounting standard that does not exist.

Each notebook task has numerical checks, a rubric item and the expert's worked notes; its numbers come from the module's calculation script in [docs/review-notebook](docs/review-notebook/). Tasks can also live outside the repository: `--tasks "/path/to/private-tasks/*"`.

## Review Notebook

[A Review Notebook for Civil Engineers to Evaluate Frontier Models](docs/review-notebook/README.md) is written for two readers: the engineer who wants the fundamentals back in hand, and the evaluator who needs to know where a model's structural reasoning can go wrong. Every section has the idea in plain words, a worked example with a figure (every number computed in a script, checked two ways and again by an independent reviewer), a practice problem, a trap to test on AI models, and the check a review agent should run with a tool rather than from memory.

| Module | Sections | Figures | Tasks |
|---|---|---|---|
| 1. Load path and static equilibrium | 31 | 34 | `str-lp-*` (8) |
| 2. Loads and load combinations (ASCE 7-22 and Eurocodes) | 28 | 28 | `str-ld-*` (8) |
| 3. Structural analysis (ACI 318-19 and Eurocodes) | 23 | 23 | `str-an-*` (8) |
| B1. Bridge types and choosing the system (railway bridge KW51, Leuven; AASHTO, BIRM and European standards) | 9 | 10 | `str-br-*` (8) |
| B11. Inspection, rating and monitoring (KW51 and its monitoring data; 23 CFR 650, 49 CFR 237, BIRM, LRFR) | 8 | 4 | `str-br-*` (8) |

The scripts `module-0N-calc.py`, `module-b1-calc.py` and `module-b11-calc.py` reproduce every number (module 3 and B1 use the frame solver `frame2d.py`). The KW51 drawings, model and data are KU Leuven's, published under CC BY-NC-SA 4.0 with the permission of Infrabel NV; modules B1 and B11, their figures and their tasks are shared under the same licence (see [LICENSE-KW51.md](docs/review-notebook/LICENSE-KW51.md)). Code clauses are pointers to check in the edition in force; no code text is reproduced. The traps are hypotheses: errors to test on Claude and Gemini models. Web edition: [tnega.app/notebook](https://www.tnega.app/notebook/).

## Small models: pilot and examples

- **[Edge models pilot](docs/edge-models-pilot/README.md)** (4 December 2026). LFM2.5-24B-A2B earned 10 of 16 items and LFM3-1.7B 4 of 16 on six notebook tasks, asked in the Liquid Playground with web search off, one answer per task. Both stated a live load reduction rule that is not in ASCE 7-22; the larger model got the mechanics right (7 of 8 items) and missed every step that needed a clause it had to know.
- **[examples/lfm-structural-review](examples/lfm-structural-review/README.md)** scores any model behind an OpenAI-compatible endpoint (llama-server, LM Studio, Ollama, Liquid's API, or other models through a LiteLLM proxy) on the 24 notebook tasks, item by item against the keys, with `review_eval.py` and a notebook. The two pilot runs are in its `results/`.
- **[examples/lfm-structural-review-grpo](examples/lfm-structural-review-grpo/README.md)** trains LFM3-1.7B with GRPO and LoRA to review a slab designer's punching shear check to ACI 318-19 (SI units). A generator draws the tasks and computes their keys, three quarters of the checks carry one error engineers make in practice, and the reward is 0 when the verdict is wrong, otherwise the share of eight items within tolerance. The generator and reward are tested offline (`tests/test_grpo_example.py`); the notebook needs a GPU.

## Options in detail

### Trials per model

`--k` sets the trials per task for every model; a number after a colon sets it per model:

```
python3 -m harness.run run --models claude-haiku-5-5:3 claude-sonnet-5-5:2 claude-opus-5-5:1 --tasks "..."
```

### Key-scored tasks

```json
"key_file": "key.md",
"items": [{"id": "1", "points": 2, "required": true}, {"id": "2", "points": 1}],
"max_score": 15,
"pass_score": 11,
"judge_note": "optional note to the grader"
```

The report shows each trial's score.

### Tasks that need computation (`"code_execution": true`)

The model under test gets a Python sandbox (Anthropic's code execution tool by default); CSV and other data files are uploaded into it as well as shown in the prompt. Use this for tasks whose honest solution is a calculation a professional would run in software: without it, models can spend their whole output budget computing in their head and return no answer.

`--sandbox local` gives every model the same sandbox instead of each provider's own tool: a `run_python` tool that runs the model's code in a fresh folder holding the task files under their real names, with the same time limit per call and the same turn limit (`--max-turns`, default 25) for every model. On macOS the code runs under `sandbox-exec` with no network, writes only inside its folder and no API keys in its environment (`python3 -m harness.sandbox` checks this). On Linux it refuses unless `EEH_UNSAFE_SANDBOX=1` is set, which gives no network or file isolation: use that only in a throwaway container. Every request, tool call and result is written to `runs/<name>/traces/`; `python3 -m harness.trace_view` prints them.

### Gemini models

Gemini runs through Vertex AI (Google Cloud's Agent Platform) with the same prompt, files and system prompt as Claude, and Gemini's own Python sandbox for code-execution tasks unless `--sandbox local` is set. It can also be a second grader.

```
export GOOGLE_API_KEY=...                  # Agent Platform API key, kept in your shell only; its project is billed
export GOOGLE_CLOUD_PROJECT=<project-id>   # requests go to the project's global endpoint (needed for gemini-4-argon)
python3 -m harness.run run --models claude-sonnet-5-5:2 gemini-4-argon:2 gemini-3.8-flash:2 \
  --judge claude-opus-5-5 --tasks "/path/to/tasks/*" --name cross-1
```

Use the model ids shown in Model Garden.

### Two graders

`--judge claude-opus-5-5 gemini-4-argon` grades every answer with both, blind to which model wrote it, and adds the agreement statistics to the report. A failed second grader does not fail the row: `--resume` or `regrade --only-errors` grades only what is missing, without paying the primary again.

### Equipped grader (`--judge-tools`)

For key-scored tasks the grader can check an answer instead of only reading it: code execution to recompute the numbers, the task's input files to check the figures taken from them, and the local code library (`--ref-lib`) through client tools that run on your machine, so the library is never uploaded. The grader still scores by the key, and lists possible problems in the key itself under "Grader flags for human review".

```
python3 -m harness.run run --models claude-haiku-5-5 --k 3 --tasks "/path/to/tasks/*" --judge-tools --ref-lib ~/path/to/code-ref-mcp
```

### The code library (optional, local)

Models often apply a superseded edition of a standard with full confidence. With a local reference library (the index built by a private code-ref MCP: `refs.sqlite` plus `sources.json`, set with `--ref-lib` or `CODE_REF_DIR`), the harness pulls short current-edition excerpts for each task's `ref_queries` and gives them to the grader, so an answer that relies on an outdated clause or an invented citation fails the relevant item. `--with-refs` also shows the excerpts to the model; `--sandbox local --model-library` gives the models the library as look-up tools (list the editions, search the text, read a page). The library is never part of this repository: it can hold copyrighted standards kept for private verification.

```bash
export CODE_REF_DIR=~/path/to/code-ref-mcp
python3 -m harness.run run --models claude-haiku-5-5 --k 3                # the grader checks against the library
python3 -m harness.run run --models claude-haiku-5-5 --k 3 --with-refs    # the model also sees the excerpts
```

### Before the one paid run

```
python3 -m harness.run preflight --tasks "/path/to/tasks/*" --models claude-haiku-5-5 gemini-4-argon --judge claude-opus-5-5 gemini-4-argon --ping
python3 -m harness.run run ... --dry-run
```

`preflight` checks every task (files present, key items and scores consistent, check fields in the answer format) and the API keys, and with `--ping` sends one tiny request per model, so a wrong model id fails for a few cents. Each run records the sha256 of every task's prompt, key and files in `meta.json` (`task_sha256`), so a reported result is tied to the exact task version.

### Cost control and failed grading

- **Two accounts, two budgets.** Claude is billed on the Anthropic Console and Gemini on Google Cloud, so `--budget-claude` and `--budget-google` are separate (`--budget` is the old name of `--budget-claude`). A grader's cost counts on its own account. A trial does not start once the account of its model or of any of its graders has reached its budget; trials already running finish and are graded. `meta.json` keeps the estimate per account and per model. These are estimates from list prices; each provider's billing page shows the billed amount.
- **Estimate before spending.** Every run first prints a low–high estimate per model and per account, from the task files' size and an assumed output length (`--est-output`), and refuses to start if the high estimate is above a budget (`--yes` starts anyway).
- **Caching.** Task files and the prompt are cached for an hour, so repeated trials of a task read them at a fraction of the price; the grader caches the key and task and sends only each answer new. `--warmup` (seconds) lets the first trial of each task fill the cache before the others start. In tool loops a rolling cache point means each turn pays only for what is new.
- **A grading failure is not a model failure.** An unreadable grader reply is saved with `grade_error` and left out of the scores; `--resume` grades those rows again without calling the model under test, and fills in missing trials. Cut streams, rate limits and overloads are retried, so a half-received answer is never graded. A run directory is never overwritten without `--resume` or `--overwrite`.

### Batch runs at half price (`--batch`)

For a full run nobody is waiting on, `--batch` sends every plain Claude call through the Message Batches API, billed at half the standard price (the discount stacks with prompt caching): the answers of tasks without a tool loop, and the grading by graders without `--judge-tools`. All model calls go out as one batch, then all their gradings as a second; most batches end within an hour, at most 24 hours. A request that errored or expired fails only its own trial, is not charged, and `--resume` runs it again. Tool loops and Gemini models stay streamed. `regrade --batch` and `grader_check.py --batch` grade the same way.

```
python3 -m harness.run run --models claude-haiku-5-5:3 claude-sonnet-5-5:3 --judge claude-opus-5-5 --batch \
  --tasks "/path/to/tasks/*" --name full-1
```

### Compare and regrade

```
python3 -m harness.run compare runs/<run_a> runs/<run_b> --out compare.md
python3 -m harness.run regrade runs/<run> --tasks "/path/to/tasks/*" --name <run>-regraded
```

`compare` shows runs side by side: passes, scores, answers that never arrived, and for key-scored tasks how often each item was earned. `regrade` grades the stored answers of an earlier run again, for example after correcting a key, without calling the models; `--only-errors` regrades in place only the rows whose grading failed.

## Checks and CI

- **Grader check.** `python3 grader_check.py --judge claude-opus-5-5 gemini-4-argon --tasks "tasks/*"` grades the three written answers of every task with a `grader_check/` folder and compares the verdicts with `expected.json`; `--strict` exits 1 on any wrong verdict. `--judge mock-judge` tests the wiring offline only: the mock grader fails every answer that is not a mock answer, so its verdicts mean nothing.
- **`.github/workflows/eval.yml`** runs the unit tests and the offline self-test on every push and pull request; from the Actions tab, **Run workflow** runs live models with the `ANTHROPIC_API_KEY` repository secret and fails the job if the quality gate is not met.
- **`.github/workflows/grader-check.yml`** runs when a pull request changes a task, the grader or the grading code: the grader must pass each reference answer and fail each lure and boundary answer (a few cents, skipped without the secret). Make both required status checks on `main` so a failing check blocks the merge.

## Task pipeline dashboard

[dashboard/](dashboard/README.md) is a local workspace for building tasks with the method: the nine stages with the three human gates, the signed design-basis sheet, file uploads into the task folder, a check of every part the grader needs, the decision log, and model runs started and read from the page. It runs on `127.0.0.1` with the standard library only, keeps project records in a data folder outside the repository, and exports a read-only copy for a website ([tnega.app/eval](https://www.tnega.app/eval/)) without prompts, keys or traps.

## Repository map

| Path | What it holds |
|---|---|
| `harness/run.py` | Command line (`run`, `preflight`, `report`, `regrade`, `compare`, `watch`, `gate`), grading, statistics and reports |
| `harness/api.py`, `harness/gemini.py` | Claude Messages API client with streaming, caching, batches and the mock models; Gemini through Vertex AI |
| `harness/sandbox.py` | The shared local sandbox (`--sandbox local`) |
| `harness/team.py`, `harness/live.py` | Team review mode and its live page |
| `harness/refs.py`, `harness/grader_tools.py` | The local code library and the equipped grader's tools |
| `harness/trace_view.py` | Prints the traces of a run |
| `grader_check.py` | Tests a grader against each task's reference, lure and boundary answers |
| `tasks/` | The 48 public tasks |
| `docs/` | Method, results and figures, the Review Gauntlet page, task cards, team review and its three versions, edge models pilot, Review Notebook, notes on evals after release |
| `examples/` | Small-model evaluation and GRPO training examples |
| `dashboard/` | The task pipeline dashboard |
| `tests/` | Offline tests of the harness and of the GRPO example |
| `.github/` | CI workflows, issue templates for bugs and task proposals, pull request template |
| `AGENTS.md`, `llms.txt` | Notes for coding agents, and a plain-text summary of the repository |
| `CITATION.cff`, `CONTRIBUTING.md`, `LICENSE` | How to cite, how to contribute a task, MIT licence |

Runs are written to `runs/`, which is not committed.

## Limits

- **Small samples.** Six hackathon tasks with 42 trials per run, mostly on one fictional parking structure in Salt Lake City under US codes; the confidence intervals above are wide for that reason. The team review is one trial.
- **The graders are models.** They agreed on 96 to 97% of items and on every pass or fail, and the expert decided every disagreement, but item verdicts are still model judgments until adjudicated.
- **The with-library run cannot be reproduced from this repository.** The library holds licensed standards and stays private, and the raw answers of that run are not published because they quote them. The library covers exactly the sources the tasks cite, so it is the best case for look-up.
- **Five hackathon tasks are not public**, to keep them usable for evaluation; their aggregate results are.
- **The small-model pilot** used one answer per task in a web playground whose sampling settings are not shown.
- **The local sandbox isolates code only on macOS.**
- **Costs are estimates** from list prices.

## Related work

This harness is the measuring side of Tnega ([tnega.app](https://www.tnega.app)), the AI reviewer for structural drawings I am building: it is designed to check reinforced concrete drawings and to send every life-safety finding to an engineer. Before it is trusted with real drawings, its tasks are run and graded here.

| Work | What it is | Links |
|---|---|---|
| Code Town | Five US concrete structures and railway bridge KW51 in 3D at true scale; clicking a part shows the governing provisions and the errors AI models tend to make there (84 failure cards, 25 review scenarios). Some tasks here are set on these buildings | [tnega.app/town](https://www.tnega.app/town/) |
| Vasco da Gama Bridge modal study | A simplified 3D OpenSeesPy model of the cable-stayed bridge in Lisbon, calibrated to five measured natural frequencies and checked against modes it was not tuned to (4 of 5 within 8%); vibration-based assessment was the subject of the seminar in my MSc in Civil Engineering – Structural Engineering | [tnega.app/bridge/vasco-da-gama](https://www.tnega.app/bridge/vasco-da-gama/) · [code](https://github.com/sabaazdn73/tnega/tree/main/research/vasco-da-gama-modal) |
| Reclaimed steel reliability | FORM, checked by importance sampling and Monte Carlo, to calibrate the partial factor that gives a Eurocode member of reclaimed steel the same reliability as one of modern steel | [code](https://github.com/sabaazdn73/reclaimed-steel-reliability) |
| BIM practice | A free course: one reinforced concrete building in 32 exercises with free tools, and an IFC checker in the browser | [tnega.app/bim](https://www.tnega.app/bim/) · [code](https://github.com/sabaazdn73/open-structural-bim-course) |

## Contribute, cite, licence

Tasks from practising engineers and other experts are welcome: a Eurocode or other national-code version of a review task, other disciplines (geotechnical, fire, MEP, bridges), or other professions. [CONTRIBUTING.md](CONTRIBUTING.md) sets out the task format and how a task is checked before it is merged. Questions and ideas: [Discussions](https://github.com/sabaazdn73/expert-eval-harness/discussions) or [issues](https://github.com/sabaazdn73/expert-eval-harness/issues).

If you use the harness or its results, please cite it with [CITATION.cff](CITATION.cff) (GitHub shows a "Cite this repository" button).

MIT licence.
