"""Equipped grader: the judge checks a response with tools instead of reading it only.

- code_execution (server tool, Anthropic sandbox): re-run the response's arithmetic.
- code_ref_search / code_ref_page (client tools, run locally): read the standards in the local code-ref
  library, so the library never leaves this machine except as the short excerpts the grader asks for.
- The task's input files are attached, so the grader can check figures against the source documents.

The grader also reports possible problems in the key itself (flags for human review).
"""
import json
import os
import re

from harness import api

CODE_EXEC = {"type": "code_execution_20250825", "name": "code_execution"}
CLIENT_TOOLS = [
    {"name": "code_ref_editions",
     "description": "List the standards and editions in the local code library with their status (current, superseded), "
                    "the table of which ASCE 7 and ACI 318 editions each IBC edition adopts, and known state amendments.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "code_ref_search",
     "description": "Full-text search of the local library of building codes and standards (ACI 318, ASCE 7, IBC, state "
                    "amendments and guides). Returns short excerpts with standard, edition, status (current or superseded), the IBC "
                    "editions that adopt it, and the PDF page. The newest edition is not always the one that governs: use the "
                    "edition the project's adopted code requires, plus any state amendments. Equations and subscripts are often "
                    "flattened in the text (0.2SDSD); search words, and read the page image for equations.",
     "input_schema": {"type": "object", "properties": {
         "query": {"type": "string", "description": "words or a clause number, e.g. '18.14.5.1 vuv' or 'Type 1a torsional irregularity'"},
         "family": {"type": "string", "description": "optional: limit to a standard family, e.g. 'ACI 318' or 'ASCE 7'"},
         "include_superseded": {"type": "boolean", "description": "also search superseded editions (default true)"}},
         "required": ["query"]}},
    {"name": "code_ref_page_image",
     "description": "See one PDF page of a source in the code library as an image, exactly as printed. Use it when an "
                    "equation, table or figure in the extracted text looks incomplete.",
     "input_schema": {"type": "object", "properties": {"source": {"type": "string"}, "pdf_page": {"type": "integer"}},
                      "required": ["source", "pdf_page"]}},
    {"name": "code_ref_page",
     "description": "Read the text of one PDF page of a source in the local code library (source id and pdf_page from code_ref_search).",
     "input_schema": {"type": "object", "properties": {"source": {"type": "string"}, "pdf_page": {"type": "integer"}},
                      "required": ["source", "pdf_page"]}},
]

GUIDE = (
    "You have tools. Use them to verify, not to re-solve the task from scratch:\n"
    "- code_execution: recompute every number an item depends on (ratios, limits, drifts, forces) from the response's own inputs "
    "and from the source documents, and compare with the key's tolerances.\n"
    "- code_ref_search / code_ref_page: check clause numbers, wording and editions the response relies on. "
    "The governing edition is the one the task's documents name, which may be a superseded one: then search with include_superseded.\n"
    "- The task's input files are attached: check the figures the response takes from them.\n"
    "Score from the key. If you find that the key itself looks wrong, ambiguous, or misses a valid alternative reading the response uses, "
    "still score by the key, and report it in key_flags for a human to review.\n"
)


# The Gemini grader has code execution (Gemini's own sandbox) and the task files, but not the local code library
# (a Claude client tool). Same instructions otherwise, so the two graders are asked the same thing.
GUIDE_GEMINI = (
    "You have tools. Use them to verify, not to re-solve the task from scratch:\n"
    "- code execution: recompute every number an item depends on (ratios, limits, drifts, forces) from the response's own inputs "
    "and from the source documents, and compare with the key's tolerances.\n"
    "- The task's input files are attached: check the figures the response takes from them.\n"
    "Score from the key. If you find that the key itself looks wrong, ambiguous, or misses a valid alternative reading the response uses, "
    "still score by the key, and report it in key_flags for a human to review.\n"
)


def _client_tool(name, args, lib):
    """Run one client tool. Never raises: errors go back to the model as text, so a bad query does not end
    the trial (and waste the turns already paid for)."""
    if lib is None:
        return "No local code library is configured for this run."
    try:
        if name == "code_ref_editions":
            return json.dumps({"editions": lib.editions(), "ibc_adoption": lib.adoption, "local_amendments": lib.local,
                               "reminder": "The adopted edition is not the whole rule: check the state or city amendments for every clause you use."})
        if name == "code_ref_page_image":
            data, err = lib.page_image(str(args.get("source")), int(str(args.get("pdf_page", 0)).strip() or 0))
            if err:
                return "error: " + err
            return [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}}]
        if name == "code_ref_search":
            hits = lib.search(str(args.get("query", "")), args.get("family"),
                              not args.get("include_superseded", True), limit=5)
            return json.dumps(hits) if hits else "no matches (try other words, or include_superseded)"
        if name == "code_ref_page":
            return lib.page_text(str(args.get("source")), int(str(args.get("pdf_page", 0)).strip() or 0))
        return f"error: unknown tool {name}"
    except Exception as e:
        return f"error: {type(e).__name__}: {e}"


