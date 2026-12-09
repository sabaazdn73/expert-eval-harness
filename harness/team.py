"""Team mode: a structural review done by a team of agents that talk in one shared channel.

    python3 -m harness.run run --team --models claude-sonnet-5-5 --k 1 --sandbox local --tasks "/path/to/tasks/*"

Instead of one model answering the task, the same model works as a team, the way a design office splits a review:

1. Code basis. One agent reads the package for what lies outside any single member: where the project is, which
   building code the jurisdiction has adopted and so which editions of ACI 318 and ASCE 7 govern, the state or city
   amendments, and the design criteria. It posts this to the channel first, so no member is checked against the
   wrong edition (the trap behind most failures in the hackathon tasks).
2. Plan. A lead splits the review into parts, one per structural member or connection, so that every member and
   every provision the request needs is covered once.
3. Members. Each member agent checks its own part, with numbers, in the sandbox, against the code basis in the
   channel. When a decision depends on another part (a force, a dimension, a joint they share) it asks that agent
   in the channel with a line "ASK @agent: ...".
4. Answers. Agents answer the questions addressed to them; an answer can correct an earlier finding.
5. Check. A checking engineer reads the whole channel, makes sure every part and every item is covered and that the
   parts agree with each other, and recomputes what it doubts. A part that is wrong goes back to the agent who owns
   it ("REVISE @agent: ..."); that agent rechecks it and posts corrected findings, and the checker reads the channel
   again (--team-revisions cycles, default 1). Then the checker writes the team's answer in the task's format. That
   answer is graded exactly like a single model's answer, so a team run compares one to one with a solo run.

Every agent sees the same task files, so the files are written to the prompt cache once and read from it by every
later call. The whole conversation is saved as JSON and as a chat-style HTML page (see render_html).

With --model-library --team-library code-basis, the code-basis engineer is the only agent that holds the code library.
It ends every statement about the code with a stamp: [LOOKED-UP: source p.N], [FROM-MEMORY] or [NOT-FOUND]. The harness
checks each stamp against the pages that agent opened in the same call and rewrites the ones it cannot confirm as
[UNCONFIRMED ...] (check_stamps), so the others can tell the code text from a recollection. They are told not to give
up a finding to a recollection but to write "DISPUTE @code-basis: ...", which is routed like a question; a question or
dispute still open to the code basis after the rounds gets one more look-up post. Without the option none of this
applies: the prompts and the routing are the ones above.

With --team-engineer, a person joins the channel as @engineer, the engineer of record. The team waits for them at fixed
points (--team-engineer-at): after the code basis is posted (basis), when an agent writes "ASK @engineer: ..."
(questions), and before the checker's answer is final (signoff). The agents follow the engineer's posts unless the
documents or the code text show them wrong. A turn without a comment is kept as a hidden note, so that the time the
engineer spent reading is counted too; engineer_totals adds it up for the result row. The engineer is a person at the
terminal (terminal_engineer) or a script of fixed posts (scripted_engineer). Without the option the prompts and the
routing are the ones above.
"""
import html
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from harness import api

CODE_BASIS_ID = "code-basis"
LEAD_ID = "lead"
CHECKER_ID = "checker"
ENGINEER_ID = "engineer"
ENGINEER_POINTS = ("basis", "questions", "signoff")

CODE_BASIS_ROLE = """You are the code-basis engineer on a structural review team. The team works in one shared channel.
Before anyone checks a member, establish from the documents what lies outside any single member:
- where the project is, and which building code and edition that jurisdiction has adopted;
- which editions of the referenced standards follow from it (ACI 318, ASCE 7, others the package uses), and whether any
  document in the package cites a different edition than the one that governs;
- the state or city amendments that change a provision the review depends on;
- the design criteria the members are checked against (risk category, seismic design category, materials, loads).
Give the document and page for every item. Say plainly what the documents leave open. Do not review the members.
Your reply is your post to the channel: a short list, under 400 words."""

LEAD_ROLE = """You lead a structural review team. The code basis is already posted in the channel below.
Split the review into at most {n} parts, one per structural member or connection (or per group of identical members),
so that every member and every provision the request needs is covered once and nothing is checked twice. Give each
part an agent id (lower case, letters, digits and hyphens, e.g. "wall-w1-w3" or "dowels") and a scope: what to check,
in which documents, against which clauses. List the questions that involve two parts, so the agents know whom to ask.
Reply only with a fenced ```json block:
{{"agents": [{{"id": "...", "member": "...", "scope": "..."}}], "cross_checks": ["..."]}}"""

MEMBER_ROLE = """You are the {id} agent on a structural review team. You own one part of the review: {member}.
Scope: {scope}
Read the channel first and use the code basis posted there. Check your part's design and detailing against the
governing code edition and the local amendments, with numbers, and do the arithmetic in code. Check both the document
under review and the draft review for your part: say where each is right and where it is wrong.
When a decision depends on another part (a force, a dimension, a joint you share), ask that agent with a line of the form
ASK @agent-id: your question
The agents in the channel are: {roster}.
Do not write the final review. Your reply is your post to the channel, under 600 words: FINDINGS (each with the clause,
the numbers and a verdict), then any ASK lines."""

