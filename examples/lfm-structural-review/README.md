# Structural Engineering Review with LFMs

Ask a small language model the questions a structural engineer checks in a design review, and grade every answer against an expert key, item by item. Each task ends with the JSON keys the answer must give, for example:

```json
{"RA_kN": -5, "RB_kN": 75, "holddown_needed_at_A": true}
```

The 24 tasks come from the Review Notebook in this repository. Some need only mechanics, such as the reactions of a beam with a cantilever or the soil pressure under an eccentric footing. Others need a clause the model has to know: live load reduction in ASCE 7-22, the support moment reduction in EN 1992-1-1, the lever rule in AASHTO LRFD. The notebook runs any model behind an OpenAI-compatible endpoint, so an LFM on your laptop and a frontier model through a proxy are scored the same way.

## Results

A first pilot on six of the tasks, one answer per task, in the [Liquid Playground](https://playground.liquid.ai) with web search off:

| Model | Items earned | Item accuracy (95% CI) | Tasks fully right | Parse rate |
| --- | ---: | ---: | ---: | ---: |
| **LFM2.5-24B-A2B** | **10 / 16** | **62.5%** [37.5, 87.5] | 2 / 6 | 6 / 6 |
| LFM3-1.7B | 4 / 16 | 25.0% [0.0, 60.0] | 1 / 6 | 4 / 6 |

- **Item accuracy**: items within the key's tolerance, out of all items asked. **Tasks fully right**: every item of the task right.
- **Parse rate**: answers that end with a `json` block. LFM3-1.7B returned an empty answer on one task and fenced another as `text`.
- 95% confidence intervals come from a bootstrap over the six tasks, so they are wide.

LFM2.5-24B-A2B got 7 of the 8 mechanics items and missed the steps that depend on a code clause. Both models stated a live load reduction rule that is not in ASCE 7-22: LFM3-1.7B said no reduction applies to a ground-floor column, and LFM2.5-24B-A2B applied 0.5 "for floors supported by multiple columns"; the key applies the 0.40 floor for members supporting two or more floors. [RESULTS.md](RESULTS.md) has every task, the quoted answers and the limits of a single run.

## Files

| File | Purpose |
| --- | --- |
| [`notebooks/evaluate.ipynb`](notebooks/evaluate.ipynb) | Run a model on the tasks, score every run in `results/`, and read the wrong answers next to the key. |
| [`review_eval.py`](review_eval.py) | Task loader, prompt, OpenAI-compatible runner and scorer, used by the notebook. |
| [`results/`](results/) | One JSONL file per run. It starts with the two pilot runs from the Liquid Playground. |
| [`.env.example`](.env.example) | Endpoint settings for local servers, Liquid's API or a LiteLLM proxy. |
| [`../../tasks/`](../../tasks/) | The tasks: `prompt.md`, and `task.json` with the answer format, the key and the expert's note on usual mistakes. |

## Data

The 24 text-only Review Notebook tasks of [expert-eval-harness](https://github.com/sabaazdn73/expert-eval-harness), 75 items in all, in three modules:

| Module | Tasks | Examples |
| --- | ---: | --- |
| 1. Load path and static equilibrium | 8 | cantilever uplift, eccentric footing, pile cap, rigid diaphragm, lever rule |
| 2. Loads and load combinations | 8 | live load reduction, pattern live load, snow drift, ELF base shear, EN 1990 6.10 |
| 3. Structural analysis | 8 | moment at the column face, moment redistribution, portal method, direct design method |

Each key was written by a structural engineer, with every number computed in a script, and its note lists the wrong answers a model tends to give. The tasks have been public on GitHub since November 2026, so a model may have seen them in training.

## Run a model

You need [llama.cpp](https://github.com/ggml-org/llama.cpp) to serve the model locally and [uv](https://docs.astral.sh/uv/) to run the notebook. Serve LFM3-1.7B:

```bash
llama-server -hf LiquidAI/LFM3-1.7B-GGUF:Q4_K_M --ctx-size 32768 --jinja
```

Then, in another terminal:

```bash
git clone https://github.com/sabaazdn73/expert-eval-harness
cd expert-eval-harness/examples/lfm-structural-review
cp .env.example .env  # the default points to llama-server on localhost:8080
uv run --group dev jupyter lab
```

Open `notebooks/evaluate.ipynb`, set `RUN_NAME`, `MODEL`, `TASK_SET` (`"pilot"` or `"all"`) and `N_RUNS`, and run it from the top. The default settings are the model card's settings for math and STEM (temperature 1.0, top-p 0.95, top-k 20), with room for the model to think. Each run writes `results/<RUN_NAME>.jsonl`; answers already there are skipped, so a run resumes where it stopped.

Other endpoints work the same way: LM Studio, Ollama, [Liquid's API](https://www.liquid.ai/en/api) (set `OPENAI_BASE_URL` and `OPENAI_API_KEY` from its docs), or Gemini, Claude and GPT models through a [LiteLLM](https://docs.litellm.ai/docs/simple_proxy) proxy. On Colab, the setup cell clones the repository for you.

## Going further

- **Run each task several times.** One answer per task shows what a model can do; three to five show how often it does it.
- **Read the wrong answers.** The last cells print each wrong item next to the key and the expert's note. A wrong number usually matches one of the mistakes the note lists, which tells you what the model does not know.
- **Give the model the code text.** In the larger evaluation in this repository, giving models the cited standards as look-up tools raised the items that need the governing clause from 0% to 73%. A small model with retrieval over the right clause may close much of the gap that fine-tuning alone would not.
- **Fine-tune on some tasks and test on the others.** Keep the six pilot tasks as a held-out check, so a gain on the training tasks is not mistaken for a gain in engineering judgment.
