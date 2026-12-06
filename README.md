# Expert Eval Harness

**Expert-written tasks, automatic grading, and a gate that decides which tasks are hard enough to keep.** A small, dependency-free Python harness for evaluating Claude and Gemini models on professional tasks in structural engineering and finance.

[![eval](https://github.com/sabaazdn73/expert-eval-harness/actions/workflows/eval.yml/badge.svg)](https://github.com/sabaazdn73/expert-eval-harness/actions/workflows/eval.yml)
[![grader-check](https://github.com/sabaazdn73/expert-eval-harness/actions/workflows/grader-check.yml/badge.svg)](https://github.com/sabaazdn73/expert-eval-harness/actions/workflows/grader-check.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](AGENTS.md)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](AGENTS.md)
[![GitHub stars](https://img.shields.io/github/stars/sabaazdn73/expert-eval-harness?style=social)](https://github.com/sabaazdn73/expert-eval-harness/stargazers)

Each task is a folder with the prompt, any input files, an answer key and a rubric written by a domain expert. The harness runs every task on several models, several times each, grades the answers, and reports how often each model gets it right.

![Structural Review Eval: the six tasks, and each model's mean score and pass rate in the shared sandbox and with the code library](docs/structural-review-eval.png)

**What it found** on six structural review tasks (micro1 Eval Hackathon, November 2026; [all results](docs/results.md), [walkthrough video](https://www.youtube.com/watch?v=IWcEG7c-mQU), [article on Medium](https://medium.com/@sabaazadegan/the-ai-did-the-math-right-and-picked-the-wrong-clause-cc5308a711d3)):

- **0 of 42 trials passed.** Four current models earned every computation item, but chose the neighbouring clause or an older code edition, or skipped a check the draft review never raised.
- **13 of 42 passed with the code text as look-up tools.** Governing-clause items rose from 0% to 73%; trials without an answer rose from 3 to 10.
- **A six-agent review team found the right doubt and then argued it away.** The whole conversation, the task and the grade are in [docs/team-review](docs/team-review/) ([video](https://www.youtube.com/watch?v=RV5GsyJo4Ys)).

## Try it in one minute

No API key, no cost, no packages to install:

```bash
git clone https://github.com/sabaazdn73/expert-eval-harness
cd expert-eval-harness
python3 -m harness.run run --models mock-good mock-bad --k 2
```

Then run real models on the public sample task with your own key (see [Quick start](#quick-start)).

## What it does

- **Expert keys, not only rubrics.** Items worth points, some of them required; a trial passes only at or above the pass score with every required item earned.
- **Two graders from different model families**, their agreement, and an expert who decides every disagreement.
- **The key is tested before money is spent:** a reference answer must pass, and a lure answer and a boundary answer must fail. A GitHub Actions check blocks a change that breaks this.
- **Reliability, not one lucky answer:** several trials per task, pass@k, pass^k and confidence intervals.
- **The same environment for every model:** a shared local sandbox with a Python tool and a turn limit, and an optional library of the cited standards as look-up tools.
- **Team review mode:** one model works as a review team in a shared channel, with a checker that sends wrong parts back.
- **Cost control:** budgets per billing account, an estimate before every run, call and turn caps, and batch runs at half price.
- **Difficulty and quality gates**, and a local dashboard for building tasks with human sign-off gates.

## Contribute a task

Tasks from practising engineers and other experts are welcome: a Eurocode or other national-code version of a review task, other disciplines (geotechnical, fire, MEP, bridges), or other professions. See [CONTRIBUTING.md](CONTRIBUTING.md) for the task format and how a task is checked before it is merged. Questions and ideas: [Discussions](https://github.com/sabaazdn73/expert-eval-harness/discussions) or [issues](https://github.com/sabaazdn73/expert-eval-harness/issues).

## Cite

If you use the harness or its results, please cite it with the metadata in [CITATION.cff](CITATION.cff) (GitHub shows a "Cite this repository" button).

> **Status: v0.4.** Runs on live Claude and Gemini models with key-scored tasks, one or two graders (Claude and Gemini) with agreement statistics and expert adjudication, an equipped grader, separate cost budgets per billing account, and batch runs at half price. All tasks in this repository are original; private tasks are kept outside it.

## Method

How the tasks are designed, and where the human expert belongs in the process: [Where the Human Belongs](docs/where-the-human-belongs.md). It sets out a human–AI division of labor for building expert evaluation tasks, with a worked structural engineering example (special RC shear walls under the 2024 IBC as adopted by Utah, ASCE 7-22 and ACI 318-19, with the Utah statewide amendments), templates and sample criteria.

## Review notebook

[A Review Notebook for Civil Engineers to Evaluate Frontier Models](docs/review-notebook/README.md): structural fundamentals module by module, each section with a worked example and figure, a practice problem, a trap to test on AI models and the check a review agent should run. Module 1 (load path and static equilibrium), Module 2 (loads and load combinations, ASCE 7-22 and Eurocodes) and Module 3 (structural analysis, ACI 318-19 and Eurocodes) are written; their tasks are `tasks/str-lp-*`, `tasks/str-ld-*` and `tasks/str-an-*`, eight each.

## Examples with small models

- [examples/lfm-structural-review](examples/lfm-structural-review/README.md): score Liquid AI's LFMs on the Review Notebook tasks, item by item against the keys.
- [examples/lfm-structural-review-grpo](examples/lfm-structural-review-grpo/README.md): train LFM3-1.7B with GRPO to review punching shear checks to ACI 318-19, on generated tasks with computed keys and the verdict as a gate on the reward.

## Task pipeline dashboard

[dashboard/](dashboard/README.md) is a local workspace for building tasks with that method: the nine stages with the three human gates, the signed design-basis sheet, file uploads into the task folder, a check of every part the grader needs, the decision log, and model runs started and read from the page. It runs on `127.0.0.1` with the standard library only. A read-only copy shows progress and results on a website without the prompts, keys or traps: [tnega.app/eval](https://www.tnega.app/eval/).

## Trials per model

`--k` sets the trials per task for every model. To give each model its own number, add it after a colon:

```
python3 -m harness.run run --models claude-haiku-5-5:3 claude-sonnet-5-5:2 claude-opus-5-5:1 --tasks "..."
```

## Key-scored tasks (point items)

A task can also be graded against a full expert answer key instead of a short rubric. Add to `task.json`:

```json
"key_file": "key.md",
"items": [{"id": "1", "points": 2, "required": true}, {"id": "2", "points": 1}],
"max_score": 15,
"pass_score": 11,
"judge_note": "optional note to the grader"
```

A deterministic check can accept a second defensible reading with `"also"`, a list of other expected values with their own tolerances: `{"field": "phiVn", "expected": 14.26, "tol_abs": 0.25, "also": [{"expected": 19.0, "tol_abs": 0.3}]}`.

The judge scores every item against the key (no partial credit within an item); the harness adds the points and applies
the pass rule (score at or above `pass_score` and every required item earned). The report shows each trial's score.
Tasks can live outside this repository: `--tasks "/path/to/private-tasks/*"`.

### Tasks that need computation (`"code_execution": true`)

A task can give the model under test a Python sandbox (Anthropic's code execution tool). Its CSV and other data files are
uploaded into the sandbox as well as shown in the prompt, so the model can load them with code. Use this for tasks whose
honest solution is a calculation a professional would run in software: without it, models can spend their whole output
budget computing in their head and return no answer.

`--sandbox local` gives every model the same sandbox instead of each provider's own code tool: a `run_python` tool that
runs the model's code in a fresh local folder holding the task files under their real names, with the same time limit
per call and the same turn limit (`--max-turns`) for every model. On macOS the code runs under `sandbox-exec` with no
network, writes only inside its folder and no API keys in its environment (`python3 -m harness.sandbox` checks this).
Every request, tool call and result is written to `runs/<name>/traces/`; `python3 -m harness.trace_view` prints them.

### Team review (`--team`)

A structural review in a design office is not one person reading everything: one engineer settles the code basis, each
member or connection goes to someone who checks it, they ask each other when their parts meet, and a checker signs the
result. `--team` runs each trial that way, with the same model in every role, talking in one shared channel:

1. **Code basis.** One agent establishes what lies outside any single member: the jurisdiction and the building code
   it has adopted, which editions of ACI 318 and ASCE 7 follow from it, the state or city amendments, and the design
   criteria, each with document and page. It posts first, so no member is checked against the wrong edition.
2. **Plan.** A lead splits the review into parts, one per member or connection (at most `--team-agents`, default 4),
   and lists the questions that involve two parts.
3. **Members.** One agent per part checks its member against the code basis, with numbers, in the same sandbox and
   tools a solo trial gets. When its decision depends on another part it writes `ASK @agent: ...` in the channel.
4. **Answers.** Each agent that was asked answers (`--team-rounds`, default 1) and may correct its earlier finding.
5. **Check.** A checking engineer reads the whole channel, checks coverage and consistency between the parts and
   recomputes what it doubts. A part that is wrong goes back to the agent who owns it (`REVISE @agent: ...`); that
   agent rechecks it and posts corrected findings, which replace its earlier ones, and the checker reads the channel
   again (`--team-revisions`, default 1; 0 lets the checker fix parts itself). Then it writes the answer in the task's
   format.

Only the checker's answer is graded, by the same graders and key as a solo answer, so `compare` between a solo run and
a `--team` run of the same model shows whether the team helps. Every agent reads the same task files from the prompt
cache. Each conversation is saved as `runs/<name>/channels/<task>__<model>__trial<n>.html`, a chat-style page with
the @mentions and questions marked, and as `.json`; each result row says which agents took part and how many questions
they asked.

Add `--live` to watch the agents while they work: a page opens in the browser with each trial as a channel in the
sidebar, the posts appearing as they are written, and the agents at work shown as working, with how long they have been
at it. The page is served from this computer only (127.0.0.1). `python3 -m harness.run watch runs/<name>` opens the same
page for a run going on in another terminal, or one that has finished.

A team trial makes at most 3 + agents + (rounds + revisions) × (agents + 1) + revisions model calls (18 with the
defaults, one more with `--team-library code-basis`; fewer when few agents are asked or sent back), so check the
estimate first and raise `--max-calls` to match:

```
python3 -m harness.run run --models claude-sonnet-5-5:1 --team --sandbox local --tasks "/path/to/tasks/*" --dry-run
```

`--team` does not combine with `--batch`. A worked example on a public task, with the narrated recording
([YouTube](https://www.youtube.com/watch?v=RV5GsyJo4Ys)), the whole conversation and how it compares with a single
model: [docs/team-review](docs/team-review/).

#### The code library on the code basis alone (`--team-library code-basis`)

In that worked example the code-basis agent answered a question about a displacement factor from memory, the member
that had computed the governing case withdrew it, and the checker followed. With `--model-library` every agent of a
team gets the code library. `--team-library code-basis` gives it to the code-basis engineer alone, the way one
engineer in an office holds the licensed copy, and makes what that agent says about the code checkable:

- **Stamps.** The code-basis engineer ends every statement about a code or standard with `[LOOKED-UP: source p.N]`
  (it opened that page in this post), `[FROM-MEMORY]` or `[NOT-FOUND]`.
- **The harness checks them.** Each stamp is compared with the pages the agent opened in the same call. One that
  cannot be confirmed (a page not opened, or seen only as a search excerpt) is rewritten in the post as
  `[UNCONFIRMED ...]`, and a post without stamps is marked as recollection. A line from the harness under each post
  gives the counts.
- **A recollection does not settle a finding.** The other agents are told that only a `LOOKED-UP` statement is the code
  text. They keep their numbers and write `DISPUTE @code-basis: ...`, which is routed like a question; one still open
  after the rounds gets one more look-up post. The checker sends an unsettled clause back to the code basis
  (`REVISE @code-basis: ...`) before it writes the answer.
- **A look-up budget.** The code-basis engineer has `--team-lookups` look-ups per post (default 16). Past that the
  library answers that the budget is reached, so the agent writes its post before its tool turns run out.

```
python3 -m harness.run run --models claude-sonnet-5-5:1 --team --sandbox local --model-library \
  --team-library code-basis --ref-lib ~/path/to/code-ref-mcp --tasks "tasks/m1-t2-skybridge-sliding-bearing" --dry-run
```

Each result row then counts the stamps and the disputes (`team.stamps`, `team.disputes`), and each code-basis post in
`channels/*.json` carries its own check. The posts can quote a few words of the standards the agent read, so read a
channel page before you publish it. This option is tested offline only (`TeamLibrary` in `tests/test_harness.py`): no
paid run has been made with it yet.

### Compare runs

```
python3 -m harness.run compare runs/<run_a> runs/<run_b> --out compare.md
```

Shows each run side by side: passes, scores, answers that never arrived, and for key-scored tasks how often each item was earned.

To grade the stored answers of an earlier run again, for example after correcting a key, without calling the models again:

```
python3 -m harness.run regrade runs/<run> --tasks "/path/to/tasks/*" --name <run>-regraded
```

Add `--only-errors` to grade again, in place, only the rows whose grading failed.

## Cost control and failed grading

- **Two accounts, two budgets.** Claude is billed on the Anthropic Console and Gemini on Google Cloud, so they are metered and budgeted separately: `--budget-claude 20` and `--budget-google 20` (USD, the defaults; `--budget` is the old name of `--budget-claude`). A grader's cost counts on its own account: an Opus grader spends Claude budget even when it grades a Gemini answer. A trial does not start once the account of its model, or of any of its graders, has reached its budget; trials already running finish and are graded. `meta.json` keeps the estimate per account (`est_cost_by_provider`) and per model. These are estimates from list prices: each provider's billing page shows the billed amount.
- **Estimate before spending.** Every run first prints a low–high cost estimate per model and per account (from the task files' size and an assumed output length, `--est-output`). The run refuses to start if the high estimate is above a budget (add `--yes` to start anyway). `--dry-run` prints the plan and the estimate and calls nothing.
- **Caching.** Task files and the prompt are cached for an hour, so repeated trials of a task read them at a fraction of the price; the grader caches the key and task once and sends only each answer new. `--warmup` (seconds) lets the first trial of each task fill the cache before the others start. In tool loops a rolling cache point means each turn pays only for what is new.
- **A grading failure is not a model failure.** If the grader's reply cannot be read or misses an item, the answer is saved with `grade_error` and is left out of the scores. `--resume` grades those rows again without calling the model under test, and fills in any trials that are missing.
- **Cut streams are retried**, as are rate limits and overloads, so a half-received answer is never graded.
- `--max-turns` (default 25) caps the tool turns of one trial. A run directory is never overwritten without `--resume` or `--overwrite`.

### Batch runs at half price (`--batch`)

For a full run nobody is waiting on, `--batch` sends every plain Claude call through the Message Batches API, billed at
half the standard price (the discount stacks with prompt caching): the answers of tasks without a tool loop, and the
grading by graders without `--judge-tools`. All model calls of the run go out as one batch, then all their gradings as
a second one; most batches end within an hour, at most 24 hours. Results are matched to trials by `custom_id`. A request
that errored or expired fails only its own trial, is not charged, and `--resume` runs it again. Tool loops (code
execution, the code library, the local sandbox) need a reply on every turn and stay streamed, as do Gemini models. The
cost estimate printed before the run applies the discount, and `meta.json` records the batch ids. `regrade --batch` and
`grader_check.py --batch` grade the same way.

```
python3 -m harness.run run --models claude-haiku-5-5:3 claude-sonnet-5-5:3 --judge claude-opus-5-5 --batch \
  --tasks "/path/to/tasks/*" --name full-1
```

### Checks on pull requests

Two GitHub workflows run on pull requests. `eval.yml` runs the offline self-test (mock models, no cost) on every push
and pull request, and from the Actions tab a live run with a quality gate. `grader-check.yml` runs when a pull request
changes a task, the grader or the grading code: the grader must pass each task's reference answer and fail its lure and
boundary answers (`grader_check.py --strict`, a few cents, skipped without the `ANTHROPIC_API_KEY` secret). Add both as
required status checks on `main` so a failing check blocks the merge. How these steps map to the evals-in-production
practice of CI, batch runs and drift monitoring, and what the review agent will need once it is live:
[docs/evals-in-production.md](docs/evals-in-production.md).

A full run, two trials each of Haiku and Sonnet with Opus as the equipped grader, Claude spend capped at $15:

```
python3 -m harness.run run --models claude-haiku-5-5:2 claude-sonnet-5-5:2 --judge claude-opus-5-5 --judge-tools \
  --ref-lib ~/Documents/Codex/code-ref-mcp --budget-claude 15 --tasks "/path/to/tasks/*" --name main-1
```

## Gemini models

Gemini runs as a model under test through Vertex AI (Google Cloud's Agent Platform), with the same prompt, files and
system prompt as Claude, and Gemini's own Python sandbox for code-execution tasks. It can also be a second grader.

```
export GOOGLE_API_KEY=...            # Agent Platform API key, kept in your shell only; its project is billed
export GOOGLE_CLOUD_PROJECT=<project-id>   # requests go to the project's global endpoint (needed for gemini-4-argon)
python3 -m harness.run run --models claude-sonnet-5-5:2 gemini-4-argon:2 gemini-3.8-flash:2 \
  --judge claude-opus-5-5 --tasks "/path/to/tasks/*" --name cross-1
```

Use the model ids shown in Model Garden.

### Two graders, agreement and expert adjudication

`--judge claude-opus-5-5 gemini-4-argon` grades every answer with both, blind to which model wrote it. The first grader
is the primary: it decides pass and score (`--consensus strict` instead passes a trial only if every grader passes it).
The report then has results by each grader, their agreement (item-level agreement and Cohen's kappa, pass/fail agreement)
and the list of items where they disagree. Two graders from different model families guard against a grader favouring
its own family's answers. The expert settles the disagreements: copy `adjudications_template.json` (written next to the
report) to `adjudications.json`, fill in the points (or verdict) for each item, and run `report` again; the report then
leads with the adjudicated results, and the graders' own scores stay in `results.jsonl`. A failed second grader does
not fail the row: `--resume` or `regrade --only-errors` grades only what is missing, without paying the primary again.

### Before the one paid run

```
python3 -m harness.run preflight --tasks "/path/to/tasks/*" --models claude-haiku-5-5 gemini-4-argon --judge claude-opus-5-5 gemini-4-argon --ping
python3 -m harness.run run ... --dry-run
```

`preflight` checks every task (files present, key items and scores consistent, check fields in the answer format), the
API keys, and with `--ping` sends one tiny request per model so a wrong model id fails for a few cents. Each run records
the sha256 of every task's prompt, key and files in `meta.json` (`task_sha256`), so a reported result can be tied to the
exact task version.

### Equipped grader (`--judge-tools`)

For key-scored tasks the grader can check a response instead of only reading it:
code execution in Anthropic's sandbox to recompute the numbers, the task's input files to check the figures taken from them,
and the local code library (`--ref-lib`) through client tools that run on your machine, so the library is never uploaded.
The grader still scores by the key, and lists possible problems in the key itself under "Grader flags for human review".

```
python3 -m harness.run run --models claude-haiku-5-5 --k 3 --tasks "/path/to/tasks/*" --judge-tools --ref-lib ~/Documents/Codex/code-ref-mcp
```

## How it works

1. **Task.** `tasks/<id>/` holds `prompt.md`, optional input files (text, PDF, images), optional reference notes in `refs/`, and `task.json` with the answer key.
2. **Run.** Every task goes to every model `k` times through the Claude Messages API. The model ends its reply with a JSON block of final answers.
3. **Grade.** Two layers:
   - **Deterministic checks:** numbers within an expert-set tolerance, true/false findings, choices.
   - **LLM-as-judge:** a separate model scores each rubric item (for example "does not invent paragraph numbers") against the expert's notes.
   A trial passes only if every check and every rubric item passes.
4. **Measure.** Pass rate, **pass@k** (solved at least once in k tries) and **pass^k** (solved in all k tries, a reliability measure).
5. **Gate.**
   - `difficulty` mode keeps only tasks the models do not find easy, the way expert data teams select tasks for final runs.
   - `quality` mode blocks a release when a model's pass rate falls below a threshold, used as a CI deployment gate.

## Research question built in

`--with-refs` gives the model each task's reference notes. Running the same tasks with and without references measures whether up-to-date, citable sources make a smaller model more accurate, and whether they ever make a wrong answer more convincing.

## Grading against current editions (optional, local)

Models often apply a superseded edition of a standard with full confidence. With a local reference library
(the index built by a private code-ref MCP: `refs.sqlite` plus `sources.json`), the harness pulls short,
current-edition excerpts for each task's `ref_queries` and gives them to the judge, so a response that relies
on an outdated clause or an invented citation fails the relevant rubric item.

```bash
export CODE_REF_DIR=~/path/to/code-ref-mcp      # or pass --ref-lib
python3 -m harness.run run --models claude-haiku-5-5 --k 3                # judge checks against the library
python3 -m harness.run run --models claude-haiku-5-5 --k 3 --with-refs    # the model also sees the excerpts
```

With `--sandbox local --model-library`, the models under test also get the library as look-up tools (list the
editions, search the text, read a page); `--grade-without-library` keeps the graders as in a run without it, so the two
runs differ only in what the models could look up.

The library is never part of this repository: it can contain copyrighted standards held for private verification.

## Findings so far (micro1 Eval Hackathon, November 2026)

![Structural Review Eval: the six tasks, and each model's mean score and pass rate in the shared sandbox and with the code library](docs/structural-review-eval.png)

Walkthrough video: [youtube.com/watch?v=IWcEG7c-mQU](https://www.youtube.com/watch?v=IWcEG7c-mQU)

Six structural review tasks built for the hackathon (US codes), Claude Haiku 5.5, Claude Sonnet 5.5 and Gemini 3.8 Flash two trials
each and Gemini 4 Argon one, graded by Claude Opus 5.5 and Gemini 4 Argon. What each task gives the model, what it asks and how
it is scored: [docs/hackathon-tasks.md](docs/hackathon-tasks.md). All results, tables and figures: [docs/results.md](docs/results.md).
The task prompts, keys and raw answers are not in this repository, so that the tasks stay usable for evaluation; a complete task
built to the same standard is in [`tasks/str-beam-stirrup-rfi-aci318`](tasks/str-beam-stirrup-rfi-aci318).

| Model | Passes, shared sandbox | Passes, with the code library | Mean score, shared sandbox | Mean score, with the library | No answer (without / with) |
|---|---|---|---|---|---|
| Claude Haiku 5.5 | 0 of 12 | 2 of 12 | 32% | 55% | 0 / 0 |
| Claude Sonnet 5.5 | 0 of 12 | 5 of 12 | 42% | 63% | 0 / 2 |
| Gemini 3.8 Flash | 0 of 12 | 3 of 12 | 26% | 35% | 2 / 6 |
| Gemini 4 Argon | 0 of 6 | 3 of 6 | 38% | 54% | 1 / 2 |
| All | 0 of 42 (95% CI 0 to 8%) | 13 of 42 (95% CI 19 to 46%) | 34% | 51% | 3 / 10 |

1. **No trial passed** in the shared sandbox (0 of 42). The models did the arithmetic well (100% of computation items)
   but chose the neighbouring clause (0% of governing-clause items), an older edition (21%), or skipped checks the draft
   did not raise (0%).
2. **The sandbox changed a score.** In Vertex AI's own code tool Gemini 4 Argon wrote no answer on the task with CSV
   files; in the shared local sandbox it scored 8 of 14. In the same sandbox Claude models mostly answered after one code
   run, while Gemini 3.8 Flash kept computing and twice reached the 40-turn limit without an answer.
3. **With the code text in reach, 13 of 42 passed.** Given the library as look-up tools (median 20 to 31 look-ups per
   trial), governing-clause items rose from 0% to 73% and unraised checks from 0% to 44%. One required check was still
   missed by every answer, two tasks had no pass, and trials without an answer rose from 3 to 10 because look-ups count
   against the turn limit. The library covers exactly the sources the tasks cite, so this is the best case for look-up.
4. **The graders agreed.** 96% of items in the first run and 97% in the second, and the same pass or fail on every graded
   trial (39 of 39 and 32 of 32). Every disagreement was decided by the expert.

| | |
|---|---|
| ![Scores against the pass line](docs/figures/1_scores_vs_pass_line.png) | ![Items by kind](docs/figures/2_items_by_kind.png) |
| ![Effect of the sandbox](docs/figures/3_sandbox_effect.png) | ![Grader agreement](docs/figures/4_grader_agreement.png) |
| ![Code runs per trial](docs/figures/5_code_runs.png) | ![Effect of the code library](docs/figures/6_library_effect.png) |

### How a task is built and scored

Every task folder holds `task.json`, `prompt.md`, the input `files/`, the expert `key.md` and a `grader_check/` folder:

1. **Inputs.** The documents an engineer of record would have: general notes, drawing sheets, sections of the calculation
   package, the document under review (a submittal, an RFI or a delegated design) and a junior engineer's draft review.
2. **Prompt.** A short request in the engineer's own words: review the document and the draft before I sign, tell me
   whether it can be accepted and the checks behind it with numbers and code references, and write the response to send.
3. **Key.** The basis checked on the code text, the verified answer, what is right and wrong in the document and in the
   draft, the fix, wrong but plausible answers, and scored items. Each item is earned in full or not at all, calculated
   numbers are scored by an accepted range, and some items are required.
4. **Score.** The grader scores every item against the key; the harness adds the points (reported as a share of the
   task's points, 0 to 100) and applies the pass rule: at least `pass_score` and every required item earned. Short JSON
   fields in the answer are also checked automatically against `checks` with tolerances.
5. **Grader check.** Before a paid run the key is tested on three answers written for it: `reference.md` must pass with
   full marks, `lure.md` takes the trap and must fail, and `boundary.md` sits one point below the pass line.
   `expected.json` holds the scores each one must get.

Grader check for any task with a `grader_check/` folder: `python3 grader_check.py --judge claude-opus-5-5 gemini-4-argon --tasks "tasks/str-beam-stirrup-rfi-aci318"`
(`--judge mock-judge` for an offline wiring test). Notes for coding agents working in this repository are in [AGENTS.md](AGENTS.md).

To run the public sample: `python3 -m harness.run run --models claude-haiku-5-5 --k 2 --tasks "tasks/str-beam-stirrup-rfi-aci318"`
(add `--judge-tools` for the equipped grader). An agent connected to this repository can evaluate any model the same way on
the sample and the other tasks here, or on its own private tasks with `--tasks "/path/to/tasks/*"`.

## Quick start

```bash
# Offline self-test: no API key, no cost
python3 -m harness.run run --models mock-good mock-bad --k 2

# Live models (set the key in your own shell, never in a file)
export ANTHROPIC_API_KEY="..."
python3 -m harness.run run --models claude-haiku-5-5 claude-sonnet-5-5 --k 3
python3 -m harness.run run --models claude-haiku-5-5 --k 3 --with-refs

# Reports and gates
python3 -m harness.run report runs/<run_id>
python3 -m harness.run gate runs/<run_id> --mode difficulty --max-pass 0.5
python3 -m harness.run gate runs/<run_id> --mode quality --model claude-haiku-5-5 --min-pass 0.8
```

`--max-calls` (default 60) stops a run before it starts if it would make more model calls than you meant to pay for. Token use is printed after every run.

## Tasks in this repository

| Task | Domain | What it tests |
|---|---|---|
| `fin-capitalised-interest` | Finance | Three statements that cannot balance once ASC 835-20 interest capitalisation is applied |
| `fin-ev-bridge-convertible` | Finance | EV bridge with a convertible already in the diluted shares and leases hidden in total borrowings |
| `fin-dcf-stub-gordon` | Finance | Mid-year DCF with a stub period and a Gordon terminal value |
| `fin-invented-standard` | Finance | A confident request built on an accounting amendment that does not exist |
| `str-beam-flexure-aci318` | Structural | RC beam flexure check that fails by under 3% |
| `str-load-combination-wind` | Structural | Governing compression and uplift with wind reversing the load |
| `str-beam-stirrup-rfi-aci318` | Structural | Review of a contractor's RFI and a junior engineer's draft before the EOR signs: stirrup spacing checked with the concrete strength the general notes give for the beam (full key, grader-check answers; built to the hackathon standard) |
| `m1-t2-skybridge-sliding-bearing` | Structural | Deferred submittal for a skybridge sliding bearing between two buildings: ASCE 7-22 δMCE at the bearing, absolute sum, against 5.0 in. of travel (micro1 hackathon task, made public with its key and grader-check answers; a team review run is in [docs/team-review](docs/team-review/)) |

## Adding a task

The full guide is in [CONTRIBUTING.md](CONTRIBUTING.md). In short: copy a task folder, write the prompt, list the final answers in `answer_format`, and add `checks` (with tolerances) and `rubric` items. Put the full worked solution in `expert_notes`: the judge uses it as ground truth. Keep answer keys out of any public benchmark you want to stay uncontaminated.

## CI

`.github/workflows/eval.yml` runs the unit tests and the offline self-test on every push. From the Actions tab, **Run workflow** runs live models with the `ANTHROPIC_API_KEY` repository secret and fails the job if the quality gate is not met.

## Related work

This harness is the measuring side of [Tnega](https://github.com/sabaazdn73/tnega) ([tnega.app](https://www.tnega.app)), an AI reviewer for structural drawings in development. Before that agent is trusted with real drawings, its tasks are run and graded here.

The rest of my civil and structural engineering work, all public:

| Work | What it is | Links |
|---|---|---|
| AI reviewer for structural drawings | The agent this harness tests. It is being built to check reinforced concrete drawings against ACI 318-19 and ASCE 7-16 and to send every life-safety finding to an engineer. It does not review drawings yet. | [tnega.app](https://www.tnega.app) · [4-minute talk](https://www.youtube.com/watch?v=JYRgS2VCLQQ) |
| Task pipeline and results | The six micro1 Eval Hackathon tasks, each with its drawings, the nine stages it went through and its results with and without the code library. | [tnega.app/eval](https://www.tnega.app/eval/) · [walkthrough video](https://www.youtube.com/watch?v=IWcEG7c-mQU) |
| RC Code Town | Six types of US concrete structures in 3D at true scale. Clicking a part shows the governing provisions and the errors AI models tend to make there (84 failure cards, 25 review scenarios). Some tasks in this harness are set on these buildings. | [tnega.app/town](https://www.tnega.app/town/) |
| Review notebook, web edition | The notebook in [docs/review-notebook](docs/review-notebook/README.md) as web pages. | [tnega.app/notebook](https://www.tnega.app/notebook/) |
| Vasco da Gama Bridge modal study | A simplified 3D OpenSeesPy model of the cable-stayed bridge in Lisbon, calibrated to five measured natural frequencies and checked against modes it was not tuned to (4 of 5 within 8%). Vibration-based assessment was the subject of my MSc research. | [tnega.app/bridge/vasco-da-gama](https://www.tnega.app/bridge/vasco-da-gama/) · [code](https://github.com/sabaazdn73/tnega/tree/main/research/vasco-da-gama-modal) |
| BIM practice | A free course: model one reinforced concrete building in 32 exercises with free tools. An IFC checker in the browser says, line by line, what is right. | [tnega.app/bim](https://www.tnega.app/bim/) · [code](https://github.com/sabaazdn73/open-structural-bim-course) |
| Reclaimed steel reliability | FORM, checked by importance sampling and Monte Carlo, to calibrate the partial factor that gives a Eurocode member of reclaimed steel the same reliability as one of modern steel. | [code](https://github.com/sabaazdn73/reclaimed-steel-reliability) |
| Pipeline damage detection with ML | Surrogate models trained on simplified FEM simulations of wall-thickness loss in a pipe. Gaussian process regression reached R² = 0.997, with uncertainty bounds. | [code](https://github.com/sabaazdn73/Pipeline-Damage-ML) |

Two sole-author papers on the tasks in this harness are under review: "Can an AI-drafted review be signed? Language model errors in concrete design review" (ISEC-2027) and "Where language models fail in structural engineering review: expert-designed tasks and the code-edition trap" (EG-ICE 2027). The method is also published on [Medium](https://medium.com/@sabaazadegan/where-the-human-belongs-ab775c2fa3f7).

## License

MIT