ANSWER_ROLE = """You are the {id} agent on the same review team. These questions were addressed to you in the channel:
{questions}
Answer each one with numbers, in a short post. If a question shows that one of your earlier findings is wrong, correct
it and say so. You may ask a further question with an ASK @agent-id: line. Your reply is your post, under 400 words."""

CHECKER_ROLE = """You are the checking engineer on the review team, and you sign the team's answer.
Read the whole channel below; a revision replaces the same agent's earlier findings. Make sure that:
- every member and every item the request needs is covered;
- the parts agree with each other (shared forces, joints, dimensions) and with the code basis;
- the code edition and the local amendments used are the ones that govern;
- the numbers are right: recompute any you doubt.
{then}"""

CHECKER_SEND_BACK = """If a part is wrong, incomplete or inconsistent with another part, send it back to the agent who owns it
instead of writing the answer. Reply then only with one line per fix:
REVISE @agent-id: what is wrong, with the clause and the numbers, and what to recheck
The agents are {roster}. Send back only what would change the review's conclusions. If nothing needs fixing, write the
team's final answer to the original request, complete and in the format it asks for, without mentioning the team or
the channel."""

CHECKER_FINAL = """Where agents still disagree, decide and say why. Then write the team's final answer to the original
request, complete and in the format it asks for. Do not mention the team or the channel in that answer."""

REVISION_ROLE = """You are the {id} agent on the review team. The checking engineer sent your part back:
{fixes}
Recheck your part with numbers, doing the arithmetic in code. Post your corrected findings in full: they replace your
earlier ones. Say what changed and why. Where you still hold an earlier finding, keep it and show the numbers that
support it. Do not ask other agents now; state any assumption you make about another part. Under 600 words."""

# --team-library code-basis: the code-basis engineer alone holds the code library and stamps what it says about the code
BASIS_LIBRARY = """
You are the only one on the team with the code library (the code_ref tools). The others cannot read the code text: they
rely on your posts, so they must be able to tell what you read from what you remember. You have {n} look-ups for this
post: spend them on the clauses the review turns on, in the edition that governs. A search result is only a pointer:
open the page (code_ref_page) before you rely on it.
End every statement about what a code or standard says (an edition, a clause number, a requirement, a factor, a limit)
with one stamp:
[LOOKED-UP: source p.N] you opened that PDF page of that source in this post and it says so. Give the source id and the
page as the tools give them. Write [LOOKED-UP: editions] for the adoption table and the amendments.
[FROM-MEMORY] you did not open it in this post.
[NOT-FOUND] you searched the library in this post and it is not there.
The harness checks every stamp against the pages you opened in this post and marks the ones it cannot confirm. A
statement without a stamp counts as from memory. Do not answer from memory what a look-up can settle: when the question
is whether a requirement or a factor exists, open the clause in the governing edition, then answer and quote the few
words that decide it (under 25 words)."""

STAMP_READ = """
Only @code-basis can read the code text. Its statements about the code carry stamps that the harness has checked against
the pages it opened: [LOOKED-UP: source p.N] was read in the code library in that post. [FROM-MEMORY], [UNCONFIRMED ...]
or no stamp is a recollection: an opinion, not the code."""

STAMP_ACT = """
Your own clause numbers and code requirements are recollections too: mark them [FROM-MEMORY].
Do not withdraw or weaken a finding because of a statement that is not LOOKED-UP. Keep your numbers and write a line
DISPUTE @code-basis: the clause it must open and the question that decides
To have a clause read for you, write a line: ASK @code-basis: your question"""

CHECKER_STAMPS_SEND_BACK = """
A finding that an agent withdrew or weakened because of a recollection is not settled, and neither is a DISPUTE that got
no LOOKED-UP answer. Send it to the code basis before you write the answer:
REVISE @code-basis: the clause to open and the question that decides"""

CHECKER_STAMPS_FINAL = """
A finding that an agent withdrew or weakened because of a recollection is not settled, and neither is a DISPUTE that got
no LOOKED-UP answer. Where the clause was never opened, keep the finding its agent computed and say in the answer that
the clause was not verified against the code text."""

# --team-engineer: a person in the channel, the engineer of record
ENGINEER_NOTE = """
A person is in the channel: @engineer, the engineer of record who signs the review. Their posts are directions: follow
them unless the documents or the code text show they are wrong, and then say why."""

ENGINEER_ASK = """
You may ask @engineer with a line ASK @engineer: your question, but only what the documents and the code cannot settle
(which code or edition governs, what the owner or the jurisdiction decided, which document to trust). Do not ask the
engineer to do your part's work."""

CHECKER_AFTER_SIGNOFF = """The engineer of record read your draft answer (the last post from you above) and commented on
it. Follow the comment unless the documents or the code text show it is wrong, and then say why. Write the team's final
answer to the original request, complete and in the format it asks for. Do not mention the team, the channel or the
engineer in that answer."""

ENGINEER_TURN = {"basis": "the code basis is posted. Confirm or correct the jurisdiction, the adopted code, the editions "
                          "and the amendments, or name a clause the team must check",
                 "questions": "agents asked you. Answer what the documents and the code cannot settle",
                 "signoff": "the checker's draft answer is ready. Sign it off, or say what to recheck and why"}

