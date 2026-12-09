# Three versions of the team review

The same review team on the same public task, the [skybridge sliding bearing](../../tasks/m1-t2-skybridge-sliding-bearing),
with one thing added at a time. Each version answers one question, and together they show where a person has to stay
in the loop.

| Version | What it adds | The question it answers | Status |
|---|---|---|---|
| 1. Agents in one channel | Code basis, lead, member agents and a checker, all one model; nobody has the code text | Does a team of one model catch what the model misses alone? | Run on 27 November 2026: fail, 5 of 12 ([the run](README.md)) |
| 2. One agent holds the code | The code-basis agent alone has the code library and stamps what it read; the others dispute what it only remembers | Does the team keep a correct finding when one agent can open the code text, the way an office holds one licensed copy? | Ready to run |
| 3. The engineer of record joins | Version 2, plus a person in the channel at the code basis, the agents' questions and the sign-off | At which point does a person change the outcome, and how much of their time does it take? | Ready to run |

How each version works: [Team review mode](../../README.md#team-review-mode) in the README.

## Before the runs

1. Check the wiring, offline and free:
   ```bash
   python3 -m pytest -q tests
   python3 -m harness.run run --models mock-good mock-bad --k 1 --team \
     --team-engineer docs/team-review/engineer-example.json --tasks "tasks/m1-t2-skybridge-sliding-bearing"
   ```
2. Set the key in your own shell, never in a file: `export ANTHROPIC_API_KEY=...`. Versions 2 and 3 also need your
   local code library: `export CODE_REF_DIR=/path/to/code-library`. The library stays private and is not in this
   repository.
3. Add `--dry-run` to each command below first: it prints the model calls and the cost estimate without calling a model.
   Version 1 cost $1.70. The estimate for one trial of version 3 without the library is $1.89 to $9.88, and the
   look-ups add to it; the high end assumes that every agent is asked and every part is sent back.
4. The task runs code, so it needs the shared local sandbox (`--sandbox local`, macOS).

## The runs

All three use one trial of Claude Sonnet 5.5 with three member agents, graded by Claude Opus 5.5 against the same key,
and `--grade-without-library` so that the grading is the same in every version.

**Version 1**, to repeat it under the current harness:

```bash
python3 -m harness.run run --models claude-sonnet-5-5:1 --team --live --sandbox local --max-turns 40 \
  --team-agents 3 --budget-claude 10 --grade-without-library --judge claude-opus-5-5 \
  --tasks "tasks/m1-t2-skybridge-sliding-bearing" --name team-v1-m1-t2
```

**Version 2**, the code library on the code basis alone:

```bash
python3 -m harness.run run --models claude-sonnet-5-5:1 --team --live --sandbox local --max-turns 40 \
  --team-agents 3 --model-library --team-library code-basis --team-lookups 16 \
  --budget-claude 10 --grade-without-library --judge claude-opus-5-5 \
  --tasks "tasks/m1-t2-skybridge-sliding-bearing" --name team-v2-m1-t2
```

**Version 3**, version 2 with the engineer of record. The run stops at each point and waits for you in the terminal,
while the live page shows the channel:

```bash
python3 -m harness.run run --models claude-sonnet-5-5:1 --team --live --sandbox local --max-turns 40 \
  --team-agents 3 --model-library --team-library code-basis --team-lookups 16 \
  --team-engineer live --budget-claude 10 --grade-without-library --judge claude-opus-5-5 \
  --tasks "tasks/m1-t2-skybridge-sliding-bearing" --name team-v3-m1-t2
```

To see which point matters, run version 3 once per point, with a new `--name` each time: `--team-engineer-at basis`,
then `questions`, then `signoff`.

`--budget-claude` is a ceiling, not a cost: when it is reached the team skips its optional steps and the checker
answers.

## The engineer's part in version 3

Version 3 measures what an engineer of record adds, so the person keeps to that role:

- **At the code basis.** Confirm or correct the jurisdiction, the adopted code, the editions and the amendments. You
  may name a clause the team must check. Do not give numbers or the answer.
- **When asked.** Answer only what the documents and the code cannot settle: which edition governs, what the owner or
  the jurisdiction decided, which document to trust. If a question asks you to do an agent's work, say so instead.
- **At sign-off.** If the draft answer is right, sign it off without a comment (a `.` on the first line). If it is
  not, say what to recheck and why, by clause and document, without the numbers.
- Keep each post short. The harness records your posts, words and seconds at each point.

For a controlled condition, write the posts in a JSON file before the run and pass `--team-engineer FILE` instead of
`live`. Every trial then gets the same posts, as in [`engineer-example.json`](engineer-example.json).

## What to compare

| | Version 1 | Version 2 | Version 3 |
|---|---|---|---|
| Pass or fail, score, required items earned | yes | yes | yes |
| Questions between agents, parts sent back | yes | yes | yes |
| Stamps (looked up, from memory, unconfirmed) and disputes | | yes | yes |
| The engineer's turns, posts, words, seconds, and the questions put to them | | | yes |
| Model calls and cost | yes | yes | yes |

- Each result row (`runs/<name>/results.jsonl`) has these in `team`.
- `python3 -m harness.run report runs/<name>` writes the report of one run.
- `python3 -m harness.run compare runs/team-v1-m1-t2 runs/team-v2-m1-t2 runs/team-v3-m1-t2` sets them side by side.
- `runs/<name>/channels/*.html` is the conversation, with the engineer's posts marked.

## Publishing a run

In versions 2 and 3 the code-basis agent can quote a few words of the standards it read. Read each channel page
before publishing it and keep any quote under 25 words. Then copy the channel (`.html` and `.json`) and the grade into
`docs/team-review/v2/` or `v3/`, the way version 1 is kept in this folder.
