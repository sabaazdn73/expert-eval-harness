# Teach a small model to review a structural calculation, with GRPO

A structural engineer who reviews a calculation before it is signed has to know which rule applies, not only do the arithmetic. This example trains **LFM3-1.7B** with GRPO to review a slab designer's punching shear check, written to ACI 318-19 in SI units: it has to find the right numbers, say whether the slab is adequate, and say whether the submitted check is correct.

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/sabaazdn73/expert-eval-harness/blob/main/examples/lfm-structural-review-grpo/lfm3_structural_review_grpo.ipynb)

## The tasks

`punching_shear.py` draws a flat plate at an interior, edge or corner column, with a designer's check of it. The key is computed, so there are as many tasks as needed and none of them is in a model's training data.

Three quarters of the submitted checks contain one error that engineers make in practice:

| Error | What the designer did |
| --- | --- |
| `omit_lambda_s` | Left out the size effect factor lambda_s of Eq. (22.5.5.1.3), new for two-way shear in the 2019 edition |
| `interior_alpha_s` | Used alpha_s = 40, the interior-column value, at an edge or corner column (Sec. 22.6.5.3) |
| `no_gamma_v` | Left out the share of the unbalanced moment carried by eccentric shear (Sec. 8.4.4.2) |
| `none` | Nothing: the check is right |

Half of the checks with an error call an inadequate slab adequate. The load is drawn so that vu / (phi vc) is between 0.70 and 0.94 or between 1.06 and 1.30, so the right verdict never depends on rounding.

## The reward

Each reply ends with a JSON object of eight items: bo, lambda_s, the governing expression of Table 22.6.5.2, vc, phi vc, vu, whether the slab is adequate, and whether the submittal is correct. The reward is

- **0** if the verdict on the slab is wrong, whatever the numbers;
- otherwise, the **fraction of the eight items** within the key's tolerance.

## Files

| File | Purpose |
| --- | --- |
| [`lfm3_structural_review_grpo.ipynb`](lfm3_structural_review_grpo.ipynb) | Measure LFM3-1.7B on 200 held-out tasks, train it with GRPO and LoRA, measure it again, by type of error. |
| [`punching_shear.py`](punching_shear.py) | Task generator and answer key. |
| [`scoring.py`](scoring.py) | Prompt, answer parser and the GRPO reward function. |
| [`../../tests/test_grpo_example.py`](../../tests/test_grpo_example.py) | Offline tests: the key against a hand calculation, the planted errors, the reward. |

## Run it

Fine-tuning needs a GPU. The notebook is set for one GPU with 24 GB or more; on a free Colab T4, lower `max_completion_length` and `max_steps`. The generator and the reward run anywhere:

```bash
python3 -m unittest tests.test_grpo_example -v
```

## Status

The notebook has not been run end to end yet, so there are no results here. They will be added after the first run, with the before-and-after table and the replies to read.

## Limits

- One family of tasks: punching shear without shear reinforcement, with moment transfer at interior columns only. A model that learns it has learned one check, not structural review.
- The reward checks the numbers and the verdict, not the reasoning. A reply can earn points with the right numbers for the wrong reason, so read the replies as well as the scores.
- The keys use the SI equations of ACI 318-19 Appendix C. vc and phi vc are checked to 3%, so a reply that converts the inch-pound equations exactly still passes: expression (b) differs by 2.4%.