ASK_RE = re.compile(r"^\s*\**ASK\**\s+@([A-Za-z0-9_\-]+)\s*:?\s*(.+)$", re.M)
REVISE_RE = re.compile(r"^\s*\**REVISE\**\s+@([A-Za-z0-9_\-]+)\s*:?\s*(.+)$", re.M)
DISPUTE_RE = re.compile(r"^\s*\**DISPUTE\**\s+@([A-Za-z0-9_\-]+)\s*:?\s*(.+)$", re.M)
STAMP_RE = re.compile(r"\[\s*(LOOKED[- ]UP|FROM[- ]MEMORY|NOT[- ]FOUND)\b\s*:?\s*([^\]\n]*)\]", re.I)
PAGE_RE = re.compile(r"(?:^|[\s,;(])p(?:age|p)?\.?\s*(\d+)(?:\s*[-\u2013]\s*(\d+))?", re.I)
MSG_CAP = 8000  # characters of one post shown to the other agents (the full post is saved)


def call_count(max_agents, rounds, revisions=1, basis_library=False, signoff=False):
    """Model calls in one team trial at most: code basis, lead, the members, then per round of questions and per cycle
    of revisions one call for each agent that can be asked (the members and the code basis), and the checker once per
    cycle plus once for the answer. Most trials use fewer: only the agents that are asked or sent back are called.
    basis_library: one more, the code basis's look-up post for what is still open to it after the rounds.
    signoff: one more, the checker's answer written again after the engineer comments on the draft. The engineer's
    own posts are not model calls."""
    return (3 + max_agents + (rounds + revisions) * (max_agents + 1) + revisions + (1 if basis_library else 0)
            + (1 if signoff else 0))


def _lines_to(text):
    """(agent, text) for every ASK and DISPUTE line of a post: both go to the agent they name."""
    return ASK_RE.findall(text) + [(t, "DISPUTE: " + q) for t, q in DISPUTE_RE.findall(text)]


def _key(source):
    return re.sub(r"[^a-z0-9]+", "", str(source).lower())


def check_stamps(text, seen, budget=None):
    """Check the code-basis engineer's stamps against what the library showed it in the same call.

    seen is grader_tools.Lookups.seen(): {"calls", "searches", "pages": [{"source", "page", "how"}]}. A LOOKED-UP stamp
    stands when every page it names was opened in this call (how "page"), or, for "editions", when the adoption table
    was read. One that names a page seen only as a search excerpt, or not seen at all, is rewritten in the post as
    [UNCONFIRMED ...]; so is a NOT-FOUND in a post that made no search. Returns (text with a line from the harness
    added, report): the report counts the stamps and is saved with the post."""
    seen = seen or {}
    opened, excerpt, editions = set(), set(), False
    for p in seen.get("pages") or []:
        if p["how"] == "editions":
            editions = True
        else:
            (opened if p["how"] == "page" else excerpt).add((_key(p["source"]), p["page"]))

    def has(pool, src, page):
        return any(pg == page and (s == src or (min(len(s), len(src)) >= 4 and (s in src or src in s))) for s, pg in pool)
    rep = {"looked_up": [], "unconfirmed": [], "from_memory": 0, "not_found": 0,
           "lookups": seen.get("calls", 0), "budget": budget}

    def one(m):
        kind, body = re.sub(r"[ -]", "-", m.group(1).upper()), m.group(2).strip()
        if kind == "FROM-MEMORY":
            rep["from_memory"] += 1
        elif kind == "NOT-FOUND":
            if seen.get("searches"):
                rep["not_found"] += 1
            else:
                rep["unconfirmed"].append("NOT-FOUND " + body)
                return f"[UNCONFIRMED: NOT-FOUND {body}".rstrip() + ": no search was made in this post]"
        else:
            pm = PAGE_RE.search(body)
            pages = [int(a) + i for a, b in PAGE_RE.findall(body) for i in range(max(0, min(int(b or a) - int(a), 9)) + 1)]
            src = _key(body[:pm.start()] if pm else body)
            if src.startswith("editions") and not pages:
                why = "" if editions else "the editions table was not read in this post"
            elif not pages:
                why = "it names no page"
            elif all(has(opened, src, pg) for pg in pages):
                why = ""
            elif all(has(opened | excerpt, src, pg) for pg in pages):
                why = "seen only as a search excerpt, the page was not opened"
            else:
                why = "not opened in this post"
            if why:
                rep["unconfirmed"].append(body)
                return f"[UNCONFIRMED: {body}: {why}]"
            rep["looked_up"].append(body)
        return m.group(0)
    text = STAMP_RE.sub(one, text)
    n_un = len(rep["unconfirmed"])
    stamped = len(rep["looked_up"]) + n_un + rep["from_memory"] + rep["not_found"]
    rep["unstamped"] = not stamped
    line = (f"{len(rep['looked_up'])} LOOKED-UP confirmed against the pages opened in this post; "
            + (f"{n_un} could not be confirmed and {'is' if n_un == 1 else 'are'} marked UNCONFIRMED; " if n_un else "")
            + f"{rep['from_memory']} FROM-MEMORY; {rep['not_found']} NOT-FOUND."
            if stamped else "no stamps, so every statement about the code in this post counts as from memory.")
    line += f" Look-ups used: {rep['lookups']}" + (f" of {budget}." if budget else ".")
    return text.rstrip() + "\n\n[harness] Stamp check: " + line, rep