class Lookups:
    """The code library for one agent's call: runs the code_ref tools and keeps what the agent was shown, so that the
    team's stamp check (harness/team.py) can tell a page it opened from one it only names. With a budget, look-ups
    past it get no answer, so the agent goes on to write its post instead of using up its tool turns."""

    def __init__(self, lib, budget=None):
        self.lib, self.budget = lib, budget
        self.calls = self.searches = 0
        self.pages = []  # {"source", "page", "how"}: how is "page" (opened), "search" (an excerpt) or "editions"

    def __call__(self, name, args):
        self.calls += 1
        if self.budget and self.calls > self.budget:
            return (f"error: look-up budget reached ({self.budget} in one post). Write your post now from what you have "
                    "read, and stamp what you did not read as FROM-MEMORY or NOT-FOUND.")
        out = _client_tool(name, args, self.lib)
        failed = isinstance(out, str) and out.startswith("error:")
        if name == "code_ref_editions" and not failed:
            self.pages.append({"source": "editions", "page": None, "how": "editions"})
        elif name in ("code_ref_page", "code_ref_page_image") and not failed:
            self.pages.append({"source": str(args.get("source")), "page": int(str(args.get("pdf_page")).strip()),
                               "how": "page"})
        elif name == "code_ref_search":
            self.searches += 1
            if isinstance(out, str) and out.startswith("["):
                self.pages += [{"source": h["source"], "page": h["pdf_page"], "how": "search"} for h in json.loads(out)]
        return out

    def seen(self):
        return {"calls": self.calls, "searches": self.searches, "pages": list(self.pages)}


def run_equipped(model, content, lib, max_tokens=64000, max_turns=25, tools=None, system=None, effort=None,
                 executor=None):
    """Run a conversation with tools until the model ends its turn. Returns (final_text, usage, trace).

    Used by the equipped grader (code execution + code library) and, with tools=[CODE_EXEC],
    for tasks where the model under test may run code. executor(name, input) runs other client tools (the local
    sandbox's run_python) and returns None for a tool it does not know."""
    tools = tools if tools is not None else [CODE_EXEC] + CLIENT_TOOLS
    # Every turn resends the whole conversation, files included. Cache the opening message (files + prompt)
    # so later turns read it from the prompt cache at a fraction of the input price.
    content = [dict(b) for b in content]
    if not any("cache_control" in b for b in content):  # the grader marks its own static prefix
        for b in reversed(content):
            if b.get("type") in ("text", "document", "image"):
                b["cache_control"] = dict(api.CACHE_1H)
                break
    messages = [{"role": "user", "content": content}]
    usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
    trace, container = [], None
    for _ in range(max_turns):
        # Rolling cache point on the newest message: each turn then reads the whole earlier conversation from the
        # prompt cache instead of paying full price for it again (the opening files keep their own cache point).
        for m in messages[1:]:
            if isinstance(m["content"], list):
                for b in m["content"]:
                    if isinstance(b, dict):
                        b.pop("cache_control", None)
        placed = False
        for m in reversed(messages[1:]):  # after a pause_turn the newest message is the assistant's
            if placed or not isinstance(m["content"], list):
                continue
            for b in reversed(m["content"]):
                if isinstance(b, dict) and b.get("type") in ("text", "tool_result") and (b.get("text") or b.get("content")):
                    b["cache_control"] = {"type": "ephemeral"}
                    placed = True
                    break
        body = {"model": model, "max_tokens": max_tokens, "tools": tools, "messages": messages}
        if system:
            body["system"] = system
        if effort:
            body["output_config"] = {"effort": effort}
        if container:
            body["container"] = container
        res = api.create(body)
        for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"):
            usage[k] += res.get("usage", {}).get(k, 0) or 0
        container = (res.get("container") or {}).get("id") or container
        blocks = res.get("content", [])
        messages.append({"role": "assistant", "content": blocks})
        stop = res.get("stop_reason")
        for b in blocks:
            if b.get("type") in ("server_tool_use", "tool_use"):
                trace.append({"tool": b.get("name"), "input": b.get("input")})
        if stop == "tool_use":
            results = []
            for b in blocks:
                if b.get("type") == "tool_use":
                    out = executor(b["name"], b.get("input", {})) if executor else None
                    if out is None:
                        out = _client_tool(b["name"], b.get("input", {}), lib)
                    r = {"type": "tool_result", "tool_use_id": b["id"], "content": out}
                    if isinstance(out, str) and out.startswith("error:"):
                        r["is_error"] = True
                    results.append(r)
            messages.append({"role": "user", "content": results})
            continue
        if stop == "pause_turn":
            continue
        # the final answer is the text written since the last tool result (a pause_turn can split it)
        text = []
        for m in reversed(messages):
            if m["role"] == "user":
                break
            text.insert(0, "".join(b.get("text", "") for b in m["content"] if isinstance(b, dict) and b.get("type") == "text"))
        usage["stop_reason"] = stop
        return "".join(text), usage, trace
    usage["stop_reason"] = "max_turns"
    return "", usage, trace + [{"tool": "harness", "input": f"stopped after {max_turns} turns"}]
