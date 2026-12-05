"""Offline tests for the punching shear generator and the GRPO reward of
examples/lfm-structural-review-grpo. No GPU or API key needed.

    python3 -m unittest discover -s tests -v
"""
import json
import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "examples", "lfm-structural-review-grpo"))

import punching_shear as ps  # noqa: E402
from scoring import check_one, make_tasks, parse_answer, review_reward, score  # noqa: E402


def key_reply(task, **changes):
    key = {c["field"]: c["expected"] for c in task["checks"]}
    key.update(changes)
    return "Checked.\n```json\n" + json.dumps(key) + "\n```"


class TestGenerator(unittest.TestCase):
    def test_interior_key_matches_a_hand_calculation(self):
        params = {"location": "interior", "c1": 400, "c2": 400, "d": 300, "fc": 30, "vu_kn": 900, "msc_knm": 60.0}
        key = ps._evaluate(params)
        bo, b = 2800, 700
        vc = 0.33 * math.sqrt(2 / (1 + 0.004 * 300)) * math.sqrt(30)
        jc = 300 * b**3 / 6 + b * 300**3 / 6 + 300 * b * b**2 / 2
        vu = 900e3 / (bo * 300) + 0.4 * 60e6 * (b / 2) / jc
        self.assertEqual(key["bo_mm"], bo)
        self.assertAlmostEqual(key["vc_MPa"], vc)
        self.assertAlmostEqual(key["vu_MPa"], vu)

    def test_every_flaw_changes_the_submittal_and_keeps_a_clear_verdict(self):
        for flaw in ps.FLAWS:
            for seed in range(10):
                task = ps.generate_task(random.Random(seed), flaw=flaw)
                key = ps._evaluate(task["params"])
                ratio = key["vu_MPa"] / key["phi_vc_MPa"]
                self.assertTrue(0.70 <= ratio <= 0.94 or 1.06 <= ratio <= 1.30)
                if flaw != "none":
                    wrong = ps._evaluate(task["params"], flaw)
                    self.assertTrue(any(abs(wrong[k] / key[k] - 1) > 0.03 for k in ("vc_MPa", "vu_MPa")))

    def test_inch_pound_expression_b_passes_the_vc_check(self):
        params = {"location": "interior", "c1": 300, "c2": 1200, "d": 200, "fc": 30, "vu_kn": 500, "msc_knm": 0.0}
        key = ps._evaluate(params)
        self.assertEqual(key["governing_expression"], "b")
        mpa_per_psi = 0.006894757293168361
        vc_us = (2 + 4 / 4) * math.sqrt(30 / mpa_per_psi) * mpa_per_psi  # 2.4% below the SI 0.17 form
        check = next(c for c in ps.build_checks(key, True) if c["field"] == "vc_MPa")
        self.assertTrue(check_one(check, {"vc_MPa": vc_us}))

    def test_train_and_test_sets_do_not_overlap(self):
        train = make_tasks(300, seed=0)
        test = make_tasks(50, seed=1, exclude={t["id"] for t in train})
        self.assertFalse({t["id"] for t in train} & {t["id"] for t in test})


class TestReward(unittest.TestCase):
    def setUp(self):
        self.task = ps.generate_task(random.Random(5))
        self.checks = json.dumps(self.task["checks"])

    def test_key_scores_one_and_wrong_verdict_scores_zero(self):
        adequate = next(c["expected"] for c in self.task["checks"] if c["field"] == "adequate")
        self.assertEqual(score(self.task["checks"], key_reply(self.task))[0], 1.0)
        self.assertEqual(score(self.task["checks"], key_reply(self.task, adequate=not adequate))[0], 0.0)
        self.assertAlmostEqual(score(self.task["checks"], key_reply(self.task, bo_mm=1))[0], 7 / 8)

    def test_a_non_answer_does_not_pass_a_false_verdict(self):
        check = {"field": "ok", "type": "bool", "expected": False}
        for got in (1.0, 0, "inadequate", "", None):
            self.assertFalse(check_one(check, {"ok": got}), got)
        for got in (False, "false", " No "):
            self.assertTrue(check_one(check, {"ok": got}), got)

    def test_trl_reward_function_reads_conversational_completions(self):
        completions = [[{"role": "assistant", "content": key_reply(self.task)}], [{"role": "assistant", "content": "no json"}]]
        self.assertEqual(review_reward(completions, [self.checks, self.checks]), [1.0, 0.0])

    def test_parse_answer_takes_the_last_json_object(self):
        self.assertEqual(parse_answer('{"a": 1} then ```json\n{"a": 2}\n```'), {"a": 2})
        self.assertIsNone(parse_answer("nothing"))


if __name__ == "__main__":
    unittest.main()