def stamp_totals(channel):
    """The stamp checks of a trial's code-basis posts, added up for the result row."""
    tot = {"posts": 0, "looked_up": 0, "unconfirmed": 0, "from_memory": 0, "not_found": 0, "unstamped_posts": 0, "lookups": 0}
    for m in channel:
        rep = m.get("stamps")
        if rep:
            tot["posts"] += 1
            tot["looked_up"] += len(rep["looked_up"])
            tot["unconfirmed"] += len(rep["unconfirmed"])
            tot["unstamped_posts"] += bool(rep["unstamped"])
            for k in ("from_memory", "not_found", "lookups"):
                tot[k] += rep[k]
    return tot


def engineer_totals(channel):
    """The engineer's part in a trial, for the result row: turns (posts and turns without a comment), words, seconds
    spent at the terminal, posts per point, and the ASK @engineer lines the agents wrote."""
    tot = {"turns": 0, "posts": 0, "words": 0, "seconds": 0.0, "at": {}, "asked": 0}
    for m in channel:
        if m["from"] == ENGINEER_ID or m.get("silent"):
            tot["turns"] += 1
            tot["seconds"] = round(tot["seconds"] + (m.get("seconds") or 0), 1)
            if m["from"] == ENGINEER_ID:
                tot["posts"] += 1
                tot["words"] += len(m["text"].split())
                tot["at"][m.get("point", "?")] = tot["at"].get(m.get("point", "?"), 0) + 1
        elif m["from"] != "harness":
            tot["asked"] += sum(1 for t, _ in ASK_RE.findall(m["text"]) if t.lower() == ENGINEER_ID)
    return tot


_TERMINAL = threading.Lock()  # one engineer's turn at a time on the terminal


def terminal_engineer(label="", read=input, write=None):
    """The engineer of record at the terminal. At each point the run waits, shows what is new in the channel (and the
    questions or the draft answer), and posts what the person types. A line with only a dot ends the post; a dot on
    the first line leaves no comment and the team carries on."""
    write = write or (lambda s: print(s, flush=True))

    def turn(point, info):
        with _TERMINAL:
            write(f"\n===== @engineer, your turn" + (f" ({label})" if label else "") + f": {ENGINEER_TURN[point]} =====")
            for m in info.get("posts") or []:
                if not m.get("hidden"):
                    write(f"\n--- @{m['from']} · {m['kind']} ---\n{m['text']}")
            if info.get("questions"):
                write("\nQuestions to you:\n" + "\n".join(f"- from @{frm}: {q}" for frm, q in info["questions"]))
            if info.get("draft"):
                write("\nThe checker's draft answer:\n" + info["draft"])
            write("\nWrite your post. End it with a line holding only a dot (.). A dot on the first line: no comment.")
            lines = []
            while True:
                try:
                    line = read()
                except EOFError:
                    break
                if line.strip() == ".":
                    break
                lines.append(line)
            return "\n".join(lines).strip()
    return turn


def scripted_engineer(script):
    """Fixed engineer posts from a JSON file or a dict: {"basis": "...", "questions": ["...", "..."], "signoff": "..."}.
    A list is used in order, one item per turn at that point; a point that is missing or used up gives no comment. The
    same script for every trial makes the engineer's part a fixed condition. Make one per trial."""
    if isinstance(script, str):
        with open(script) as f:
            script = json.load(f)
    if not isinstance(script, dict) or set(script) - set(ENGINEER_POINTS):
        raise ValueError("an engineer script is a JSON object with the keys " + ", ".join(ENGINEER_POINTS))
    queue = {k: [str(x) for x in (v if isinstance(v, list) else [v])] for k, v in script.items()}

    def turn(point, info):
        q = queue.get(point)
        return q.pop(0) if q else ""
    return turn


def _parse_plan(text, max_agents):
    m = re.findall(r"```json\s*(\{.*?\})\s*```", text or "", flags=re.S) or re.findall(r"(\{.*\})", text or "", flags=re.S)
    plan = None
    for raw in reversed(m):
        try:
            plan = json.loads(raw)
            break
        except ValueError:
            continue
    agents, seen = [], {CODE_BASIS_ID, LEAD_ID, CHECKER_ID}
    for a in (plan or {}).get("agents") or []:
        aid = re.sub(r"[^a-z0-9\-]+", "-", str(a.get("id", "")).lower()).strip("-")[:40] or f"part-{len(agents) + 1}"
        while aid in seen:
            aid += "-2"
        seen.add(aid)
        agents.append({"id": aid, "member": str(a.get("member") or aid), "scope": str(a.get("scope") or "")})
        if len(agents) >= max_agents:
            break
    if not agents:  # an unreadable plan must not end the trial: one agent then reviews the whole package
        agents = [{"id": "reviewer", "member": "the whole package",
                   "scope": "every member, connection and provision the request needs"}]
    return agents, [str(c) for c in (plan or {}).get("cross_checks") or []]


