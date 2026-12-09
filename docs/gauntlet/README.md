# Review Gauntlet

The 42 attempts behind [results.md](../results.md) as an elimination game. Each attempt is a numbered card that gets the
reviewer's stamp: approved, rejected, or no answer. Switch between the code book closed (the run of 4 November 2026)
and open (5 November 2026, with the standards the tasks cite as look-up tools), then follow each model through the six
rounds.

<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="gauntlet-dark.png">
  <img src="gauntlet-light.png" alt="Review Gauntlet with the code book open: 13 of 42 attempts still standing. Round 1, special shear walls: no attempt approved. Round 2, precast screen panel connections: Claude Sonnet 5.5 (second attempt) and Gemini 4 Argon approved." width="100%">
</picture></p>

Open it in the browser: **[sabaazdn73.github.io/expert-eval-harness/gauntlet/](https://sabaazdn73.github.io/expert-eval-harness/gauntlet/)**. The page is one self-contained
file, [`index.html`](index.html), served from this folder by GitHub Pages.

Every number on the page is from [`results/hackathon_summary.json`](../results/hackathon_summary.json). The page shows
results only: the prompts, keys and traps of five of the six tasks stay unpublished, so that they can still be used to
evaluate models.

| Attempts approved | Without the library | With the library |
|---|---|---|
| Claude Haiku 5.5 (12 attempts) | 0 | 2 |
| Claude Sonnet 5.5 (12) | 0 | 5 |
| Gemini 3.8 Flash (12) | 0 | 3 |
| Gemini 4 Argon (6) | 0 | 3 |
| All (42) | 0 | 13 |

No model passed all six tasks, even with the library; the special shear walls and the core wall joint RFI had no
approved attempt in either run.

Every stamp of both runs as one still image, made from the same JSON: [`stamps-light.png`](stamps-light.png) and
[`stamps-dark.png`](stamps-dark.png). It sits under the results tables in the [README](../../README.md#findings) and in
[results.md](../results.md#pass-or-fail-by-task-and-model).
