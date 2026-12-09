# Working in this repository (for coding agents)

Python 3.10 or later, standard library only: there is nothing to install.

1. Check the wiring, offline and free:
   `python3 -m pytest -q tests` and `python3 -m harness.run run --models mock-good mock-bad --k 1`
2. Validate the tasks before any paid call: `python3 -m harness.run preflight --tasks "tasks/*"`
3. Live runs need the user's own keys, set in the user's shell and never written to a file: `ANTHROPIC_API_KEY` for
   Claude models; for Gemini, a Google Cloud project with Vertex AI (see "Gemini models" in README.md). Ask before a
   paid run; `--max-calls` and `--budget-*` stop a run that would cost more than intended.
4. Run a model on a task, then report:
   `python3 -m harness.run run --models claude-haiku-5-5 --k 2 --tasks "tasks/str-beam-stirrup-rfi-aci318"`
   `python3 -m harness.run report runs/<run_id>`
5. Check a grader against a key before trusting it: `python3 grader_check.py --judge claude-opus-5-5 --tasks "tasks/str-beam-stirrup-rfi-aci318"`
   (offline wiring test: `--judge mock-judge`). The reference answer must pass, the lure and boundary answers must fail.

`--team` runs each trial as a review team of the same model (code basis, lead, one agent per member, questions in a
shared channel, a checker whose answer is graded): see "Team review" in README.md and `harness/team.py`. `--live` opens a page that shows the conversations as they
happen (`harness/live.py`). `--team-engineer live` puts the person at the terminal in the channel as the engineer of
record (`--team-engineer FILE`: fixed posts from a JSON file); the three versions of the team review and their
commands are in `docs/team-review/versions.md`. Offline check: `python3 -m harness.run run --models mock-good mock-bad --k 1 --team`.

For a full run nobody waits on, add `--batch` (Message Batches API, half price, results within about an hour); it applies
to plain Claude calls only, tool loops stay streamed. `grader_check.py --strict` exits 1 on any wrong verdict.

Task format: `task.json` (files, items with points and required flags, max_score, pass_score, answer_format, checks),
`prompt.md`, `files/`, `key.md`, `grader_check/`. The complete example is `tasks/str-beam-stirrup-rfi-aci318`.

The shared local sandbox (`--sandbox local`) runs model code under macOS `sandbox-exec`. On Linux it refuses unless
`EEH_UNSAFE_SANDBOX=1` is set, which runs the code without network or file isolation: use it only in a throwaway
container. Tasks with `"code_execution": false`, such as the public sample, need no sandbox.

Results of the micro1 Eval Hackathon are in `docs/results.md`; its six tasks are described in `docs/hackathon-tasks.md`.
Five of them are not in this repository; the skybridge task is public in `tasks/m1-t2-skybridge-sliding-bearing`, with a
team review run in `docs/team-review/`. A plain-text summary of the whole repository, for agents, is in `llms.txt`.

Pages that open in a browser live under `docs/`, which GitHub Pages serves at
https://sabaazdn73.github.io/expert-eval-harness/ (the Review Gauntlet at `gauntlet/`, the team review channel at
`team-review/channel.html`).

## Keep the work visible to agents

Every change that adds work to this repository (a task, a result, a page, a write-up, a harness option) also adds it to
`llms.txt` in the same commit, and to this file when it changes how to work here, so that anyone who connects an agent
to the repository finds it. A page meant for the browser goes under `docs/` and is linked by its GitHub Pages address.