def _split(task, content):
    """(files before the request, the request block, blocks after it). The request block carries the answer format."""
    for i, b in enumerate(content):
        if b.get("type") == "text" and b.get("text", "").startswith(task["prompt_text"]):
            return content[:i], b, content[i + 1:]
    return content[:-1], content[-1], []


def render_channel(channel, cap=MSG_CAP):
    channel = [m for m in channel if not m.get("hidden")]  # the engineer's turns without a comment are not posts
    if not channel:
        return "<channel>\n(no posts yet)\n</channel>"
    out = []
    for m in channel:
        t = m["text"] if len(m["text"]) <= cap else m["text"][:cap] + f"\n[... {len(m['text']) - cap} characters cut]"
        out.append(f"--- post {m['n']} · round {m['round']} · {m['kind']} · from @{m['from']}"
                   + (f" to @{', @'.join(m['to'])}" if m.get("to") else "") + f" ---\n{t}")
    return "<channel>\n" + "\n\n".join(out) + "\n</channel>"


def run_team(task, content, solve, max_agents=4, rounds=1, parallel=4, on_event=None, revisions=1, wrap_up=None,
             basis_lookups=None, engineer=None, engineer_at=None):
    """solve(content, tag_suffix) -> (text, usage, trace, note) runs one agent: the same model, tools and sandbox as a
    solo trial. Returns (final_text, usage, trace, note, channel, agents).

    on_event(dict), if given, is told what happens as it happens, for the live view (harness/live.py):
    {"type": "working", "agent", "kind"} when an agent starts, {"type": "idle", ...} when it is done,
    {"type": "plan", "agents"} once the review is split, and {"type": "post", "msg"} for every post.

    wrap_up(), if given, is asked before each optional step (a round of questions, a send-back check, a round of
    revisions); when it says True (the budget is reached) the team skips the rest and the checker writes the answer
    from what is in the channel. If the trial fails anyway, the exception carries the posts so far (.team_channel).

    basis_lookups, if given, says that solve gives the code library to the code-basis engineer alone, with that many
    look-ups per post, and returns what the library showed it as usage["library_seen"]. The team then works by the
    stamp rules in the module docstring.

    engineer(point, info) -> str, if given, is the engineer of record: the team waits for it at the points in
    engineer_at (default all of ENGINEER_POINTS). info holds the posts since its last turn ("posts"), the whole channel
    ("channel"), the questions addressed to it ("questions", (from, question) pairs) and the checker's draft answer
    ("draft"). An empty reply is a turn without a comment."""
    channel, agents = [], []
    try:
        return _run_team(task, content, solve, max_agents, rounds, parallel, on_event, revisions, wrap_up, channel,
                         agents, basis_lookups, engineer, engineer_at)
    except Exception as e:
        try:
            e.team_channel, e.team_agents = list(channel), list(agents)
        except Exception:
            pass
        raise


