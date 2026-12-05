"""Prompts and answer-key rewards for the punching shear review tasks.

The reward follows the structural_review_env rubric: 0 if a critical check
fails (the verdict on whether the slab is adequate), otherwise the fraction
of checks that pass.
"""

import json
import re

from punching_shear import generate_task

SYSTEM_PROMPT = (
    "You are a structural engineer reviewing a calculation before it is "
    "signed. Check every step against ACI 318-19. Work through the check "
    "briefly, then end your reply with a fenced ```json block that has "
    "exactly the keys you are asked for."
)

_FENCED_JSON = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.S)
_BARE_JSON = re.compile(r"\{[^{}]*\}", re.S)


def user_prompt(task):
    """The task text followed by the keys of the JSON answer."""
    keys = "\n".join(
        f'  "{key}": {description}' for key, description in task["answer_format"].items()
    )
    return task["prompt"] + "\n\nEnd with a ```json block with exactly these keys:\n{\n" + keys + "\n}"


def make_tasks(n, seed, exclude=()):
    """Draw n distinct tasks, skipping the ids in ``exclude``."""
    import random

    rng, tasks, seen = random.Random(seed), [], set(exclude)
    while len(tasks) < n:
        task = generate_task(rng)
        if task["id"] not in seen:
            seen.add(task["id"])
            tasks.append(task)
    return tasks


def parse_answer(text):
    """The last JSON object in a reply, or None."""
    for pattern in (_FENCED_JSON, _BARE_JSON):
        for candidate in reversed(pattern.findall(text or "")):
            try:
                value = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                return value
    return None


def check_one(check, answer):
    """True if the answer passes one check of the key."""
    field = check["field"]
    if answer is None or field not in answer:
        return False
    got, expected, kind = answer[field], check["expected"], check.get("type", "number")
    if kind == "number":
        try:
            value = float(str(got).replace(",", ""))
        except ValueError:
            return False
        tolerance = max(check.get("tol_abs", 0.0), abs(expected) * check.get("tol_rel", 0.0))
        return abs(value - expected) <= tolerance
    if kind == "bool":
        if isinstance(got, bool):
            return got == expected
        text = str(got).strip().lower()
        return text in ("true", "false", "yes", "no") and (text in ("true", "yes")) == expected
    if kind == "choice":
        return str(got).strip().lower() == str(expected).strip().lower()
    return False


def score(checks, text):
    """Reward and per-check outcome for one reply."""
    answer = parse_answer(text)
    passed = {check["field"]: check_one(check, answer) for check in checks}
    if answer is None or any(check.get("critical") and not passed[check["field"]] for check in checks):
        reward = 0.0
    else:
        reward = sum(passed.values()) / len(checks)
    return reward, passed


def completion_text(completion):
    """Text of a TRL completion, conversational or plain."""
    if isinstance(completion, str):
        return completion
    return "".join(message.get("content") or "" for message in completion)


def review_reward(completions, checks, **kwargs):
    """GRPO reward function: TRL passes the ``checks`` column of the dataset."""
    return [score(json.loads(c), completion_text(t))[0] for t, c in zip(completions, checks)]
