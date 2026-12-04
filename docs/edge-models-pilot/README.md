# Edge models on structural engineering review: a pilot with Liquid's LFMs

Two of Liquid AI's open models were given six structural engineering review tasks from this repository's Review Notebook. Each answer was graded item by item against the expert key with the harness's own deterministic checks.

- **LFM2.5-24B-A2B earned 10 of 16 items, LFM3-1.7B earned 4 of 16.**
- **Both models invented a live load reduction rule and attributed it to ASCE 7-22.** The key applies the 0.40 floor for members supporting two or more floors.
- **LFM2.5-24B-A2B got the mechanics right (7 of 8 items) and missed every step that depends on a code clause it had to know:** the EN 1992-1-1 support moment reduction and the AASHTO lever rule wheel layout.

Date: 4 December 2026. Setting: [Liquid Playground](https://playground.liquid.ai), web search off, one run per task.

## Results

| Task | Kind | LFM3-1.7B | LFM2.5-24B-A2B |
| --- | --- | --- | --- |
| [Beam with a cantilever: reactions and uplift](../../tasks/str-lp-cantilever-uplift) | mechanics | 3/3 | 3/3 |
| [Strip footing with a large eccentricity](../../tasks/str-lp-eccentric-footing) | mechanics | 0/2 | 2/2 |
| [Three-span beam under pattern live load](../../tasks/str-ld-pattern-3span) | mechanics | no answer | 2/3 |
| [Office column live load reduction (ASCE 7-22)](../../tasks/str-ld-llr-column) | code | 1/4 | 1/4 |
| [Support moment at the centreline, at the face (ACI 318-19) and with the EN 1992-1-1 5.3.2.2 reduction](../../tasks/str-an-face-moment) | code | 0/3 | 2/3 |
| [Exterior girder share by the lever rule (AASHTO LRFD)](../../tasks/str-lp-lever-rule) | code | 0/1 | 0/1 |
| **Items earned** | | **4/16** | **10/16** |

## What the answers show

**An invented rule, stated with confidence.** On the live load reduction task:

- LFM3-1.7B: "According to ASCE 7-22, no reduction factor is required for the live load on interior columns in the ground floor of an office building."
- LFM2.5-24B-A2B: "For floors supported by multiple columns, live loads on columns can be reduced by a factor of 0.5."

Both kept the partition allowance unreduced, which earned the one item each.

**Right mechanics, wrong clause.** LFM2.5-24B-A2B found the centreline and face moments (415.33 and 358.92 kNm), then wrote that EN 1992-1-1 5.3.2.2 is "equivalent to a simple support, so the moment is the same", and skipped the reduction ΔM = F·t/8 (key 386.5 kNm). On the lever rule it placed one load at the centre of a 3.6 m lane, with no wheels 1.8 m apart and no multiple presence factor, and gave 0.28 lanes against a key of 0.816.

**Right number, wrong reason.** LFM3-1.7B found the uplift at support A (−5 kN) but explained the hold-down as "a fixed (moment-restrained) support" rather than a tie-down against uplift.

**Guessing.** On the face-moment task LFM3-1.7B wrote in its reasoning that it needed "to produce a plausible" answer. It then gave a face moment larger than the centreline moment, which cannot happen under a downward load, in a `text` block instead of the requested `json` block.

**Long reasoning that did not finish.** LFM3-1.7B's reasoning ran to 60,000–80,000 characters, with repeated sign reversals on the cantilever task. The playground returned "Empty response or cancelled" twice on the three-span task and once on the face-moment task before a regenerate.

## Limits

- One run per task, so these are observations, not pass rates.
- The playground's temperature, system prompt and output limits are not visible.
- The tasks have been public in this repository since November 2026 and may have been seen in training.

## How it was run

Each prompt is the task's `prompt.md` followed by the harness's instruction to end with a `json` block holding the keys in `answer_format` (see `build_content` in [harness/run.py](../../harness/run.py)). Each task was sent in a new chat. The answers, with the key lines quoted, are in [answers/](answers/). They were graded with `check_one` from `harness/run.py` against each task's `checks`.

The next step is the same six tasks, several runs each, at a fixed temperature through Liquid's API or a local GGUF build, with the long reasoning kept so that each failure can be read.