def _run_team(task, content, solve, max_agents, rounds, parallel, on_event, revisions, wrap_up, channel, agents,
              basis_lookups, engineer=None, engineer_at=None):
    points = set(engineer_at or ENGINEER_POINTS) if engineer else set()
    if not points:
        engineer = None
    eng = ENGINEER_NOTE if engineer else ""  # every role is told that a person is in the channel
    eng_ask = eng + (ENGINEER_ASK if "questions" in points else "")  # and the members and answers may ask them
    files, request, post = _split(task, content)
    files = [dict(b) for b in files]
    for b in reversed(files):  # one cache point after the files: every agent reads them from the cache
        if b.get("type") in ("text", "document", "image"):
            b["cache_control"] = dict(api.CACHE_1H)
            break
    bare = {"type": "text", "text": "<request>\n" + task["prompt_text"] + "\n</request>"}
    usage, trace, calls = {}, [], [0]
    ids = set()  # the agents a question can go to, known once the plan is in
    lock = threading.Lock()

    def emit(e):
        if on_event:
            try:
                on_event(e)
            except Exception:  # the live view must never stop a trial
                pass

    def add_usage(u):
        for k, v in (u or {}).items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                usage[k] = usage.get(k, 0) + v
            elif k == "library_lookups" and v:
                usage.setdefault(k, []).extend(v)
        if u and u.get("stop_reason"):
            usage["stop_reason"] = u["stop_reason"]

    def call(role_text, who, kind, final=False):
        req = request if final else bare
        with lock:
            seen = render_channel(channel)
        cx = files + [req, {"type": "text", "text": seen},
                      {"type": "text", "text": "<your_role>\n" + role_text + "\n</your_role>"}] + post
        emit({"type": "working", "agent": who, "kind": kind})
        try:
            text, u, tr, _ = solve(cx, f"team-{who}")
        finally:
            emit({"type": "idle", "agent": who, "kind": kind})
        with lock:
            calls[0] += 1
            add_usage(u)
            trace.extend(dict(t, agent=who) for t in (tr or []))
        return text or "", u or {}

    def ask(role_text, who, kind, final=False):
        return call(role_text, who, kind, final)[0]

    stamped = basis_lookups is not None  # the code basis alone holds the library: its stamps are checked
    read, act = (STAMP_READ, STAMP_READ + STAMP_ACT) if stamped else ("", "")
    lines_to = _lines_to if stamped else ASK_RE.findall

    def say(rnd, who, text, kind, to=None, stamps=None, extra=None):
        if to is None:  # a post is addressed to the agents its ASK lines name (with stamps, its DISPUTE lines too)
            to = sorted({t.lower() for t, _ in lines_to(text) if t.lower() in ids and t.lower() != who})
        with lock:
            msg = {"n": len(channel) + 1, "round": rnd, "from": who, "to": to, "kind": kind, "text": text.strip()}
            if stamps:
                msg["stamps"] = stamps
            msg.update(extra or {})
            channel.append(msg)
        emit({"type": "post", "msg": dict(msg)})
        return msg

    shown = [0]  # the engineer is shown the posts since their last turn

    def engineer_turn(rnd, point, to, questions=None, draft=None):
        """The team waits for the engineer. Their reply is posted; a turn without a comment is kept as a hidden note."""
        with lock:
            new_posts = [dict(m) for m in channel[shown[0]:]]
            whole = render_channel(channel)
        emit({"type": "working", "agent": ENGINEER_ID, "kind": "engineer"})
        t0 = time.monotonic()
        try:
            reply = (engineer(point, {"task": task.get("id"), "posts": new_posts, "channel": whole,
                                      "questions": questions or [], "draft": draft}) or "").strip()
        finally:
            emit({"type": "idle", "agent": ENGINEER_ID, "kind": "engineer"})
        took = {"point": point, "seconds": round(time.monotonic() - t0, 1)}
        if reply:
            msg = say(rnd, ENGINEER_ID, reply, "engineer", to=to, extra=took)
        else:
            msg = say(rnd, "harness", f"@engineer read the channel at the {point} point and made no comment.", "note",
                      to=[], extra=dict(took, silent=True, hidden=True))
        with lock:
            shown[0] = len(channel)
        return msg if reply else None

    def basis_says(rnd, role_text, kind, to=None):
        """A post by the code-basis engineer; with the library, its stamps are checked before anyone reads it."""
        if not stamped:
            return say(rnd, CODE_BASIS_ID, ask(role_text, CODE_BASIS_ID, kind), kind, to)
        text, u = call(role_text + BASIS_LIBRARY.format(n=basis_lookups), CODE_BASIS_ID, kind)
        text, report = check_stamps(text, u.get("library_seen"), basis_lookups)
        return say(rnd, CODE_BASIS_ID, text, kind, to, stamps=report)

    # 1. code basis (and the engineer reads it), 2. plan
    basis_says(0, CODE_BASIS_ROLE, "basis")
    if "basis" in points:
        engineer_turn(0, "basis", [])
    plan_text = ask(LEAD_ROLE.format(n=max_agents) + eng, LEAD_ID, "plan")
    parsed, cross = _parse_plan(plan_text, max_agents)
    agents.extend(parsed)
    ids.update([a["id"] for a in agents] + [CODE_BASIS_ID] + ([ENGINEER_ID] if "questions" in points else []))
    emit({"type": "plan", "agents": agents})
    roster = ", ".join(["@" + CODE_BASIS_ID] + ["@" + a["id"] for a in agents])
    roster_ask = roster + (", and @engineer (a person: the engineer of record)" if "questions" in points else "")
    say(0, LEAD_ID, "Plan:\n" + "\n".join(f"- @{a['id']}: {a['member']}. {a['scope']}" for a in agents)
        + ("\nCross-checks:\n" + "\n".join(f"- {c}" for c in cross) if cross else ""), "plan")

    def questions_in(msgs):
        qs = {}
        for m in msgs:
            for target, q in lines_to(m["text"]):
                target = target.lower()
                if target in ids and target != m["from"]:
                    qs.setdefault(target, []).append((m["from"], q.strip()))
        return qs

    stopped = []

    def out_of_budget():
        if not stopped and wrap_up and wrap_up():
            stopped.append(True)
            say(next_round(), "harness", "Budget reached: the remaining questions and revisions are skipped. "
                "The checker writes the answer now from the posts above.", "note")
        return bool(stopped)

    def next_round():
        return max([m["round"] for m in channel] or [0]) + 1

    # 3. members, in parallel; each post goes up as soon as its agent is done
    def member(a):
        text = ask(MEMBER_ROLE.format(id=a["id"], member=a["member"], scope=a["scope"], roster=roster_ask) + act
                   + eng_ask, a["id"], "findings")
        return say(1, a["id"], text, "findings")
    with ThreadPoolExecutor(max_workers=max(1, min(parallel, len(agents)))) as pool:
        new = list(pool.map(member, agents))

    # 4. answer rounds: questions go to the agent they name
    role_of = {a["id"]: a for a in agents}

    def answer(t, qs, rnd):
        role = ANSWER_ROLE.format(id=t, questions="\n".join(f"- from @{frm}: {q}" for frm, q in qs[t]))
        to = sorted({frm for frm, _ in qs[t]})
        if t == CODE_BASIS_ID:
            return basis_says(rnd, role + "\nYou are the code-basis engineer: answer from the documents and the adopted "
                              "code." + eng, "answer", to)
        return say(rnd, t, ask(role + f"\nYour part: {role_of[t]['member']}." + act + eng_ask, t, "answer"), "answer", to)

    def engineer_answers(qs, rnd):
        """The questions addressed to @engineer go to the person, in one turn, before the agents answer theirs."""
        asked = qs.pop(ENGINEER_ID, None)
        if not asked:
            return []
        msg = engineer_turn(rnd, "questions", sorted({frm for frm, _ in asked}), questions=asked)
        return [msg] if msg else []
    for r in range(rounds):
        qs = questions_in(new)
        if not qs or out_of_budget():
            break
        new = engineer_answers(qs, 2 + r)
        targets = sorted(qs)
        if targets:
            with ThreadPoolExecutor(max_workers=max(1, min(parallel, len(targets)))) as pool:
                new += list(pool.map(lambda t: answer(t, qs, 2 + r), targets))
    # a question or a DISPUTE still open to the code basis gets one more look-up post, so that nobody is left with a
    # recollection where the code text was in reach
    still_open = questions_in(new) if stamped else {}
    if CODE_BASIS_ID in still_open and not out_of_budget():
        answer(CODE_BASIS_ID, still_open, next_round())
    if "questions" in points:  # questions to the engineer asked in the last round
        engineer_answers(questions_in(new), next_round())

    # 5. the checker sends wrong parts back to their owners, then writes the answer that is graded
    final = None
    for cycle in range(revisions):
        if out_of_budget():
            break
        text = ask(CHECKER_ROLE.format(then=CHECKER_SEND_BACK.format(roster=roster))
                   + (read + CHECKER_STAMPS_SEND_BACK if stamped else "") + eng, CHECKER_ID, "check", final=True)
        fixes = {}
        for target, fix in REVISE_RE.findall(text):
            if target.lower() in ids and target.lower() != ENGINEER_ID:
                fixes.setdefault(target.lower(), []).append(fix.strip())
        if not fixes and not REVISE_RE.search(text):
            final = text  # nothing to fix: this is the answer
            break
        if not fixes:
            break  # it sent parts back to agents that are not on the team: ask once more for the answer itself
        say(next_round(), CHECKER_ID, text, "review", to=sorted(fixes))
        if out_of_budget():
            break
        rnd = next_round()

        def revise(t, rnd=rnd, fixes=fixes):
            role = REVISION_ROLE.format(id=t, fixes="\n".join("- " + x for x in fixes[t]))
            if t == CODE_BASIS_ID:
                return basis_says(rnd, role + "\nYour part: the code basis." + eng, "revision", to=[CHECKER_ID])
            out = ask(role + f"\nYour part: {role_of[t]['member']}." + read + eng, t, "revision")
            return say(rnd, t, out, "revision", to=[CHECKER_ID])
        with ThreadPoolExecutor(max_workers=max(1, min(parallel, len(fixes)))) as pool:
            list(pool.map(revise, sorted(fixes)))
    if final is None:
        final = ask(CHECKER_ROLE.format(then=CHECKER_FINAL) + (read + CHECKER_STAMPS_FINAL if stamped else "") + eng,
                    CHECKER_ID, "final", final=True)
    # the engineer signs the answer off, or comments on it and the checker writes it again
    if "signoff" in points:
        rnd = next_round()
        # the draft stays out of the agents' view unless the engineer comments on it
        draft = say(rnd, CHECKER_ID, final, "draft", to=[ENGINEER_ID], extra={"hidden": True})
        if engineer_turn(rnd, "signoff", [CHECKER_ID], draft=final):
            with lock:
                draft.pop("hidden", None)
            final = ask(CHECKER_ROLE.format(then=CHECKER_AFTER_SIGNOFF) + (read + CHECKER_STAMPS_FINAL if stamped else "")
                        + eng, CHECKER_ID, "final", final=True)
    say(next_round(), CHECKER_ID, final, "final")
    sent_back = sum(1 for m in channel if m["kind"] == "revision")
    eng_posts = sum(1 for m in channel if m["from"] == ENGINEER_ID)
    posts = sum(1 for m in channel if not m.get("hidden"))
    note = (f"team of {len(agents)} agents + code basis + checker, {posts} posts, {calls[0]} model calls"
            + (", code library on the code basis only" if stamped else "")
            + (f", {sent_back} part(s) sent back and revised" if sent_back else "")
            + (f", engineer of record in the channel ({eng_posts} post(s))" if engineer else "")
            + (", stopped early at the budget" if stopped else ""))
    return final, usage, trace, note, channel, agents


