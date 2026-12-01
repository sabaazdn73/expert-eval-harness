# Contributing

Thank you for helping. The most useful contribution is a good task: a piece of real professional work, written by
someone who does that work, with a key that says exactly what a correct answer contains.

## Contribute a task

1. **Start from the public sample.** Copy [`tasks/str-beam-stirrup-rfi-aci318`](tasks/str-beam-stirrup-rfi-aci318):
   `task.json`, `prompt.md`, the input `files/`, the expert `key.md` and a `grader_check/` folder.
2. **Write the prompt in your own words**, the way a colleague would ask for the work. Give the documents a professional
   would have, nothing more.
3. **Write the key.** The governing basis (code, edition, jurisdiction), the verified answer, what is right and wrong in
   the document under review, wrong but plausible answers, and scored items. Each item is earned in full or not at all;
   numbers are scored by an accepted range; mark the items an answer must earn to pass as `required`.
4. **Test the key.** In `grader_check/`, write a `reference.md` that must pass with full marks, a `lure.md` that takes the
   trap and must fail, and a `boundary.md` one point below the pass line, with their scores in `expected.json`.
5. **Check it offline:**
   ```bash
   python3 -m pytest -q tests
   python3 -m harness.run preflight --tasks "tasks/<your-task>"
   python3 grader_check.py --judge mock-judge --tasks "tasks/<your-task>"
   ```
6. **Open a pull request.** Say who wrote the key and what professional background it rests on.

Wanted most: the same kind of review under Eurocodes or another national code, other disciplines (geotechnical, fire,
MEP, bridges, timber, steel connections), and other professions where a wrong answer has a real cost.

### Please do not

- Copy the text of licensed standards into a task. Cite the clause and edition; users connect their own copies.
- Publish the key of a task you want to keep usable as a test. Private tasks can stay outside the repository and still run
  with `--tasks "/path/to/private-tasks/*"`.
- Put API keys in any file. Set them in your own shell.

## Contribute code

- Python 3.10 or later, standard library only.
- Keep the offline tests passing: `python3 -m pytest -q tests` and
  `python3 -m harness.run run --models mock-good mock-bad --k 1`.
- A change to the grader or the grading code must still pass every task's grader check (the `grader-check` workflow runs
  on pull requests).
- Small, focused pull requests with a short description of what changes for the user are easiest to review.

## Questions and ideas

Use [Discussions](https://github.com/sabaazdn73/expert-eval-harness/discussions) for questions and ideas, and
[issues](https://github.com/sabaazdn73/expert-eval-harness/issues) for bugs and task proposals.
