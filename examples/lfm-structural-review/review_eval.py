"""Structural engineering review tasks for small language models: loader, prompt, runner and scorer.

The tasks come from the Review Notebook in this repository (`tasks/`, the folders whose `source` is the
Review Notebook). Each task is a short engineering question with an answer key: numbers with a tolerance,
and yes/no items. A model answers in prose and ends with a JSON block; every key in that block is checked
against the expert key, item by item.

Shared by notebooks/evaluate.ipynb.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

TASKS_DIR = Path(__file__).resolve().parents[2] / "tasks"

# The six tasks of the first pilot (December 2026), three on mechanics and three that need a code clause.
PILOT = (
    "str-lp-cantilever-uplift",
    "str-lp-eccentric-footing",
    "str-ld-pattern-3span",
    "str-ld-llr-column",
    "str-an-face-moment",
    "str-lp-lever-rule",
)

MODULES = {
    "Module 1": "Load path and static equilibrium",
    "Module 2": "Loads and load combinations",
    "Module 3": "Structural analysis",
}

ANSWER_SUFFIX = "\n\nAfter your working, end your reply with a fenced ```json block containing exactly these keys:\n"


@dataclass
class Task:
    task_id: str
    title: str
    module: str
    prompt_text: str
    answer_format: dict
    checks: list[dict]
    expert_notes: str = ""
    rubric: list[dict] = field(default_factory=list)

    @property
    def n_items(self) -> int:
        return len(self.checks)


def load_tasks(task_set: str | tuple[str, ...] = "all", tasks_dir: str | Path = TASKS_DIR) -> list[Task]:
    """The Review Notebook tasks: "all", "pilot", or a tuple of task ids."""
    tasks_dir = Path(tasks_dir)
    if task_set == "pilot":
        wanted = PILOT
    elif task_set == "all":
        wanted = None
    else:
        wanted = tuple(task_set)
    tasks = []
    for path in sorted(tasks_dir.glob("*/task.json")):
        data = json.loads(path.read_text())
        source = data.get("source", "")
        if not source.startswith("Review Notebook") or data.get("files"):
            continue
        if wanted is not None and data["id"] not in wanted:
            continue
        module = next((m for m in MODULES if m in source), "")
        tasks.append(
            Task(
                task_id=data["id"],
                title=data["title"],
                module=module,
                prompt_text=(path.parent / data.get("prompt", "prompt.md")).read_text().strip(),
                answer_format=data["answer_format"],
                checks=data["checks"],
                expert_notes=data.get("expert_notes", ""),
                rubric=data.get("rubric", []),
            )
        )
    if wanted is not None:
        missing = set(wanted) - {task.task_id for task in tasks}
        if missing:
            raise ValueError(f"Tasks not found in {tasks_dir}: {sorted(missing)}")
        tasks.sort(key=lambda task: wanted.index(task.task_id))
    return tasks


def build_prompt(task: Task) -> str:
    """The task text, then the instruction to end with a JSON block (the same wording as the harness)."""
    lines = "\n".join(f'  "{key}": {kind}' for key, kind in task.answer_format.items())
    return task.prompt_text + ANSWER_SUFFIX + "{\n" + lines + "\n}"


def strip_reasoning(text: str) -> str:
    """Drop a <think>...</think> block, so a JSON draft inside the reasoning is not taken as the answer."""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def parse_answer(text: str) -> dict | None:
    """The last fenced ```json block that parses, or None. A block fenced as ```text does not count."""
    for block in reversed(re.findall(r"```json\s*(\{.*?\})\s*```", strip_reasoning(text), flags=re.S)):
        try:
            return json.loads(block)
        except ValueError:
            continue
    return None


def check_item(check: dict, answer: dict | None) -> bool:
    """One item: a number within its tolerance, or a yes/no value."""
    if answer is None or check["field"] not in answer:
        return False
    got = answer[check["field"]]
    if check.get("type", "number") == "bool":
        if isinstance(got, bool):
            return got == check["expected"]
        text = str(got).strip().lower()
        return text in ("true", "false", "yes", "no") and (text in ("true", "yes")) == check["expected"]
    try:
        value = float(str(got).replace(",", ""))
    except ValueError:
        return False
    tolerance = max(check.get("tol_abs", 0), abs(check["expected"]) * check.get("tol_rel", 0))
    return abs(value - check["expected"]) <= tolerance


def make_record(task: Task, model: str, answer: str, run_index: int = 0, **extra) -> dict:
    parsed = parse_answer(answer)
    items = {check["field"]: check_item(check, parsed) for check in task.checks}
    return {
        "item_id": f"{task.task_id}#{run_index}",
        "task_id": task.task_id,
        "module": task.module,
        "run_index": run_index,
        "model": model,
        "answer": answer,
        "parsed": parsed is not None,
        "parsed_answer": parsed,
        "items": items,
        "items_earned": sum(items.values()),
        "items_total": task.n_items,
        "task_correct": all(items.values()),
        **extra,
    }


def append_jsonl(path: str | Path, record: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(record) + "\n")


def read_jsonl(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _todo(tasks: list[Task], n_runs: int, path: Path) -> list[tuple[Task, int]]:
    done = {record["item_id"] for record in read_jsonl(path)}
    todo = [(task, i) for task in tasks for i in range(n_runs) if f"{task.task_id}#{i}" not in done]
    print(f"{path.stem}: {len(todo)} answers to get, {len(tasks) * n_runs - len(todo)} already in {path}")
    return todo


def api_request(task: Task, model: str, extra: dict) -> dict:
    """An OpenAI-format chat request. `extra` adds sampling settings; a None value drops a setting."""
    request = {"model": model, "messages": [{"role": "user", "content": build_prompt(task)}], **extra}
    return {key: value for key, value in request.items() if value is not None}


def run_api(
    client,
    tasks: list[Task],
    run_name: str,
    model: str,
    extra: dict | None = None,
    n_runs: int = 1,
    results_dir: str | Path = "results",
    max_workers: int = 1,
    attempts: int = 5,
) -> Path:
    """Ask a model every task `n_runs` times and append one record per answer to results/<run_name>.jsonl.

    Works with any OpenAI-compatible endpoint: llama-server, LM Studio, Ollama, Liquid's API, or a
    LiteLLM proxy for frontier models. Answers already in the file are skipped, so an interrupted run
    resumes. Keep max_workers at 1 for a local server that handles one request at a time.
    """
    import time
    from concurrent.futures import ThreadPoolExecutor, as_completed

    extra = extra or {}
    path = Path(results_dir) / f"{run_name}.jsonl"

    def run_one(task: Task, run_index: int) -> dict:
        request = api_request(task, model, extra)
        for attempt in range(attempts):
            try:
                start = time.perf_counter()
                response = client.chat.completions.create(**request)
                break
            except Exception as error:  # rate limits, timeouts, a local server still loading the model
                status = getattr(error, "status_code", None)
                if attempt == attempts - 1 or (status is not None and 400 <= status < 500 and status != 429):
                    raise
                print(f"retrying in {2**attempt}s after: {error}")
                time.sleep(2**attempt)
        message = response.choices[0].message
        usage = response.usage
        # llama-server and some providers return the reasoning separately from the answer.
        reasoning = getattr(message, "reasoning_content", None) or getattr(message, "reasoning", None)
        return make_record(
            task,
            run_name,
            message.content or "",
            run_index,
            reasoning=reasoning,
            finish_reason=response.choices[0].finish_reason,
            latency_s=time.perf_counter() - start,
            provider_model=response.model,
            settings=extra,
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
        )

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(run_one, task, i) for task, i in _todo(tasks, n_runs, path)]
        for future in as_completed(futures):
            try:
                append_jsonl(path, future.result())
            except Exception as error:
                print(f"{run_name}: answer failed: {error}")
    return path


def _bootstrap_item_accuracy(group, n_resamples: int = 2000, seed: int = 0) -> tuple[float, float]:
    """95% CI of item accuracy, resampling tasks (all runs of a task stay together)."""
    per_task = group.groupby("task_id")[["items_earned", "items_total"]].sum().to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(per_task), size=(n_resamples, len(per_task)))
    earned, total = per_task[idx].sum(axis=1).T
    accuracy = earned / np.maximum(total, 1)
    return float(np.percentile(accuracy, 2.5)), float(np.percentile(accuracy, 97.5))


def summarize(records: list[dict]) -> "pd.DataFrame":
    """One row per model: items earned, item accuracy with a 95% CI over tasks, tasks fully right, parse rate."""
    import pandas as pd

    records = pd.DataFrame(records)
    rows = []
    for model, group in records.groupby("model"):
        low, high = _bootstrap_item_accuracy(group)
        row = {
            "model": model,
            "n_tasks": group["task_id"].nunique(),
            "runs_per_task": round(len(group) / group["task_id"].nunique(), 1),
            "items_earned": int(group["items_earned"].sum()),
            "items_total": int(group["items_total"].sum()),
            "item_accuracy": group["items_earned"].sum() / group["items_total"].sum(),
            "ci_low": low,
            "ci_high": high,
            "tasks_fully_right": group["task_correct"].mean(),
            "parse_rate": group["parsed"].mean(),
        }
        if "completion_tokens" in group and group["completion_tokens"].notna().any():
            row["completion_tokens_p50"] = group["completion_tokens"].median()
        rows.append(row)
    return pd.DataFrame(rows)


def per_task(records: list[dict]) -> "pd.DataFrame":
    """Items earned out of items asked, per task and model, summed over runs."""
    import pandas as pd

    records = pd.DataFrame(records)
    cell = records.groupby(["task_id", "model"]).apply(
        lambda group: f"{int(group['items_earned'].sum())}/{int(group['items_total'].sum())}", include_groups=False
    )
    return cell.unstack("model")


def per_module(records: list[dict]) -> "pd.DataFrame":
    """Item accuracy by Review Notebook module."""
    import pandas as pd

    records = pd.DataFrame(records)
    sums = records.groupby(["module", "model"])[["items_earned", "items_total"]].sum()
    return (sums["items_earned"] / sums["items_total"]).unstack("model")


def explain(task: Task, record: dict) -> str:
    """The key next to the model's answer, item by item, with the expert's note on the usual errors."""
    lines = [f"{task.task_id}: {task.title}", f"model: {record['model']} (run {record['run_index']})"]
    answer = record.get("parsed_answer") or {}
    for check in task.checks:
        mark = "ok " if record["items"].get(check["field"]) else "no "
        expected = check["expected"]
        if check.get("type", "number") != "bool":
            expected = f"{expected} ± {check.get('tol_abs', 0)}"
        lines.append(f"  {mark} {check['field']}: answered {answer.get(check['field'], '-')}, key {expected}")
    if not record["parsed"]:
        lines.append("  (no ```json block in the answer)")
    lines.append(f"expert note: {task.expert_notes}")
    return "\n".join(lines)