# ---------------- the channel as a page ----------------

COLORS = ["#2f6f62", "#7a4fb0", "#b5562e", "#2f5d8a", "#8a6d1f", "#a03f6b", "#3f7f2f", "#5a5f6b"]


def _initials(who):
    parts = [p for p in re.split(r"[-_]", who) if p]
    return ("".join(p[0] for p in parts[:2]) or who[:2]).upper()


def _fmt(text):
    t = html.escape(text)
    t = re.sub(r"^(\s*\**(?:ASK|REVISE|DISPUTE)\**\s+@[A-Za-z0-9_\-]+.*)$", r'<span class="ask">\1</span>', t, flags=re.M)
    t = re.sub(r"(\[(?:LOOKED-UP|NOT-FOUND)[^\]\n]*\])", r'<span class="st read">\1</span>', t)
    t = re.sub(r"(\[(?:FROM-MEMORY|UNCONFIRMED)[^\]\n]*\])", r'<span class="st recall">\1</span>', t)
    t = re.sub(r"(@[A-Za-z0-9_\-]+)", r'<span class="at">\1</span>', t)
    return t


def render_html(channel, title, subtitle=""):
    """A self-contained chat-style page of one team trial: who posted what, in order, with @mentions marked. The
    engineer's turns without a comment show as notes; a draft answer nobody commented on is left out."""
    channel = [m for m in channel if not (m.get("hidden") and not m.get("silent"))]
    who = []
    for m in channel:
        if m["from"] not in who:
            who.append(m["from"])
    color = {w: COLORS[i % len(COLORS)] for i, w in enumerate(who)}
    kinds = {"basis": "code basis", "plan": "plan", "findings": "findings", "answer": "answer",
             "review": "sent back", "revision": "revision", "note": "note", "final": "final answer",
             "engineer": "engineer of record", "draft": "draft answer"}
    rows = []
    for m in channel:
        c = color[m["from"]]
        to = (" → " + ", ".join("@" + t for t in m["to"])) if m.get("to") else ""
        took = f" · {m['point']} point, {m['seconds']:.0f} s" if m.get("point") and m.get("seconds") is not None else ""
        rows.append(
            f'<article class="msg{" final" if m["kind"] == "final" else ""}{" human" if m["from"] == ENGINEER_ID else ""}">'
            f'<div class="av" style="background:{c}">{_initials(m["from"])}</div>'
            f'<div class="body"><header><b>@{html.escape(m["from"])}</b>'
            f'<span class="meta">{kinds.get(m["kind"], m["kind"])} · round {m["round"]}{html.escape(to + took)}</span>'
            f'</header><pre>{_fmt(m["text"])}</pre></div></article>')
    members = "".join(f'<li><span class="dot" style="background:{color[w]}"></span>@{html.escape(w)}</li>' for w in who)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{html.escape(title)}</title>
