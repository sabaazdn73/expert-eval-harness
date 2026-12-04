# Pilot results

Both models were asked in the [Liquid Playground](https://playground.liquid.ai) on 4 December 2026, with web search off, one new chat per task and one answer per task. The playground's sampling settings are not shown. Answers were scored with `review_eval.py`: an item counts when its value in the answer's last `json` block is within the key's tolerance.

## Per task

| Task | Needs | LFM3-1.7B | LFM2.5-24B-A2B |
| --- | --- | ---: | ---: |
| Beam with a cantilever: reactions and uplift | mechanics | 3 / 3 | 3 / 3 |
| Strip footing with a large eccentricity | mechanics | 0 / 2 | 2 / 2 |
| Three-span beam under pattern live load | mechanics | 0 / 3 (no answer) | 2 / 3 |
| Office column live load reduction | ASCE 7-22 4.7 | 1 / 4 | 1 / 4 |
| Support moment at the centreline, at the column face, and with the EN reduction | ACI 318-19, EN 1992-1-1 5.3.2.2 | 0 / 3 (`text` block) | 2 / 3 |
| Exterior girder share by the lever rule | AASHTO LRFD | 0 / 1 | 0 / 1 |
| **Items earned** | | **4 / 16** | **10 / 16** |

On the three mechanics tasks LFM2.5-24B-A2B earned 7 of 8 items and LFM3-1.7B 3 of 8. On the three tasks that need a code clause, both earned items only where the clause was not needed: the centreline and face moments (statics), and the unreduced partition load.

## What the answers show

- **An invented rule, stated with confidence.** LFM3-1.7B: "According to ASCE 7-22, no reduction factor is required for the live load on interior columns in the ground floor of an office building." LFM2.5-24B-A2B: "For floors supported by multiple columns, live loads on columns can be reduced by a factor of 0.5." Neither rule is in ASCE 7-22; 0.5 is the limit for a member supporting one floor, one of the wrong answers the key's note lists. The key: K_LL·A_T = 972 m², 0.25 + 4.57/√972 = 0.397, below the 0.40 floor for members supporting two or more floors, so 0.40. Both kept the partition load unreduced, which earned the one item each.
- **Right mechanics, missing clause.** LFM2.5-24B-A2B gave the centreline and face moments (415.33 and 358.92 kNm, key 415.3 and 358.9), then wrote that EN 1992-1-1 5.3.2.2 is "equivalent to a simple support, so the moment is the same", and skipped ΔM = F_Ed,sup·t/8 (key 386.5 kNm).
- **A lever rule without wheels.** LFM2.5-24B-A2B put one load at the centre of a 3.6 m lane, with no pair of wheels 1.8 m apart, inverted the lever-rule ratio and left out the multiple presence factor: 0.28 lanes against a key of 0.816. LFM3-1.7B placed a single wheel at the barrier face and gave 0.72.
- **Right number, wrong reason.** LFM3-1.7B found the uplift at support A (−5 kN) and said a hold-down is needed, but explained it as "a fixed (moment-restrained) support" rather than a tie-down against uplift. The yes/no item counts it as right; only reading the answer shows the reason is wrong.
- **A guess on the hardest task.** LFM3-1.7B's reasoning on the face-moment task says it needs "to produce a plausible" answer; it then gave a face moment larger than the centreline moment, which a downward load cannot produce.
- **Long reasoning, not always finished.** Both models reasoned at length: about 60,000 to 90,000 characters on the answers where it was recorded. LFM3-1.7B's went back and forth on signs on the cantilever task, and twice on the three-span task and once on the face-moment task the playground returned "Empty response or cancelled"; the face-moment task answered after a regenerate.

## Limits

- One answer per task: these are observations, not rates. The notebook runs each task several times at fixed settings.
- The playground's temperature, system prompt and output limit are not visible.
- The tasks are public on GitHub, so they may be in a model's training data.

The answers, with their key lines quoted, are in [docs/edge-models-pilot/answers](../../docs/edge-models-pilot/answers/), and the scored records in [results/](results/).
