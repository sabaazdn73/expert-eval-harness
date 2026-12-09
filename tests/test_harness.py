"""Offline tests for the parts of the harness that decide grades and spend money. No API key needed.

    python3 -m unittest discover -s tests -v
"""
import argparse
import io
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from unittest import mock

from harness import api, grader_tools, run
from harness.refs import RefLibrary


def key_task(tmp, items=((1, 2, True), (2, 1, False))):
    os.makedirs(tmp, exist_ok=True)
    open(os.path.join(tmp, "prompt.md"), "w").write("Review the beam.")
    open(os.path.join(tmp, "key.md"), "w").write("Item 1: find X. Item 2: find Y.")
    t = {"id": "t", "key_file": "key.md",
         "items": [{"id": str(i), "points": p, "required": r} for i, p, r in items],
         "max_score": sum(p for _, p, _ in items), "pass_score": 2}
    json.dump(t, open(os.path.join(tmp, "task.json"), "w"))
    return run.load_task(tmp)


class JudgeParsing(unittest.TestCase):
    verdicts = {"items": [{"id": "1", "points": 2, "reason": "ok"}, {"id": "2", "points": 1, "reason": "ok"}]}

    def test_compact_indented_fenced(self):
        for text in (json.dumps(self.verdicts),
                     json.dumps(self.verdicts, indent=2),
                     "Thinking...\n```json\n" + json.dumps(self.verdicts, indent=4) + "\n```\n"):
            self.assertEqual(len(run.parse_judge_json(text)["items"]), 2, text[:40])

    def test_last_object_wins(self):
        example = '{"items": [{"id": "x", "points": 0}]}'
        text = "Format example " + example + " and my grade:\n" + json.dumps(self.verdicts, indent=2)
        self.assertEqual(run.parse_judge_json(text)["items"][0]["id"], "1")

    def test_no_json(self):
        self.assertEqual(run.parse_judge_json("no json here {not json}"), {})

    def test_judge_key_scores_indented_reply(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            reply = json.dumps(self.verdicts, indent=2)
            with mock.patch.object(api, "call", return_value=(reply, {"stop_reason": "end_turn"})):
                scored, _ = run.judge_key(task, "answer", "claude-sonnet-5-5")
            self.assertEqual([v["points"] for v in scored], [2.0, 1.0])
            self.assertEqual(run.key_pass(task, scored), (3.0, True))

    def test_missing_items_is_a_grade_error_not_a_zero(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            reply = json.dumps({"items": [{"id": "1", "points": 2}]})
            with mock.patch.object(api, "call", return_value=(reply, {"stop_reason": "end_turn"})):
                with self.assertRaises(run.GradeError):
                    run.judge_key(task, "answer", "claude-sonnet-5-5")

    def test_cut_off_judge_retries_then_errors(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            with mock.patch.object(api, "call", return_value=("", {"stop_reason": "max_tokens"})) as c:
                with self.assertRaises(run.GradeError):
                    run.judge_key(task, "answer", "claude-sonnet-5-5")
            self.assertEqual(c.call_count, 2)

    def test_all_or_nothing_and_required(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            reply = json.dumps({"items": [{"id": "1", "points": 1}, {"id": "2", "points": 1}]})
            with mock.patch.object(api, "call", return_value=(reply, {"stop_reason": "end_turn"})):
                scored, _ = run.judge_key(task, "answer", "claude-sonnet-5-5")
            self.assertEqual([v["points"] for v in scored], [0.0, 1.0])  # partial 1/2 on item 1 earns nothing
            self.assertFalse(run.key_pass(task, scored)[1])  # required item 1 missed

    def test_judge_prompt_puts_key_before_response_with_cache_point(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            seen = {}

            def fake(model, content, **kw):
                seen["content"] = content
                return json.dumps(self.verdicts), {"stop_reason": "end_turn"}
            with mock.patch.object(api, "call", side_effect=fake):
                run.judge_key(task, "THE ANSWER", "claude-sonnet-5-5")
            first, second = seen["content"]
            self.assertIn("answer_key", first["text"])
            self.assertNotIn("THE ANSWER", first["text"])
            self.assertIn("cache_control", first)
            self.assertIn("THE ANSWER", second["text"])
            self.assertNotIn("cache_control", second)


class Streams(unittest.TestCase):
    def sse(self, events):
        return io.BytesIO("".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode())

    def test_complete_stream(self):
        msg = api._assemble(self.sse([
            {"type": "message_start", "message": {"usage": {"input_tokens": 5}}},
            {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
            {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "hi"}},
            {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 2}},
            {"type": "message_stop"}]))
        self.assertEqual(msg["content"][0]["text"], "hi")
        self.assertEqual(msg["stop_reason"], "end_turn")

    def test_cut_stream_is_retried_not_accepted(self):
        with self.assertRaises(api.StreamCut):
            api._assemble(self.sse([
                {"type": "message_start", "message": {}},
                {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
                {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "half an ans"}}]))

    def test_overloaded_event_is_retryable(self):
        with self.assertRaises(api.StreamCut):
            api._assemble(self.sse([{"type": "message_start", "message": {}},
                                    {"type": "error", "error": {"type": "overloaded_error"}}]))

    def test_cost_estimate(self):
        self.assertAlmostEqual(api.cost_of("claude-sonnet-5-5", {"input_tokens": 1_000_000}), 2.0)
        self.assertAlmostEqual(api.cost_of("claude-sonnet-5-5", {"cache_read_input_tokens": 1_000_000}), 0.1)
        self.assertAlmostEqual(api.cost_of("claude-haiku-5-5", {"input_tokens": 50_000}), 0.005)
        self.assertAlmostEqual(api.cost_of("claude-haiku-5-5", {"input_tokens": 200_000}), 0.1)


class Batches(unittest.TestCase):
    """--batch: plain calls made together go out as one Message Batch, at half price, matched by custom_id."""

    def setUp(self):
        api.reset_meter()
        self.sent = []

    def tearDown(self):
        api.disable_batch()
        api.reset_meter()

    def fake_api(self, outcome):
        def request(method, url, body=None):
            if method == "POST":
                self.sent.append(body["requests"])
                return {"id": "msgbatch_test", "processing_status": "in_progress"}
            return {"id": "msgbatch_test", "processing_status": "ended", "results_url": "https://results",
                    "request_counts": {"succeeded": len(self.sent[-1])}}

        def results(url):
            lines = [outcome(r) for r in self.sent[-1]]
            return list(reversed(lines))  # results can arrive in any order
        return request, results

    def call_together(self, n):
        out = [None] * n

        def worker(i):
            try:
                out[i] = api.call("claude-haiku-5-5", [{"type": "text", "text": f"question {i}"}], max_tokens=100)
            except api.APIError as e:
                out[i] = e
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(10)
        return out

    def test_calls_made_together_are_one_batch_at_half_price(self):
        usage = {"input_tokens": 1000, "output_tokens": 500}

        def outcome(r):
            q = r["params"]["messages"][0]["content"][0]["text"]
            return {"custom_id": r["custom_id"], "result": {"type": "succeeded", "message": {
                "content": [{"type": "text", "text": "answer to " + q}], "stop_reason": "end_turn", "usage": usage}}}
        request, results = self.fake_api(outcome)
        api.enable_batch(idle=0.2, poll=0.01, log=lambda m: None)
        with mock.patch.object(api, "_batch_request", side_effect=request), \
                mock.patch.object(api, "_batch_results", side_effect=results):
            out = self.call_together(3)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(len(self.sent[0]), 3)
        self.assertTrue(all("stream" not in r["params"] for r in self.sent[0]))
        self.assertEqual(len({r["custom_id"] for r in self.sent[0]}), 3)
        for i, (text, u) in enumerate(out):
            self.assertEqual(text, f"answer to question {i}")
            self.assertEqual(u["stop_reason"], "end_turn")
        self.assertAlmostEqual(api.spent()[0], 3 * api.cost_of("claude-haiku-5-5", usage) * 0.5)
        self.assertEqual(api.batch_ids(), ["msgbatch_test"])

    def test_errored_and_expired_requests_raise_and_cost_nothing(self):
        def outcome(r):
            if r["params"]["messages"][0]["content"][0]["text"].endswith("0"):
                return {"custom_id": r["custom_id"], "result": {"type": "errored", "error": {
                    "type": "error", "error": {"type": "invalid_request_error", "message": "bad"}}}}
            return {"custom_id": r["custom_id"], "result": {"type": "expired"}}
        request, results = self.fake_api(outcome)
        api.enable_batch(idle=0.1, poll=0.01, log=lambda m: None)
        with mock.patch.object(api, "_batch_request", side_effect=request), \
                mock.patch.object(api, "_batch_results", side_effect=results):
            out = self.call_together(2)
        self.assertIn("invalid_request_error", str(out[0]))
        self.assertIn("expired", str(out[1]))
        self.assertEqual(api.spent()[0], 0)

    def test_failed_batch_creation_reaches_every_caller(self):
        api.enable_batch(idle=0.1, poll=0.01, log=lambda m: None)
        with mock.patch.object(api, "_batch_request", side_effect=api.APIError("HTTP 401")):
            out = self.call_together(2)
        self.assertTrue(all(isinstance(o, api.APIError) and "batch failed" in str(o) for o in out))

    def test_estimate_halves_plain_claude_calls_only(self):
        with tempfile.TemporaryDirectory() as d:
            t = key_task(d)
            base = dict(with_refs=False, est_output=10000, est_output_low=5000, judge_tools=False, model_library=False)
            plain = run.estimate_cost([t], {"claude-sonnet-5-5": 2}, ["claude-opus-5-5"], argparse.Namespace(**base))
            half = run.estimate_cost([t], {"claude-sonnet-5-5": 2}, ["claude-opus-5-5"],
                                     argparse.Namespace(**base, batch=True))
            self.assertAlmostEqual(half["high"]["anthropic"], plain["high"]["anthropic"] / 2)
            t["code_execution"] = True  # a tool loop is not batched
            tool = run.estimate_cost([t], {"claude-sonnet-5-5": 2}, [], argparse.Namespace(**base))
            tool_b = run.estimate_cost([t], {"claude-sonnet-5-5": 2}, [], argparse.Namespace(**base, batch=True))
            self.assertAlmostEqual(tool["high"]["anthropic"], tool_b["high"]["anthropic"])


def tiny_library(lib):
    """A code-ref library of one source, "A", with 49 one-line pages."""
    os.makedirs(lib)
    c = sqlite3.connect(os.path.join(lib, "refs.sqlite"))
    c.execute("CREATE VIRTUAL TABLE pages USING fts5(source UNINDEXED, page UNINDEXED, body)")
    for i in range(1, 50):
        c.execute("INSERT INTO pages VALUES ('A', ?, ?)", (i, f"clause 18.10.{i} wall boundary element page {i}"))
    c.commit()
    json.dump({"sources": [{"id": "A", "family": "ACI 318", "edition": "318-19", "status": "superseded", "kind": "standard",
                            "path": "x.pdf"}],
               "ibc_adoption": {"IBC 2024": {"ACI 318": "318-19"}}}, open(os.path.join(lib, "sources.json"), "w"))
    return lib


class Library(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = RefLibrary(tiny_library(os.path.join(self.tmp.name, "lib")))

    def tearDown(self):
        self.tmp.cleanup()

    def test_bad_queries_do_not_raise(self):
        for args in ({"query": '"wall" "'}, {"query": 'ACI "318-19" 18.10'}, {"query": "(*)"}):
            self.assertNotIn("Traceback", grader_tools._client_tool("code_ref_search", args, self.lib))
        out = grader_tools._client_tool("code_ref_page", {"source": "A", "pdf_page": "12a"}, self.lib)
        self.assertTrue(out.startswith("error:"))
        self.assertTrue(grader_tools._client_tool("code_ref_page", {"source": "NOPE", "pdf_page": 1}, self.lib).startswith("error:"))

    def test_superseded_but_adopted_edition_is_found_and_labelled(self):
        hits = json.loads(grader_tools._client_tool("code_ref_search", {"query": "boundary element"}, self.lib))
        self.assertTrue(hits)
        self.assertEqual(hits[0]["adopted_by"], ["IBC 2024"])

    def test_threads_get_correct_rows(self):
        errors = []

        def work():
            for _ in range(200):
                try:
                    if len(self.lib.search("boundary element", current_only=False, limit=5)) != 5:
                        errors.append("count")
                except Exception as e:
                    errors.append(repr(e))
        ts = [threading.Thread(target=work) for _ in range(6)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(errors, [])


@mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key", "GOOGLE_API_KEY": "test-key"})
class Runs(unittest.TestCase):
    def test_grade_error_keeps_answer_and_resume_regrades_it(self):
        with tempfile.TemporaryDirectory() as d:
            task_dir = os.path.join(d, "t")
            key_task(task_dir)
            name = "zz_unit_" + str(os.getpid())
            out = os.path.join(run.ROOT, "runs", name)
            argv = ["run", "--models", "fake-model:2", "--tasks", task_dir, "--name", name, "--warmup", "0", "--judge", "claude-sonnet-5-5"]
            good = json.dumps({"items": [{"id": "1", "points": 2}, {"id": "2", "points": 1}]})
            calls = {"n": 0}

            def fake_call(model, content, **kw):
                if model == "fake-model":
                    return "my answer", {"stop_reason": "end_turn", "output_tokens": 10}
                calls["n"] += 1
                return ("garbage", {"stop_reason": "end_turn"}) if calls["n"] <= 4 else (good, {"stop_reason": "end_turn"})
            try:
                with mock.patch.object(api, "call", side_effect=fake_call), mock.patch("sys.argv", ["x"] + argv):
                    run.main()
                rows = [json.loads(l) for l in open(os.path.join(out, "results.jsonl"))]
                self.assertEqual(len(rows), 2)
                self.assertTrue(all(r.get("grade_error") and r["response"] == "my answer" for r in rows))
                model_calls = []

                def fake_call2(model, content, **kw):
                    if model == "fake-model":
                        model_calls.append(1)
                    return fake_call(model, content, **kw)
                with mock.patch.object(api, "call", side_effect=fake_call2), mock.patch("sys.argv", ["x"] + argv + ["--resume"]):
                    run.main()
                rows = [json.loads(l) for l in open(os.path.join(out, "results.jsonl"))]
                self.assertEqual(model_calls, [])  # no answer paid for twice
                self.assertTrue(all(r["passed"] and not r.get("grade_error") for r in rows))
            finally:
                import shutil
                shutil.rmtree(out, ignore_errors=True)


class Gemini(unittest.TestCase):
    def test_parts_from_claude_content(self):
        from harness import gemini
        content = [{"type": "text", "text": "(File loads.csv is in the sandbox; also shown below.)"},
                   {"type": "container_upload", "file_id": "f1"},
                   {"type": "text", "text": '<file name="loads.csv">\na,b\n1,2\n</file>'},
                   {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": "UERG"}},
                   {"type": "text", "text": "Prompt", "cache_control": {"type": "ephemeral"}}]
        b = gemini.body_for(content, system="S", code_execution=True, max_tokens=128000, effort="xhigh")
        parts = b["contents"][0]["parts"]
        self.assertIn("does not have this file name", parts[0]["text"])
        self.assertEqual(parts[2]["inlineData"]["mimeType"], "text/csv")
        self.assertEqual(base64_decode(parts[2]["inlineData"]["data"]), "a,b\n1,2")
        self.assertEqual(parts[3]["inlineData"]["mimeType"], "application/pdf")
        self.assertNotIn("cache_control", json.dumps(b))
        self.assertEqual(b["generationConfig"]["maxOutputTokens"], 65536)
        self.assertEqual(b["generationConfig"]["thinkingConfig"]["thinkingLevel"], "high")
        self.assertTrue(b["generationConfig"]["thinkingConfig"]["includeThoughts"])  # keeps a long think streaming
        self.assertEqual(b["tools"], [{"codeExecution": {}}])

    def test_stream(self):
        from harness import gemini
        ev = [{"candidates": [{"content": {"parts": [{"text": "plan", "thought": True}, {"text": "Let me compute. "}]}}]},
              {"candidates": [{"content": {"parts": [{"executableCode": {"code": "print(1+1)"}},
                                                     {"codeExecutionResult": {"output": "2"}}, {"text": "Answer 2"}]},
                               "finishReason": "STOP"}],
               "usageMetadata": {"promptTokenCount": 1000, "cachedContentTokenCount": 400, "candidatesTokenCount": 50,
                                 "thoughtsTokenCount": 200}}]
        text, u, trace = gemini.assemble([("data: " + json.dumps(e)).encode() for e in ev])
        self.assertEqual(text, "Let me compute. Answer 2")
        self.assertEqual((u["input_tokens"], u["cache_read_input_tokens"], u["output_tokens"], u["stop_reason"]),
                         (600, 400, 250, "end_turn"))
        self.assertEqual(len(trace), 1)
        with self.assertRaises(api.StreamCut):
            gemini.assemble([("data: " + json.dumps(ev[0])).encode()])

    def test_key_never_in_url(self):
        from harness import gemini
        with mock.patch.dict(os.environ, {"GOOGLE_API_KEY": "SECRET", "GOOGLE_CLOUD_PROJECT": "p1"}):
            url = gemini.endpoint("gemini-4-argon")
        self.assertNotIn("SECRET", url)
        self.assertEqual(url, "https://aiplatform.googleapis.com/v1/projects/p1/locations/global/publishers/google/models/"
                              "gemini-4-argon:streamGenerateContent?alt=sse")


def base64_decode(s):
    import base64
    return base64.b64decode(s).decode()


class GeminiNonStreamTest(unittest.TestCase):
    def test_whole_response_goes_through_assemble(self):
        from harness import gemini
        resp = {"candidates": [{"content": {"parts": [{"text": "thinking", "thought": True}, {"text": "answer"}]},
                                "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5}}
        text, u, trace = gemini.assemble([b"data: " + json.dumps(resp).encode()])
        self.assertEqual(text, "answer")
        self.assertEqual(u["stop_reason"], "end_turn")
        self.assertTrue(gemini.endpoint("gemini-x", stream=False).endswith(":generateContent"))

    def test_cut_stream_keeps_what_arrived(self):
        from harness import gemini, api
        ev = {"candidates": [{"content": {"parts": [{"text": "full answer"}]}}]}
        with self.assertRaises(api.StreamCut) as cm:
            gemini.assemble([b"data: " + json.dumps(ev).encode()])
        self.assertEqual(cm.exception.partial[0], "full answer")

    def test_every_try_only_ran_code_is_no_answer(self):
        from harness import gemini, api
        cut = api.StreamCut("stream ended without finishReason")
        cut.partial = ("", {"promptTokenCount": 10}, [{"tool": "code_execution", "input": "x=1"}])
        with mock.patch.dict(os.environ, {"GOOGLE_API_KEY": "k"}), \
             mock.patch.object(gemini.urllib.request, "urlopen", side_effect=cut), \
             mock.patch.object(api, "_wait"), mock.patch.object(api, "_charge"):
            text, u, trace = gemini.run("gemini-x", [{"type": "text", "text": "q"}])
        self.assertEqual((text, u["stop_reason"], len(trace)), ("", "code_loop_cut", 1))

    def test_code_loop_cut_is_not_retried(self):
        from harness import gemini, api
        cut = api.StreamCut("stream ended without finishReason")
        cut.partial = ("", {}, [{"tool": "code_execution", "input": "x"}] * 23)
        with mock.patch.dict(os.environ, {"GOOGLE_API_KEY": "k"}), \
             mock.patch.object(gemini.urllib.request, "urlopen", side_effect=cut) as op, \
             mock.patch.object(api, "_wait"), mock.patch.object(api, "_charge"):
            text, u, _ = gemini.run("gemini-x", [{"type": "text", "text": "q"}])
        self.assertEqual((op.call_count, u["stop_reason"]), (1, "code_loop_cut"))

    def test_trace_file_records_request_events_and_result(self):
        from harness import gemini
        ev = {"candidates": [{"content": {"parts": [{"executableCode": {"code": "print(1)"}},
                                                    {"codeExecutionResult": {"output": "1"}}, {"text": "done"}]},
                              "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 3}}
        resp = mock.MagicMock()
        resp.__enter__.return_value = [b"data: " + json.dumps(ev).encode()]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gemini, "TRACE_DIR", d), \
             mock.patch.dict(os.environ, {"GOOGLE_API_KEY": "secret-k"}), \
             mock.patch.object(gemini.urllib.request, "urlopen", return_value=resp), mock.patch.object(gemini.api, "_charge"):
            gemini.run("gemini-x", [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "QUJD"}},
                                     {"type": "text", "text": "q"}], tag="t1__gemini-x__trial1")
            raw = open(os.path.join(d, "t1__gemini-x__trial1.jsonl")).read()
        kinds = [json.loads(l)["kind"] for l in raw.splitlines()]
        self.assertEqual(kinds, ["request", "attempt", "event", "done"])
        self.assertIn("codeExecutionResult", raw)
        self.assertIn("<4 base64 chars>", raw)
        self.assertNotIn("secret-k", raw)

    def test_every_try_cut_returns_longest_answer_marked(self):
        from harness import gemini, api
        cut = api.StreamCut("stream ended without finishReason")
        cut.partial = ("answer", {"promptTokenCount": 10, "candidatesTokenCount": 5}, [])
        with mock.patch.dict(os.environ, {"GOOGLE_API_KEY": "k"}), \
             mock.patch.object(gemini.urllib.request, "urlopen", side_effect=cut), \
             mock.patch.object(api, "_wait"), mock.patch.object(api, "_charge"):
            text, u, _ = gemini.run("gemini-x", [{"type": "text", "text": "q"}])
        self.assertEqual((text, u["stop_reason"]), ("answer", "no_finish_reason"))

    def test_empty_cut_stream_says_what_arrived(self):
        from harness import gemini, api
        ev = {"candidates": [{"content": {"parts": [{"text": "plan", "thought": True}]}}]}
        with self.assertRaises(api.StreamCut) as cm:
            gemini.assemble([b"data: " + json.dumps(ev).encode()])
        self.assertIn("1 events", str(cm.exception))


if __name__ == "__main__":
    unittest.main()


class Providers(unittest.TestCase):
    """Claude (Anthropic Console) and Gemini (Google Cloud) are metered and budgeted separately."""

    def setUp(self):
        api.reset_meter()

    def tearDown(self):
        api.reset_meter()

    def test_provider_of_models(self):
        self.assertEqual(api.provider("claude-opus-5-5"), "anthropic")
        self.assertEqual(api.provider("gemini-4-argon"), "google")
        self.assertEqual(api.provider("mock-good"), "mock")

    def test_separate_meters_and_budgets(self):
        api.set_budget(1.0, "anthropic")
        api.set_budget(100.0, "google")
        api._charge("gemini-4-argon", {"input_tokens": 1_000_000})  # $2 on Google
        by = api.spent_by_provider()
        self.assertAlmostEqual(by["google"], 2.0)
        self.assertAlmostEqual(by["anthropic"], 0.0)
        api.check_budget("anthropic")  # Google spend does not touch the Claude budget
        api._charge("claude-opus-5-5", {"input_tokens": 300_000})  # $1.20 on Anthropic
        with self.assertRaises(api.BudgetExceeded):
            api.check_budget("anthropic")
        api.check_budget("google")  # Google still under its own budget
        with self.assertRaises(api.BudgetExceeded):
            api.check_budget({"google", "anthropic"})  # a Gemini trial graded by Opus needs both

    def test_flash_is_priced(self):
        self.assertGreater(api.cost_of("gemini-3.8-flash", {"input_tokens": 1_000_000}), 0)


class TwoGraders(unittest.TestCase):
    def test_primary_decides_secondary_kept_and_agreement(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            full = json.dumps({"items": [{"id": "1", "points": 2, "reason": "a"}, {"id": "2", "points": 1, "reason": "b"}]})
            part = json.dumps({"items": [{"id": "1", "points": 2, "reason": "a"}, {"id": "2", "points": 0, "reason": "c"}]})
            from harness import gemini
            with mock.patch.object(api, "call", return_value=(full, {"stop_reason": "end_turn"})), \
                 mock.patch.object(gemini, "run", return_value=(part, {"stop_reason": "end_turn"}, [])) as g:
                fields, _ = run.grade_multi(task, "answer", ["claude-opus-5-5", "gemini-4-argon"], False, None, "")
            self.assertEqual(g.call_count, 1)
            self.assertTrue(fields["passed"])
            self.assertEqual(fields["score"], 3.0)
            self.assertEqual(fields["grades"]["gemini-4-argon"]["score"], 2.0)
            rows = [dict(fields, task="t", model="m", trial=0)]
            agr = run.grader_agreement(rows, ["claude-opus-5-5", "gemini-4-argon"])["gemini-4-argon"]
            self.assertEqual(agr["items"], 2)
            self.assertEqual(agr["item_agreement"], 0.5)
            self.assertEqual(len(agr["disagreements"]), 1)
            self.assertEqual(agr["disagreements"][0]["item"], "2")

    def test_strict_consensus(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            full = json.dumps({"items": [{"id": "1", "points": 2}, {"id": "2", "points": 1}]})
            fail1 = json.dumps({"items": [{"id": "1", "points": 0}, {"id": "2", "points": 1}]})
            from harness import gemini
            with mock.patch.object(api, "call", return_value=(full, {"stop_reason": "end_turn"})), \
                 mock.patch.object(gemini, "run", return_value=(fail1, {"stop_reason": "end_turn"}, [])):
                fields, _ = run.grade_multi(task, "x", ["claude-opus-5-5", "gemini-4-argon"], False, None, "", "strict")
            self.assertFalse(fields["passed"])
            self.assertEqual(fields["score"], 1.0)

    def test_failed_secondary_is_retried_alone(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            full = json.dumps({"items": [{"id": "1", "points": 2}, {"id": "2", "points": 1}]})
            from harness import gemini
            with mock.patch.object(api, "call", return_value=(full, {"stop_reason": "end_turn"})) as c, \
                 mock.patch.object(gemini, "run", return_value=("no json", {"stop_reason": "end_turn"}, [])):
                fields, _ = run.grade_multi(task, "x", ["claude-opus-5-5", "gemini-4-argon"], False, None, "")
            self.assertTrue(fields["secondary_grade_error"])
            self.assertTrue(fields["passed"])  # the primary decides
            with mock.patch.object(api, "call", return_value=(full, {"stop_reason": "end_turn"})) as c2, \
                 mock.patch.object(gemini, "run", return_value=(full, {"stop_reason": "end_turn"}, [])):
                fields2, _ = run.grade_multi(task, "x", ["claude-opus-5-5", "gemini-4-argon"], False, None, "",
                                             prior=fields["grades"])
            self.assertEqual(c2.call_count, 0)  # the primary's grade is kept, not paid for again
            self.assertFalse(fields2["secondary_grade_error"])

    def test_failed_primary_is_a_grade_error(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            with mock.patch.object(api, "call", return_value=("no json", {"stop_reason": "end_turn"})):
                with self.assertRaises(run.GradeError):
                    run.grade_multi(task, "x", ["claude-opus-5-5"], False, None, "")


class Adjudication(unittest.TestCase):
    def test_expert_call_overrides_item_and_recomputes_pass(self):
        row = {"task": "t", "model": "m", "trial": 0, "passed": True, "score": 3.0, "pass_score": 3, "checks": [],
               "rubric": [{"id": "1", "points": 2.0, "max": 2, "required": True, "verdict": "pass"},
                          {"id": "2", "points": 1.0, "max": 1, "required": False, "verdict": "pass"}]}
        out = run.apply_adjudications([row], [{"task": "t", "model": "m", "trial": 1, "item": "2", "points": 0, "note": "wrong"}])
        self.assertFalse(out[0]["passed"])
        self.assertEqual(out[0]["score"], 2.0)
        self.assertTrue(row["passed"])  # the stored grader result is not changed


class Estimate(unittest.TestCase):
    def test_estimate_by_provider(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            a = mock.Mock(judge_tools=False, est_output=40000, est_output_low=12000)
            est = run.estimate_cost([task], {"claude-haiku-5-5": 2, "claude-sonnet-5-5": 1, "gemini-4-argon": 2},
                                    ["claude-opus-5-5", "gemini-4-argon"], a)
            self.assertGreater(est["high"]["anthropic"], est["low"]["anthropic"])
            self.assertGreater(est["high"]["google"], 0)
            self.assertIn("claude-opus-5-5", est["by_model"])


class ReviewFixes(unittest.TestCase):
    def test_verdict_and_points_parsing(self):
        self.assertEqual(run._verdict(" PASS "), "pass")
        self.assertEqual(run._verdict("Fail"), "fail")
        self.assertEqual(run._points("2/2", 2), 2.0)
        self.assertEqual(run._points(5, 2), 2.0)
        with self.assertRaises(run.GradeError):
            run._points("full marks", 2)
        with self.assertRaises(run.GradeError):
            run._points(None, 2)

    def test_primary_failure_keeps_secondary_grade(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            full = json.dumps({"items": [{"id": "1", "points": 2}, {"id": "2", "points": 1}]})
            from harness import gemini
            with mock.patch.object(api, "call", return_value=("no json", {"stop_reason": "end_turn"})), \
                 mock.patch.object(gemini, "run", return_value=(full, {"stop_reason": "end_turn"}, [])):
                with self.assertRaises(run.GradeError) as cm:
                    run.grade_multi(task, "x", ["claude-opus-5-5", "gemini-4-argon"], False, None, "")
            self.assertIn("gemini-4-argon", cm.exception.grades)
            self.assertFalse(cm.exception.grades["gemini-4-argon"].get("error"))

    def test_legacy_row_primary_not_paid_again(self):
        with tempfile.TemporaryDirectory() as d:
            task = key_task(d)
            row = {"task": "t", "model": "m", "trial": 0, "passed": True, "score": 3.0,
                   "rubric": [{"id": "1", "points": 2.0, "max": 2, "required": True, "verdict": "pass"}]}
            prior = run.legacy_grades(row, "claude-opus-5-5")
            full = json.dumps({"items": [{"id": "1", "points": 2}, {"id": "2", "points": 1}]})
            from harness import gemini
            with mock.patch.object(api, "call") as c, \
                 mock.patch.object(gemini, "run", return_value=(full, {"stop_reason": "end_turn"}, [])) as g:
                fields, _ = run.grade_multi(task, "x", ["claude-opus-5-5", "gemini-4-argon"], False, None, "", prior=prior)
            self.assertEqual(c.call_count, 0)
            self.assertEqual(g.call_count, 1)
            self.assertTrue(fields["passed"])

    def test_no_answer_counts_as_fail_for_second_grader(self):
        rows = [{"task": "t", "model": "m", "trial": 0, "no_answer": "cut off", "passed": False, "score": None},
                {"task": "t", "model": "m", "trial": 1, "passed": True, "score": 1.0,
                 "grades": {"a": {"passed": True, "score": 1.0, "rubric": []}, "b": {"passed": True, "score": 1.0, "rubric": []}}}]
        v = run._view(rows, "b")
        self.assertEqual(run.summarise(v)[("t", "m")], {"n": 2, "c": 1})

    def test_unfilled_adjudication_is_ignored(self):
        row = {"task": "t", "model": "m", "trial": 0, "passed": True, "score": 2.0, "pass_score": 2, "checks": [],
               "rubric": [{"id": "1", "points": 2.0, "max": 2, "required": False, "verdict": "pass"}]}
        adj = [{"task": "t", "model": "m", "trial": 1, "item": "1", "points": None, "verdict": None, "note": ""}]
        self.assertTrue(run.apply_adjudications([row], adj)[0]["passed"])
        self.assertEqual(run.unmatched_adjudications([row], [{"task": "t", "model": "m", "trial": 1, "item": "9", "points": 1}])[0]["item"], "9")

    def test_compressed_pdf_page_count(self):
        import zlib
        body = b"<< /Type /Pages /Kids [] /Count 40 >>"
        stream = zlib.compress(body)
        pdf = b"%PDF-1.5\n1 0 obj\n<< /Type /ObjStm /Filter /FlateDecode >>\nstream\n" + stream + b"\nendstream\nendobj\n"
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(pdf)
        try:
            self.assertEqual(run._pdf_pages(f.name), 40)
        finally:
            os.unlink(f.name)

    def test_results_last_line_wins(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "results.jsonl")
            with open(p, "w") as f:
                f.write(json.dumps({"task": "t", "model": "m", "trial": 0, "passed": False}) + "\n")
                f.write(json.dumps({"task": "t", "model": "m", "trial": 0, "passed": True}) + "\n")
            rows = run.read_results(p)
            self.assertEqual(len(rows), 1)
            self.assertTrue(rows[0]["passed"])

    def test_resume_meter_starts_from_earlier_spend(self):
        api.reset_meter()
        api.set_budget(1.0, "anthropic")
        api.add_spend("anthropic", 1.5)
        with self.assertRaises(api.BudgetExceeded):
            api.check_budget("anthropic")
        api.reset_meter()


def test_check_accepts_listed_alternative():
    from harness.run import check_one
    c = {"field": "x", "type": "number", "expected": 14.26, "tol_abs": 0.25, "also": [{"expected": 19.0, "tol_abs": 0.3}]}
    assert check_one(c, {"x": 14.3})[0]
    assert check_one(c, {"x": 19.1})[0]
    assert not check_one(c, {"x": 17.0})[0]
    ch = {"field": "a", "type": "choice", "expected": "revise and resubmit", "also": [{"expected": "rejected"}]}
    assert check_one(ch, {"a": "Rejected"})[0]
    assert not check_one(ch, {"a": "approve"})[0]


def test_bool_check_fails_a_non_answer():
    from harness.run import check_one
    c = {"field": "adequate", "type": "bool", "expected": False}
    for got in (1.0, 0, "inadequate", "", None):
        assert not check_one(c, {"adequate": got})[0], got
    for got in (False, "false", " No "):
        assert check_one(c, {"adequate": got})[0], got


def test_item_ids_written_as_the_grader_may_write_them():
    from harness.run import _item_id
    assert [_item_id(x) for x in ["1", 1, "item 1", "Item 5a", "#3", "1.", "item_2"]] == ["1", "1", "1", "5a", "3", "1", "2"]


class LocalSandboxTest(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"EEH_UNSAFE_SANDBOX": "1", "ANTHROPIC_API_KEY": "sk-secret"})
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_workspace_runs_code_with_files_by_name_and_no_keys(self):
        from harness import sandbox
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "Pier Forces.csv")
            open(p, "w").write("a,b\n1,2\n")
            logged = []
            with sandbox.Workspace([p], log=logged.append) as ws:
                r = ws.run("import os\nprint(open('Pier Forces.csv').read().split()[0])\nprint(sorted(k for k in os.environ if 'KEY' in k))")
                self.assertIn("a,b", r)
                self.assertIn("[]", r)
                self.assertIn("exit code 0", r)
                self.assertIn("timeout", ws.run("import time; time.sleep(5)", timeout=1))
                self.assertIsNone(ws.tool("other_tool", {}))
            self.assertEqual(logged[0]["kind"], "workspace")
            self.assertEqual([x["kind"] for x in logged[1:]], ["tool", "tool"])

    def test_refuses_without_isolation(self):
        from harness import sandbox
        with mock.patch.dict(os.environ, {"EEH_UNSAFE_SANDBOX": ""}), mock.patch.object(sandbox.sys, "platform", "linux"):
            with self.assertRaises(RuntimeError):
                sandbox.Workspace([])

    def test_gemini_function_calling_loop(self):
        from harness import gemini
        call = {"candidates": [{"content": {"role": "model", "parts": [
            {"text": "plan", "thought": True, "thoughtSignature": "sig"},
            {"functionCall": {"id": "c1", "name": "run_python", "args": {"code": "print(2)"}}}]}}],
            "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 3}}
        final = {"candidates": [{"content": {"role": "model", "parts": [{"text": "Answer 2"}]}, "finishReason": "STOP"}],
                 "usageMetadata": {"promptTokenCount": 20, "candidatesTokenCount": 4}}
        sent = []

        def post(model, body, log=None):
            sent.append(json.loads(json.dumps(body)))
            return [call, final][len(sent) - 1]
        with mock.patch.object(gemini, "_post", side_effect=post), mock.patch.object(gemini.api, "_charge"):
            text, u, trace = gemini.run_tools("gemini-x", [{"type": "text", "text": "q"}],
                                              lambda n, a: "exit code 0\n2" if n == "run_python" else None)
        self.assertEqual((text, u["stop_reason"], len(trace)), ("Answer 2", "end_turn", 1))
        second = sent[1]["contents"]
        self.assertEqual(second[1]["parts"][0]["thoughtSignature"], "sig")  # model turn returned unchanged
        fr = second[2]["parts"][0]["functionResponse"]
        self.assertEqual((fr["id"], fr["response"]["output"]), ("c1", "exit code 0\n2"))
        self.assertEqual(sent[0]["tools"][0]["functionDeclarations"][0]["name"], "run_python")
        self.assertEqual((u["input_tokens"], u["output_tokens"]), (30, 7))

    def test_gemini_loop_stops_at_max_turns(self):
        from harness import gemini
        call = {"candidates": [{"content": {"role": "model", "parts": [
            {"functionCall": {"name": "run_python", "args": {"code": "x"}}}]}}]}
        with mock.patch.object(gemini, "_post", return_value=call), mock.patch.object(gemini.api, "_charge"):
            text, u, trace = gemini.run_tools("gemini-x", [{"type": "text", "text": "q"}], lambda n, a: "ok", max_turns=3)
        self.assertEqual((text, u["stop_reason"], len(trace)), ("", "max_turns", 4))

    def test_claude_loop_uses_local_executor(self):
        from harness import grader_tools, sandbox
        replies = [{"content": [{"type": "tool_use", "id": "t1", "name": "run_python", "input": {"code": "print(1)"}}],
                    "stop_reason": "tool_use", "usage": {}},
                   {"content": [{"type": "text", "text": "done"}], "stop_reason": "end_turn", "usage": {}}]
        bodies = []

        def create(body):
            bodies.append(json.loads(json.dumps(body)))
            return replies[len(bodies) - 1]
        with mock.patch.object(grader_tools.api, "create", side_effect=create):
            text, u, trace = grader_tools.run_equipped("claude-x", [{"type": "text", "text": "q"}], None,
                                                       tools=[sandbox.CLAUDE_TOOL], executor=lambda n, a: "exit code 0\n1")
        self.assertEqual(text, "done")
        self.assertEqual(bodies[1]["messages"][2]["content"][0]["content"], "exit code 0\n1")

    def test_local_content_has_no_container_upload(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "t.csv"), "w").write("a\n1\n")
            task = {"dir": d, "files": ["t.csv"], "code_execution": True, "prompt_text": "q"}
            with mock.patch.object(api, "upload_file", side_effect=AssertionError("uploaded")):
                c = run.build_content(task, False, False, local=True)
            self.assertFalse(any(b.get("type") == "container_upload" for b in c))
            self.assertIn("working folder", c[0]["text"])


class LibraryToolsTest(unittest.TestCase):
    def test_gemini_gets_library_declarations_and_results(self):
        from harness import gemini, grader_tools
        libtools = [t for t in grader_tools.CLIENT_TOOLS if t["name"] != "code_ref_page_image"]
        call = {"candidates": [{"content": {"role": "model", "parts": [
            {"functionCall": {"name": "code_ref_search", "args": {"query": "18.10.2.4"}}}]}}]}
        final = {"candidates": [{"content": {"role": "model", "parts": [{"text": "done"}]}, "finishReason": "STOP"}]}
        sent = []

        def post(model, body, log=None):
            sent.append(json.loads(json.dumps(body)))
            return [call, final][len(sent) - 1]
        seen = []
        with mock.patch.object(gemini, "_post", side_effect=post), mock.patch.object(gemini.api, "_charge"):
            text, u, trace = gemini.run_tools("gemini-x", [{"type": "text", "text": "q"}],
                                              lambda n, a: seen.append((n, a)) or "hits", extra_tools=libtools)
        names = [d["name"] for d in sent[0]["tools"][0]["functionDeclarations"]]
        self.assertEqual(names, ["run_python", "code_ref_editions", "code_ref_search", "code_ref_page"])
        self.assertNotIn("parameters", sent[0]["tools"][0]["functionDeclarations"][1])  # no-argument tool
        self.assertEqual(seen, [("code_ref_search", {"query": "18.10.2.4"})])
        self.assertEqual((text, trace[0]["tool"]), ("done", "code_ref_search"))


class TeamReview(unittest.TestCase):
    """--team: who is asked what, which agent's text is graded, and what the channel keeps."""

    def task(self):
        return {"id": "t", "prompt_text": "Review the skybridge bearing."}

    def content(self, mock_block=True):
        c = [{"type": "text", "text": "FILE drawings"},
             {"type": "text", "text": "Review the skybridge bearing.\n\nAfter your working, end your reply with a fenced "
                                      "```json block containing exactly these keys:\n{\n  \"verdict\": str\n}"}]
        return c + ([{"type": "text", "text": "<mock_answer>{}</mock_answer>"}] if mock_block else [])

    def scripted(self, plan):
        seen = []

        def solve(cx, sfx):
            seen.append((sfx, cx))
            role = cx[-1]["text"] if "your_role" in cx[-1]["text"] else cx[-2]["text"]
            if "code-basis engineer on a structural review team" in role:
                return "IBC 2021 as adopted by Utah; ACI 318-19; ASCE 7-16. (S-001 p.1)", {"input_tokens": 10}, [], ""
            if "You lead" in role:
                return plan, {"input_tokens": 10}, [], ""
            if "These questions were addressed to you" in role:
                return "Uplift 12 kips; my earlier finding stands.", {"input_tokens": 5}, [], ""
            if "You are the bearing agent" in role:
                return "FINDINGS: seat width short.\nASK @anchor: what uplift do you carry?", {"input_tokens": 10}, [], ""
            if "You are the anchor agent" in role:
                return "FINDINGS: anchors fine.\nASK @nobody: ignored", {"input_tokens": 10}, [], ""
            if "checking engineer" in role:
                return "Final.\n```json\n{\"verdict\": \"revise\"}\n```", {"input_tokens": 20, "stop_reason": "end_turn"}, [], ""
            raise AssertionError(role)
        return solve, seen

    def test_full_review_routes_questions_and_grades_the_checker(self):
        from harness import team
        plan = ('```json\n{"agents": [{"id": "bearing", "member": "sliding bearing", "scope": "seat width"},'
                ' {"id": "Anchor", "member": "anchor rods", "scope": "uplift"}], "cross_checks": ["uplift path"]}\n```')
        solve, seen = self.scripted(plan)
        final, usage, trace, note, channel, agents = team.run_team(self.task(), self.content(False), solve)
        self.assertIn('"verdict": "revise"', final)
        self.assertEqual([x["id"] for x in agents], ["bearing", "anchor"])  # ids made lower case
        self.assertEqual([m["kind"] for m in channel], ["basis", "plan", "findings", "findings", "answer", "final"])
        answer = channel[4]
        self.assertEqual((answer["from"], answer["to"]), ("anchor", ["bearing"]))  # @nobody is not on the team
        self.assertEqual(usage["input_tokens"], 10 + 10 + 10 + 10 + 5 + 20)
        self.assertEqual(usage["stop_reason"], "end_turn")
        # only the checker sees the answer format; the files carry the one cache point every agent shares
        for sfx, cx in seen:
            fmt = any("fenced ```json block containing exactly these keys" in b.get("text", "") for b in cx)
            self.assertEqual(fmt, sfx == "team-checker", sfx)
            self.assertEqual(cx[0].get("cache_control"), api.CACHE_1H)
        self.assertIn("ASK @anchor", next(cx for s, cx in seen if s == "team-checker")[2]["text"])  # the whole channel
        # one agent asked, nothing sent back: 6 calls of at most 3 + 2 + (1 + 1) * 3 + 1 = 12
        self.assertEqual((len(seen), team.call_count(2, 1, 1)), (6, 12))

    def test_checker_sends_a_part_back_and_its_owner_revises_it(self):
        from harness import team
        plan = '```json\n{"agents": [{"id": "bearing", "member": "sliding bearing"}, {"id": "anchor", "member": "anchors"}]}\n```'
        checks = []

        def solve(cx, sfx):
            role = cx[-1]["text"]
            if "code-basis engineer on a structural review team" in role:
                return "ACI 318-19.", {}, [], ""
            if "You lead" in role:
                return plan, {}, [], ""
            if "sent your part back" in role:
                self.assertIn("seat width uses the wrong displacement", role)
                self.assertIn("Your part: sliding bearing.", role)
                return "REVISED: seat width 412 mm required, 300 mm given: not OK.", {}, [], ""
            if "checking engineer" in role:
                checks.append(next(b["text"] for b in cx if b["text"].startswith("<channel>")))
                if len(checks) == 1:
                    return ("REVISE @bearing: seat width uses the wrong displacement, recheck with delta_M\n"
                            "REVISE @ghost: not on the team"), {}, [], ""
                return "Final.\n```json\n{\"verdict\": \"revise\"}\n```", {}, [], ""
            if "You are the bearing agent" in role or "You are the anchor agent" in role:
                return "FINDINGS: fine.", {}, [], ""
            raise AssertionError(role)
        final, usage, trace, note, channel, agents = team.run_team(
            {"id": "t", "prompt_text": "Review it."}, [{"type": "text", "text": "Review it."}], solve, revisions=1)
        kinds = [(m["from"], m["kind"]) for m in channel]
        self.assertEqual(kinds[-3:], [("checker", "review"), ("bearing", "revision"), ("checker", "final")])
        self.assertEqual(channel[-3]["to"], ["bearing"])  # @ghost is not on the team
        self.assertIn("· revision · from @bearing", checks[1])  # the checker reads the revision before answering
        self.assertIn('"verdict": "revise"', final)
        self.assertIn("1 part(s) sent back", note)

    def test_unreadable_plan_falls_back_to_one_reviewer(self):
        from harness import team
        solve, seen = self.scripted("I will split it by member.")

        def solve2(cx, sfx):
            role = cx[-1]["text"]
            if "You are the reviewer agent" in role:
                return "FINDINGS: all members.", {}, [], ""
            return solve(cx, sfx)
        final, usage, trace, note, channel, agents = team.run_team(self.task(), self.content(False), solve2)
        self.assertEqual([x["id"] for x in agents], ["reviewer"])
        self.assertEqual(channel[-1]["kind"], "final")

    def test_plan_is_capped_and_ids_are_unique(self):
        from harness import team
        plan = '{"agents": [' + ",".join('{"id": "wall", "member": "w%d"}' % i for i in range(6)) + "]}"
        agents, _ = team._parse_plan(plan, 4)
        self.assertEqual([x["id"] for x in agents], ["wall", "wall-2", "wall-2-2", "wall-2-2-2"])

    def test_channel_page_escapes_posts(self):
        from harness import team
        page = team.render_html([{"n": 1, "round": 1, "from": "bearing", "to": [], "kind": "findings",
                                  "text": "<script>x</script>\nASK @anchor: uplift?"}], "t")
        self.assertNotIn("<script>x", page)
        self.assertIn('class="ask"', page)
        self.assertIn("prefers-color-scheme: dark", page)

    def test_mock_team_run_end_to_end(self):
        tmp = tempfile.mkdtemp()
        tdir = os.path.join(tmp, "tasks", "t1")
        os.makedirs(tdir)
        open(os.path.join(tdir, "prompt.md"), "w").write("Review the beam.")
        json.dump({"id": "t1", "checks": [{"field": "ok", "type": "bool", "expected": True}], "answer_format": {"ok": "true or false"},
                   "mock_answer": {"ok": True}}, open(os.path.join(tdir, "task.json"), "w"))
        argv = ["run", "run", "--models", "mock-good", "mock-bad", "--k", "1", "--team", "--name", "tm",
                "--tasks", os.path.join(tmp, "tasks", "*")]
        with mock.patch.object(run, "ROOT", tmp), mock.patch("sys.argv", argv), \
                mock.patch("sys.stdout", new=io.StringIO()):
            run.main()
        rows = run.read_results(os.path.join(tmp, "runs", "tm", "results.jsonl"))
        by = {r["model"]: r for r in rows}
        self.assertTrue(by["mock-good"]["passed"])
        self.assertFalse(by["mock-bad"]["passed"])
        self.assertTrue(os.path.exists(os.path.join(tmp, "runs", "tm", by["mock-good"]["team"]["channel"])))
        meta = json.load(open(os.path.join(tmp, "runs", "tm", "meta.json")))
        self.assertEqual(meta["team"], {"agents": 4, "rounds": 1, "revisions": 1})


class TeamLibrary(unittest.TestCase):
    """--team-library code-basis: one agent holds the code library, and what it says about the code is checked."""

    def test_lookups_keep_what_was_shown_and_stop_at_the_budget(self):
        with tempfile.TemporaryDirectory() as d:
            look = grader_tools.Lookups(RefLibrary(tiny_library(os.path.join(d, "lib"))), budget=4)
            look("code_ref_editions", {})
            hits = json.loads(look("code_ref_search", {"query": "18.10.7"}))
            self.assertIn("page 7", look("code_ref_page", {"source": "A", "pdf_page": hits[0]["pdf_page"]}))
            self.assertTrue(look("code_ref_page", {"source": "A", "pdf_page": 99}).startswith("error:"))
            over = look("code_ref_page", {"source": "A", "pdf_page": 8})
            self.assertIn("look-up budget reached (4 in one post)", over)
            seen = look.seen()
            self.assertEqual((seen["calls"], seen["searches"]), (5, 1))
            self.assertEqual([(p["source"], p["page"], p["how"]) for p in seen["pages"]],
                             [("editions", None, "editions"), ("A", 7, "search"), ("A", 7, "page")])

    def test_a_stamp_stands_only_for_a_page_opened_in_the_same_post(self):
        from harness import team
        seen = {"calls": 5, "searches": 1, "pages": [
            {"source": "editions", "page": None, "how": "editions"}, {"source": "asce7-22", "page": 412, "how": "page"},
            {"source": "asce7-22", "page": 120, "how": "page"}, {"source": "asce7-22", "page": 121, "how": "search"}]}
        post = ("ASCE 7-22 governs [LOOKED-UP: editions]. 12.12.3 uses the MCE displacement [LOOKED-UP: asce7-22 p.412]. "
                "Same clause [looked up: ASCE 7-22, page 412]. No such factor [LOOKED-UP: asce7-22 p.99]. "
                "Drift limit [LOOKED-UP: asce7-22 pp. 120-121]. Amended locally [LOOKED-UP: the Utah amendments]. "
                "Cd is 5 [FROM-MEMORY]. No keeper rule [NOT-FOUND].")
        text, rep = team.check_stamps(post, seen, 16)
        self.assertEqual(rep["looked_up"], ["editions", "asce7-22 p.412", "ASCE 7-22, page 412"])
        self.assertEqual(rep["unconfirmed"], ["asce7-22 p.99", "asce7-22 pp. 120-121", "the Utah amendments"])
        self.assertEqual(team.check_stamps("x [LOOKED-UP: asce7-22 p.412-11]", seen)[1]["looked_up"], ["asce7-22 p.412-11"])
        self.assertEqual((rep["from_memory"], rep["not_found"], rep["unstamped"]), (1, 1, False))
        self.assertIn("[UNCONFIRMED: asce7-22 p.99: not opened in this post]", text)
        self.assertIn("[UNCONFIRMED: asce7-22 pp. 120-121: seen only as a search excerpt, the page was not opened]", text)
        self.assertIn("[UNCONFIRMED: the Utah amendments: it names no page]", text)
        self.assertTrue(text.endswith("[harness] Stamp check: 3 LOOKED-UP confirmed against the pages opened in this post; "
                                      "3 could not be confirmed and are marked UNCONFIRMED; 1 FROM-MEMORY; 1 NOT-FOUND. "
                                      "Look-ups used: 5 of 16."))

    def test_a_post_without_look_ups_cannot_claim_the_code(self):
        from harness import team
        text, rep = team.check_stamps("I recall no 1.5 factor in the separation clause.", None, 16)
        self.assertTrue(rep["unstamped"])
        self.assertIn("no stamps, so every statement about the code in this post counts as from memory", text)
        text, rep = team.check_stamps("Nothing on keepers [NOT-FOUND]. ELF allowed [LOOKED-UP: editions].",
                                      {"calls": 0, "searches": 0, "pages": []}, 16)
        self.assertEqual((rep["not_found"], rep["looked_up"], len(rep["unconfirmed"])), (0, [], 2))
        self.assertIn("no search was made in this post", text)
        self.assertIn("the editions table was not read in this post", text)

    def scripted(self, roles):
        def solve(cx, sfx):
            role = cx[-1]["text"]
            roles.append((sfx, role))
            if "code-basis engineer on a structural review team" in role:
                return ("IBC 2024 adopts ASCE 7-22 [LOOKED-UP: editions]. The bearing follows 12.12.3 [FROM-MEMORY].",
                        {"library_seen": {"calls": 1, "searches": 0, "pages": [{"source": "editions", "page": None, "how": "editions"}]}}, [], "")
            if "You lead" in role:
                return '{"agents": [{"id": "bearing", "member": "bearing"}, {"id": "demand", "member": "seismic demand"}]}', {}, [], ""
            if sfx == "team-code-basis":
                self.assertIn("DISPUTE: open 12.12.3: is the MCE displacement required?", role)
                return ("12.12.3 requires the MCE displacement [LOOKED-UP: asce7-22 p.412].",
                        {"library_seen": {"calls": 2, "searches": 1, "pages": [{"source": "asce7-22", "page": 412, "how": "page"}]}}, [], "")
            if "These questions were addressed to you" in role:
                return "5.32 in. against 5.0 in. of travel stands.\nDISPUTE @code-basis: open 12.12.3: is the MCE displacement required?", {}, [], ""
            if "You are the bearing agent" in role:
                return "FINDINGS: travel 5.0 in.\nASK @demand: what is the MCE movement?", {}, [], ""
            if "You are the demand agent" in role:
                return "FINDINGS: 3.66 in. at design level.", {}, [], ""
            if "checking engineer" in role:
                return "Final.\n```json\n{}\n```", {}, [], ""
            raise AssertionError(role)
        return solve

    def test_a_dispute_left_open_after_the_rounds_gets_a_look_up_post(self):
        from harness import team
        roles = []
        final, usage, trace, note, channel, agents = team.run_team(
            {"id": "t", "prompt_text": "Review it."}, [{"type": "text", "text": "Review it."}], self.scripted(roles),
            basis_lookups=16)
        self.assertEqual([(m["from"], m["kind"]) for m in channel],
                         [("code-basis", "basis"), ("lead", "plan"), ("bearing", "findings"), ("demand", "findings"),
                          ("demand", "answer"), ("code-basis", "answer"), ("checker", "final")])
        self.assertEqual(channel[4]["to"], ["bearing"])
        self.assertEqual((channel[5]["to"], channel[5]["round"]), (["demand"], 3))  # asked in round 2, answered after it
        self.assertEqual(channel[5]["stamps"]["looked_up"], ["asce7-22 p.412"])
        self.assertIn("1 LOOKED-UP confirmed", channel[5]["text"])
        self.assertEqual(team.stamp_totals(channel), {"posts": 2, "looked_up": 2, "unconfirmed": 0, "from_memory": 1,
                                                      "not_found": 0, "unstamped_posts": 0, "lookups": 3})
        self.assertIn("code library on the code basis only", note)
        by = {}
        for sfx, role in roles:
            by.setdefault(sfx, []).append(role)
        for role in by["team-code-basis"]:  # the holder is told to stamp, and how many look-ups it has
            self.assertIn("You have 16 look-ups", role)
            self.assertNotIn("DISPUTE @code-basis:", role)
        for sfx in ("team-bearing", "team-demand"):  # the others are told what a stamp means and not to give way
            self.assertTrue(all("Do not withdraw or weaken a finding because of a statement that is not LOOKED-UP" in r
                                and "DISPUTE @code-basis:" in r for r in by[sfx]), sfx)
        self.assertIn("REVISE @code-basis: the clause to open", by["team-checker"][0])
        self.assertNotIn("stamp", by["team-lead"][0])
        self.assertEqual((len(roles), team.call_count(2, 1, 1, basis_library=True)), (7, 13))

    def test_without_the_option_no_agent_hears_of_stamps_and_nothing_is_checked(self):
        from harness import team
        roles = []
        solve = self.scripted(roles)
        final, usage, trace, note, channel, agents = team.run_team(
            {"id": "t", "prompt_text": "Review it."}, [{"type": "text", "text": "Review it."}],
            lambda cx, sfx: ("I recall no factor.", {}, [], "") if sfx == "team-code-basis" and "addressed to you" in cx[-1]["text"]
            else solve(cx, sfx))
        self.assertFalse(any("LOOKED-UP" in role for _, role in roles))
        self.assertFalse(any("stamps" in m for m in channel))
        self.assertNotIn("[harness]", channel[0]["text"])
        # a DISPUTE line is then only text: it is not routed, and nothing is added after the rounds
        self.assertEqual([(m["from"], m["kind"], m["to"]) for m in channel][4:],
                         [("demand", "answer", ["bearing"]), ("checker", "final", [])])

    def test_page_marks_stamps_and_disputes(self):
        from harness import team
        page = team.render_html([{"n": 1, "round": 1, "from": "code-basis", "to": [], "kind": "answer",
                                  "text": "A [LOOKED-UP: a p.3] B [FROM-MEMORY] C [UNCONFIRMED: a p.9: not opened in this post]"
                                          "\nDISPUTE @code-basis: open it"}], "t")
        self.assertEqual((page.count('class="st read"'), page.count('class="st recall"'), page.count('class="ask"')), (1, 2, 1))

    @mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key"})
    def test_run_gives_the_library_to_the_code_basis_agent_only(self):
        tmp = tempfile.mkdtemp()
        key_task(os.path.join(tmp, "tasks", "t"))
        lib = tiny_library(os.path.join(tmp, "lib"))
        equipped, plain, over = [], [], []

        def fake_equipped(model, content, lib, executor=None, tools=None, **kw):
            equipped.append([t["name"] for t in tools])
            if "These questions were addressed to you" in content[-1]["text"]:
                executor("code_ref_page", {"source": "A", "pdf_page": 40})
                return "18.10.40 applies [LOOKED-UP: A p.40].", {"stop_reason": "end_turn"}, [{"tool": "code_ref_page", "input": {}}]
            executor("code_ref_editions", {})
            executor("code_ref_page", {"source": "A", "pdf_page": 3})
            over.append(executor("code_ref_page", {"source": "A", "pdf_page": 40}))  # the third of two look-ups
            return ("ACI 318-19 governs [LOOKED-UP: editions]. 18.10.3 [LOOKED-UP: A p.3]. 18.10.40 [LOOKED-UP: A p.40].",
                    {"stop_reason": "end_turn"}, [{"tool": "code_ref_page", "input": {}}] * 3)

        def fake_call(model, content, **kw):
            if model != "fake-model":
                return json.dumps({"items": [{"id": "1", "points": 2}, {"id": "2", "points": 1}]}), {"stop_reason": "end_turn"}
            role = content[-1]["text"]
            plain.append(role)
            if "You lead" in role:
                return '{"agents": [{"id": "bearing", "member": "bearing"}]}', {}
            if "You are the bearing agent" in role:
                return "FINDINGS: short.\nDISPUTE @code-basis: open 18.10.40: does it apply?", {}
            return "Final answer.", {"stop_reason": "end_turn"}
        argv = ["run", "run", "--models", "fake-model:1", "--tasks", os.path.join(tmp, "tasks", "t"), "--name", "tl",
                "--warmup", "0", "--judge", "claude-sonnet-5-5", "--yes", "--team", "--team-library", "code-basis"]
        with mock.patch.object(run, "ROOT", tmp), mock.patch("sys.stdout", new=io.StringIO()), \
                mock.patch.object(api, "call", side_effect=fake_call), \
                mock.patch.object(grader_tools, "run_equipped", side_effect=fake_equipped):
            with mock.patch("sys.argv", argv), self.assertRaises(SystemExit) as stop:
                run.main()  # without --model-library and a library the option has nothing to give
            self.assertIn("add --team, --model-library and --ref-lib", str(stop.exception))
            with mock.patch("sys.argv", argv + ["--model-library", "--ref-lib", lib, "--team-lookups", "2"]):
                run.main()
        self.assertEqual(len(equipped), 2)  # the code basis's two posts; the lead, the member and the checker have no tools
        self.assertTrue(all("code_ref_page" in names for names in equipped))
        self.assertEqual(len(plain), 3)
        self.assertIn("look-up budget reached (2 in one post)", over[0])
        row = run.read_results(os.path.join(tmp, "runs", "tl", "results.jsonl"))[0]
        self.assertTrue(row["passed"])
        self.assertEqual(row["team"]["disputes"], 1)
        self.assertEqual(row["team"]["stamps"], {"posts": 2, "looked_up": 3, "unconfirmed": 1, "from_memory": 0,
                                                 "not_found": 0, "unstamped_posts": 0, "lookups": 4})
        meta = json.load(open(os.path.join(tmp, "runs", "tl", "meta.json")))
        self.assertEqual(meta["team"], {"agents": 4, "rounds": 1, "revisions": 1, "library": "code-basis", "lookups": 2})
        channel = json.load(open(os.path.join(tmp, "runs", "tl", "channels", "t__fake-model__trial1.json")))["channel"]
        self.assertIn("[UNCONFIRMED: A p.40: not opened in this post]", channel[0]["text"])
        self.assertEqual(channel[0]["stamps"]["budget"], 2)
        report = open(os.path.join(tmp, "runs", "tl", "report.md")).read()
        self.assertIn("code library held by the code-basis agent only (2 look-ups a post, its stamps checked)", report)

    @mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key", "EEH_UNSAFE_SANDBOX": "1"})
    def test_in_the_shared_sandbox_the_other_agents_get_python_but_not_the_library(self):
        tmp = tempfile.mkdtemp()
        task = key_task(os.path.join(tmp, "tasks", "t"))
        json.dump({k: v for k, v in task.items() if k not in ("dir", "prompt_text")} | {"code_execution": True},
                  open(os.path.join(tmp, "tasks", "t", "task.json"), "w"))
        lib = tiny_library(os.path.join(tmp, "lib"))
        bodies = []

        def create(body):
            bodies.append(json.loads(json.dumps(body)))
            first = body["messages"][0]["content"]
            role = next(b["text"] for b in reversed(first) if "<your_role>" in b.get("text", ""))
            done = {"stop_reason": "end_turn", "usage": {}}
            if "code-basis engineer on a structural review team" in role:
                if len(body["messages"]) == 1:  # it opens the adoption table and one page, then writes
                    return {"stop_reason": "tool_use", "usage": {}, "content": [
                        {"type": "tool_use", "id": "a", "name": "code_ref_editions", "input": {}},
                        {"type": "tool_use", "id": "b", "name": "code_ref_page", "input": {"source": "A", "pdf_page": 3}}]}
                self.assertIn("page 3", body["messages"][2]["content"][1]["content"])
                return dict(done, content=[{"type": "text", "text": "ACI 318-19 [LOOKED-UP: editions]. 18.10.3 "
                                            "[LOOKED-UP: A p.3]. 18.10.9 [LOOKED-UP: A p.9]."}])
            if "You lead" in role:
                return dict(done, content=[{"type": "text", "text": '{"agents": [{"id": "wall", "member": "wall"}]}'}])
            return dict(done, content=[{"type": "text", "text": "FINDINGS: fine." if "wall agent" in role else "Final."}])
        verdict = json.dumps({"items": [{"id": "1", "points": 2}, {"id": "2", "points": 1}]})
        argv = ["run", "run", "--models", "claude-x:1", "--tasks", os.path.join(tmp, "tasks", "t"), "--name", "tl",
                "--warmup", "0", "--judge", "claude-sonnet-5-5", "--yes", "--sandbox", "local", "--team",
                "--model-library", "--ref-lib", lib, "--team-library", "code-basis"]
        with mock.patch.object(run, "ROOT", tmp), mock.patch("sys.stdout", new=io.StringIO()), mock.patch("sys.argv", argv), \
                mock.patch.object(api, "create", side_effect=create), \
                mock.patch.object(api, "call", return_value=(verdict, {"stop_reason": "end_turn"})):
            run.main()
        tools = {}
        for b in bodies:
            role = next(x["text"] for x in reversed(b["messages"][0]["content"]) if "<your_role>" in x.get("text", ""))
            who = "code-basis" if "code-basis engineer" in role else "other"
            tools.setdefault(who, set()).add(tuple(t["name"] for t in b["tools"]))
            self.assertEqual("code_ref tools" in b["system"], who == "code-basis")
        self.assertEqual(tools, {"code-basis": {("run_python", "code_ref_editions", "code_ref_search", "code_ref_page")},
                                 "other": {("run_python",)}})
        row = run.read_results(os.path.join(tmp, "runs", "tl", "results.jsonl"))[0]
        self.assertEqual(row["team"]["stamps"], {"posts": 1, "looked_up": 2, "unconfirmed": 1, "from_memory": 0,
                                                 "not_found": 0, "unstamped_posts": 0, "lookups": 2})
        self.assertEqual(len(row["library_lookups"]), 2)


class LiveView(unittest.TestCase):
    """--team --live: the state file the page reads, and the local server that serves it."""

    def test_board_follows_the_team_and_the_page_can_read_it(self):
        import urllib.request
        from harness import live, team
        tmp = tempfile.mkdtemp()
        board = live.Board(tmp, "r1")
        board.add("t__m__trial1", "t", "m", 0)
        board.state("t__m__trial1", "working")
        working_during = []

        def solve(cx, sfx):
            state = json.load(open(os.path.join(tmp, "channels", "live.json")))
            working_during.append(list(state["trials"]["t__m__trial1"]["working"]))
            return ("Final.\n```json\n{}\n```" if sfx == "team-checker" else "post"), {}, [], ""
        task = {"id": "t", "prompt_text": "Review it."}
        team.run_team(task, [{"type": "text", "text": "Review it."}], solve,
                      on_event=lambda e: board.event("t__m__trial1", e))
        board.state("t__m__trial1", "done", verdict="PASS (3/3)")
        board.finish()
        self.assertEqual(working_during[0], ["code-basis"])  # the page sees who is working while they work
        srv, url = live.serve(tmp, port=0, open_browser=False)
        try:
            page = urllib.request.urlopen(url).read().decode()
            state = json.loads(urllib.request.urlopen(url.replace("live.html", "live.json")).read())
        finally:
            srv.shutdown()
        self.assertIn("fetch(\"live.json\"", page)
        self.assertTrue(state["finished"])
        t = state["trials"]["t__m__trial1"]
        self.assertEqual((t["state"], t["verdict"], t["working"]), ("done", "PASS (3/3)", {}))
        self.assertEqual([p["kind"] for p in t["posts"]], ["basis", "plan", "findings", "final"])

    def test_a_failing_live_view_does_not_stop_the_trial(self):
        from harness import team

        def boom(e):
            raise OSError("disk full")
        out = team.run_team({"id": "t", "prompt_text": "Q"}, [{"type": "text", "text": "Q"}],
                            lambda cx, sfx: ("ok", {}, [], ""), on_event=boom)
        self.assertEqual(out[0], "ok")


class TeamBudget(unittest.TestCase):
    def test_budget_reached_skips_the_optional_steps_and_the_checker_still_answers(self):
        from harness import team
        plan = '{"agents": [{"id": "bearing", "member": "bearing"}, {"id": "anchor", "member": "anchors"}]}'
        calls = []

        def solve(cx, sfx):
            calls.append(sfx)
            role = cx[-1]["text"]
            if "You lead" in role:
                return plan, {}, [], ""
            if "checking engineer" in role:
                self.assertIn("Budget reached", next(b["text"] for b in cx if b["text"].startswith("<channel>")))
                return "Final.\n```json\n{}\n```", {}, [], ""
            return "FINDINGS.\nASK @anchor: uplift?", {}, [], ""
        final, usage, trace, note, channel, agents = team.run_team(
            {"id": "t", "prompt_text": "Q"}, [{"type": "text", "text": "Q"}], solve, wrap_up=lambda: True)
        self.assertNotIn("team-anchor", calls[4:-1])  # no answer round, no send-back check, no revisions
        self.assertEqual(calls[-1], "team-checker")
        self.assertEqual([m["kind"] for m in channel][-2:], ["note", "final"])
        self.assertIn("stopped early at the budget", note)

    def test_a_failed_trial_keeps_its_posts(self):
        from harness import team

        def solve(cx, sfx):
            if sfx == "team-lead":
                raise api.APIError("credit balance too low")
            return "ACI 318-19.", {}, [], ""
        with self.assertRaises(api.APIError) as ctx:
            team.run_team({"id": "t", "prompt_text": "Q"}, [{"type": "text", "text": "Q"}], solve)
        self.assertEqual([m["kind"] for m in ctx.exception.team_channel], ["basis"])


class TeamEngineer(unittest.TestCase):
    """--team-engineer: the engineer of record reads the code basis, answers the agents' questions and signs off."""

    PLAN = ('```json\n{"agents": [{"id": "bearing", "member": "sliding bearing", "scope": "travel"},'
            ' {"id": "anchor", "member": "anchor rods", "scope": "uplift"}]}\n```')

    def solver(self):
        roles = []

        def solve(cx, sfx):
            role = cx[-1]["text"]
            roles.append((sfx, role, next(b["text"] for b in cx if b.get("text", "").startswith("<channel>"))))
            if "code-basis engineer on a structural review team" in role:
                return "IBC 2021 as adopted by Utah; ASCE 7-16. (S-001 p.1)", {}, [], ""
            if "You lead" in role:
                return self.PLAN, {}, [], ""
            if "These questions were addressed to you" in role:
                return "Uplift 12 kips.", {}, [], ""
            if "You are the bearing agent" in role:
                return "FINDINGS: travel 5.0 in.\nASK @engineer: which ASCE 7 edition governs?\nASK @anchor: uplift?", {}, [], ""
            if "You are the anchor agent" in role:
                return "FINDINGS: anchors fine.", {}, [], ""
            if "commented on" in role:
                return "Final after the engineer.\n```json\n{\"verdict\": \"revise\"}\n```", {}, [], ""
            if "checking engineer" in role:
                return "Draft.\n```json\n{\"verdict\": \"ok\"}\n```", {}, [], ""
            raise AssertionError(role)
        return solve, roles

    def test_engineer_reads_the_basis_answers_questions_and_signs_off(self):
        from harness import team
        solve, roles = self.solver()
        turns = []

        def engineer(point, info):
            turns.append((point, info))
            return {"basis": "ASCE 7-22 governs here: the city adopted IBC 2024.",
                    "questions": "ASCE 7-22, with the Utah amendments.",
                    "signoff": "Recheck the travel at the MCE displacement."}[point]
        final, usage, trace, note, channel, agents = team.run_team(
            {"id": "t", "prompt_text": "Review it."}, [{"type": "text", "text": "Review it."}], solve, engineer=engineer)
        self.assertEqual([p for p, _ in turns], ["basis", "questions", "signoff"])
        self.assertEqual(turns[1][1]["questions"], [("bearing", "which ASCE 7 edition governs?")])
        self.assertIn("Draft.", turns[2][1]["draft"])
        self.assertEqual([(m["from"], m["kind"]) for m in channel],
                         [("code-basis", "basis"), ("engineer", "engineer"), ("lead", "plan"), ("bearing", "findings"),
                          ("anchor", "findings"), ("engineer", "engineer"), ("anchor", "answer"), ("checker", "draft"),
                          ("engineer", "engineer"), ("checker", "final")])
        self.assertEqual(channel[5]["to"], ["bearing"])
        self.assertIn("Final after the engineer.", final)  # the answer written again after the comment is graded
        self.assertIn("engineer of record in the channel (3 post(s))", note)
        lead = next(r for s, r, _ in roles if s == "team-lead")
        self.assertIn("@engineer, the engineer of record", lead)
        self.assertIn("ASK @engineer", next(r for s, r, _ in roles if s == "team-bearing"))
        self.assertIn("ASCE 7-22 governs here", next(c for s, _, c in roles if s == "team-lead"))  # read before the plan
        tot = team.engineer_totals(channel)
        self.assertEqual((tot["turns"], tot["posts"], tot["at"], tot["asked"]),
                         (3, 3, {"basis": 1, "questions": 1, "signoff": 1}, 1))
        self.assertLessEqual(len(roles), team.call_count(2, 1, 1, signoff=True))

    def test_turns_without_a_comment_stay_out_of_the_agents_view(self):
        from harness import team
        solve, roles = self.solver()
        final, usage, trace, note, channel, agents = team.run_team(
            {"id": "t", "prompt_text": "Review it."}, [{"type": "text", "text": "Review it."}], solve,
            engineer=lambda point, info: "")
        self.assertIn("Draft.", final)  # signed off without a comment: the draft is the answer
        self.assertFalse(any(m["from"] == "engineer" for m in channel))
        for s, r, seen in roles:
            self.assertNotIn("made no comment", seen)
            self.assertNotIn("· draft ·", seen)
        tot = team.engineer_totals(channel)
        self.assertEqual((tot["turns"], tot["posts"]), (3, 0))  # basis, the question, signoff
        page = team.render_html(channel, "t")
        self.assertIn("made no comment", page)
        self.assertNotIn("draft answer", page)

    def test_points_limit_where_the_team_waits(self):
        from harness import team
        solve, roles = self.solver()
        turns = []
        final, usage, trace, note, channel, agents = team.run_team(
            {"id": "t", "prompt_text": "Review it."}, [{"type": "text", "text": "Review it."}], solve,
            engineer=lambda point, info: turns.append(point) or "", engineer_at=["signoff"])
        self.assertEqual(turns, ["signoff"])
        self.assertNotIn("ASK @engineer", next(r for s, r, _ in roles if s == "team-bearing"))

    def test_without_an_engineer_nobody_hears_of_one(self):
        from harness import team
        solve, roles = self.solver()
        team.run_team({"id": "t", "prompt_text": "Review it."}, [{"type": "text", "text": "Review it."}], solve)
        self.assertFalse(any("engineer of record" in r for s, r, _ in roles))

    def test_scripted_and_terminal_engineers(self):
        from harness import team
        eng = team.scripted_engineer({"basis": "ASCE 7-22.", "questions": ["first", "second"]})
        self.assertEqual([eng("questions", {}), eng("questions", {}), eng("questions", {}), eng("signoff", {})],
                         ["first", "second", "", ""])
        with self.assertRaises(ValueError):
            team.scripted_engineer({"sign-off": "typo"})
        lines, out = iter(["Check 12.12.3", "at MCE.", ".", "."]), []
        term = team.terminal_engineer("t1", read=lambda: next(lines), write=out.append)
        self.assertEqual(term("basis", {"posts": [{"from": "code-basis", "kind": "basis", "text": "ASCE 7-16."}]}),
                         "Check 12.12.3\nat MCE.")
        self.assertEqual(term("signoff", {"posts": [], "draft": "OK."}), "")
        self.assertTrue(any("your turn (t1)" in x for x in out) and any("ASCE 7-16." in x for x in out))

    def test_mock_team_run_with_a_scripted_engineer(self):
        tmp = tempfile.mkdtemp()
        tdir = os.path.join(tmp, "tasks", "t1")
        os.makedirs(tdir)
        open(os.path.join(tdir, "prompt.md"), "w").write("Review the beam.")
        json.dump({"id": "t1", "checks": [{"field": "ok", "type": "bool", "expected": True}],
                   "answer_format": {"ok": "true or false"}, "mock_answer": {"ok": True}},
                  open(os.path.join(tdir, "task.json"), "w"))
        script = os.path.join(tmp, "engineer.json")
        json.dump({"basis": "ACI 318-19 governs.", "signoff": "Signed."}, open(script, "w"))
        argv = ["run", "run", "--models", "mock-good", "--k", "1", "--team", "--team-engineer", script, "--name", "te",
                "--tasks", os.path.join(tmp, "tasks", "*")]
        with mock.patch.object(run, "ROOT", tmp), mock.patch("sys.argv", argv), \
                mock.patch("sys.stdout", new=io.StringIO()):
            run.main()
        row = run.read_results(os.path.join(tmp, "runs", "te", "results.jsonl"))[0]
        self.assertEqual((row["team"]["engineer"]["posts"], row["team"]["engineer"]["at"]),
                         (2, {"basis": 1, "signoff": 1}))
        meta = json.load(open(os.path.join(tmp, "runs", "te", "meta.json")))
        self.assertEqual((meta["team"]["engineer"], meta["team"]["engineer_at"]),
                         ("scripted", ["basis", "questions", "signoff"]))
        bad = argv[:-4] + ["--team-engineer-at", "sign-off", "--name", "te2", "--tasks", os.path.join(tmp, "tasks", "*")]
        with mock.patch.object(run, "ROOT", tmp), mock.patch("sys.argv", bad), \
                mock.patch("sys.stdout", new=io.StringIO()), self.assertRaises(SystemExit):
            run.main()