<style>
:root {{ --bg:#f7f6f3; --panel:#ffffff; --ink:#1f2328; --muted:#5d6470; --line:#e2dfd8; --side:#22313f; --sideink:#e8edf2;
  --ask:#fff4d6; --askink:#6b4e00; --at:#1d5fa8; --final:#eef6f1; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#15181c; --panel:#1d2126; --ink:#e6e8eb; --muted:#9aa3ad; --line:#2c3239;
  --side:#0f1418; --sideink:#cfd8e0; --ask:#3a3020; --askink:#f1d38a; --at:#7fb0ea; --final:#1d2a23; }} }}
* {{ box-sizing:border-box }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:14px/1.45 -apple-system, "Segoe UI", Inter, sans-serif; }}
.wrap {{ display:flex; min-height:100vh }}
aside {{ width:230px; flex:none; background:var(--side); color:var(--sideink); padding:20px 16px }}
aside h1 {{ font-size:15px; margin:0 0 4px }} aside p {{ margin:0 0 16px; opacity:.75; font-size:12px }}
aside ul {{ list-style:none; padding:0; margin:0 }} aside li {{ display:flex; gap:8px; align-items:center; padding:3px 0; font-size:13px }}
.dot {{ width:9px; height:9px; border-radius:50% }}
main {{ flex:1; min-width:0; padding:20px max(16px, 3vw) }}
main > h2 {{ margin:0 0 4px; font-size:18px }} main > p {{ margin:0 0 18px; color:var(--muted) }}
.msg {{ display:flex; gap:12px; background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:12px 14px; margin-bottom:10px }}
.msg.final {{ background:var(--final) }} .msg.human {{ border:2px solid var(--askink) }}
.av {{ width:36px; height:36px; flex:none; border-radius:8px; color:#fff; display:flex; align-items:center; justify-content:center; font-weight:700; font-size:12px }}
.body {{ min-width:0; flex:1 }} header {{ display:flex; flex-wrap:wrap; gap:8px; align-items:baseline }}
.meta {{ color:var(--muted); font-size:12px }}
pre {{ white-space:pre-wrap; word-wrap:break-word; margin:6px 0 0; font:13px/1.5 ui-monospace, Menlo, Consolas, monospace }}
.ask {{ background:var(--ask); color:var(--askink); border-radius:4px; padding:0 3px }} .at {{ color:var(--at); font-weight:600 }}
.st {{ border-radius:4px; padding:0 3px; font-weight:600 }} .read {{ background:var(--final) }} .recall {{ background:var(--ask); color:var(--askink) }}
@media (max-width:700px) {{ .wrap {{ display:block }} aside {{ width:auto }} }}
</style></head><body><div class="wrap">
<aside><h1>#review</h1><p>{html.escape(title)}</p><ul>{members}</ul></aside>
<main><h2>{html.escape(title)}</h2><p>{html.escape(subtitle)}</p>{''.join(rows)}</main></div></body></html>"""
