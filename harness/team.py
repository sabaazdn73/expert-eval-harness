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
"""
import html
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor

from harness import api

CODE_BASIS_ID = "code-basis"
LEAD_ID = "lead"
CHECKER_ID = "checker"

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

ASK_RE = re.compile(r"^\s*\**ASK\**\s+@([A-Za-z0-9_\-]+)\s*:?\s*(.+)$", re.M)
REVISE_RE = re.compile(r"^\s*\**REVISE\**\s+@([A-Za-z0-9_\-]+)\s*:?\s*(.+)$", re.M)
DISPUTE_RE = re.compile(r"^\s*\**DISPUTE\**\s+@([A-Za-z0-9_\-]+)\s*:?\s*(.+)$", re.M)
STAMP_RE = re.compile(r"\[\s*(LOOKED[- ]UP|FROM[- ]MEMORY|NOT[- ]FOUND)\b\s*:?\s*([^\]\n]*)\]", re.I)
PAGE_RE = re.compile(r"(?:^|[\s,;(])p(?:age|p)?\.?\s*(\d+)(?:\s*[-\u2013]\s*(\d+))?", re.I)
MSG_CAP = 8000  # characters of one post shown to the other agents (the full post is saved)


def call_count(max_agents, rounds, revisions=1, basis_library=False):
    """Model calls in one team trial at most: code basis, lead, the members, then per round of questions and per cycle
    of revisions one call for each agent that can be asked (the members and the code basis), and the checker once per
    cycle plus once for the answer. Most trials use fewer: only the agents that are asked or sent back are called.
    basis_library: one more, the code basis's look-up post for what is still open to it after the rounds."""
    return 3 + max_agents + (rounds + revisions) * (max_agents + 1) + revisions + (1 if basis_library else 0)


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
    if not channel:
        return "<channel>\n(no posts yet)\n</channel>"
    out = []
    for m in channel:
        t = m["text"] if len(m["text"]) <= cap else m["text"][:cap] + f"\n[... {len(m['text']) - cap} characters cut]"
        out.append(f"--- post {m['n']} · round {m['round']} · {m['kind']} · from @{m['from']}"
                   + (f" to @{', @'.join(m['to'])}" if m.get("to") else "") + f" ---\n{t}")
    return "<channel>\n" + "\n\n".join(out) + "\n</channel>"


def run_team(task, content, solve, max_agents=4, rounds=1, parallel=4, on_event=None, revisions=1, wrap_up=None,
             basis_lookups=None):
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
    stamp rules in the module docstring."""
    channel, agents = [], []
    try:
        return _run_team(task, content, solve, max_agents, rounds, parallel, on_event, revisions, wrap_up, channel,
                         agents, basis_lookups)
    except Exception as e:
        try:
            e.team_channel, e.team_agents = list(channel), list(agents)
        except Exception:
            pass
        raise


def _run_team(task, content, solve, max_agents, rounds, parallel, on_event, revisions, wrap_up, channel, agents,
              basis_lookups):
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

    def say(rnd, who, text, kind, to=None, stamps=None):
        if to is None:  # a post is addressed to the agents its ASK lines name (with stamps, its DISPUTE lines too)
            to = sorted({t.lower() for t, _ in lines_to(text) if t.lower() in ids and t.lower() != who})
        with lock:
            msg = {"n": len(channel) + 1, "round": rnd, "from": who, "to": to, "kind": kind, "text": text.strip()}
            if stamps:
                msg["stamps"] = stamps
            channel.append(msg)
        emit({"type": "post", "msg": dict(msg)})
        return msg

    def basis_says(rnd, role_text, kind, to=None):
        """A post by the code-basis engineer; with the library, its stamps are checked before anyone reads it."""
        if not stamped:
            return say(rnd, CODE_BASIS_ID, ask(role_text, CODE_BASIS_ID, kind), kind, to)
        text, u = call(role_text + BASIS_LIBRARY.format(n=basis_lookups), CODE_BASIS_ID, kind)
        text, report = check_stamps(text, u.get("library_seen"), basis_lookups)
        return say(rnd, CODE_BASIS_ID, text, kind, to, stamps=report)

    # 1. code basis, 2. plan
    basis_says(0, CODE_BASIS_ROLE, "basis")
    plan_text = ask(LEAD_ROLE.format(n=max_agents), LEAD_ID, "plan")
    parsed, cross = _parse_plan(plan_text, max_agents)
    agents.extend(parsed)
    ids.update([a["id"] for a in agents] + [CODE_BASIS_ID])
    emit({"type": "plan", "agents": agents})
    roster = ", ".join(["@" + CODE_BASIS_ID] + ["@" + a["id"] for a in agents])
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
        text = ask(MEMBER_ROLE.format(id=a["id"], member=a["member"], scope=a["scope"], roster=roster) + act,
                   a["id"], "findings")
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
                              "code.", "answer", to)
        return say(rnd, t, ask(role + f"\nYour part: {role_of[t]['member']}." + act, t, "answer"), "answer", to)
    for r in range(rounds):
        qs = questions_in(new)
        if not qs or out_of_budget():
            break
        targets = sorted(qs)
        with ThreadPoolExecutor(max_workers=max(1, min(parallel, len(targets)))) as pool:
            new = list(pool.map(lambda t: answer(t, qs, 2 + r), targets))
    # a question or a DISPUTE still open to the code basis gets one more look-up post, so that nobody is left with a
    # recollection where the code text was in reach
    still_open = questions_in(new) if stamped else {}
    if CODE_BASIS_ID in still_open and not out_of_budget():
        answer(CODE_BASIS_ID, still_open, next_round())

    # 5. the checker sends wrong parts back to their owners, then writes the answer that is graded
    final = None
    for cycle in range(revisions):
        if out_of_budget():
            break
        text = ask(CHECKER_ROLE.format(then=CHECKER_SEND_BACK.format(roster=roster))
                   + (read + CHECKER_STAMPS_SEND_BACK if stamped else ""), CHECKER_ID, "check", final=True)
        fixes = {}
        for target, fix in REVISE_RE.findall(text):
            if target.lower() in ids:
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
                return basis_says(rnd, role + "\nYour part: the code basis.", "revision", to=[CHECKER_ID])
            out = ask(role + f"\nYour part: {role_of[t]['member']}." + read, t, "revision")
            return say(rnd, t, out, "revision", to=[CHECKER_ID])
        with ThreadPoolExecutor(max_workers=max(1, min(parallel, len(fixes)))) as pool:
            list(pool.map(revise, sorted(fixes)))
    if final is None:
        final = ask(CHECKER_ROLE.format(then=CHECKER_FINAL) + (read + CHECKER_STAMPS_FINAL if stamped else ""),
                    CHECKER_ID, "final", final=True)
    say(next_round(), CHECKER_ID, final, "final")
    sent_back = sum(1 for m in channel if m["kind"] == "revision")
    note = (f"team of {len(agents)} agents + code basis + checker, {len(channel)} posts, {calls[0]} model calls"
            + (", code library on the code basis only" if stamped else "")
            + (f", {sent_back} part(s) sent back and revised" if sent_back else "")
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
    """A self-contained chat-style page of one team trial: who posted what, in order, with @mentions marked."""
    who = []
    for m in channel:
        if m["from"] not in who:
            who.append(m["from"])
    color = {w: COLORS[i % len(COLORS)] for i, w in enumerate(who)}
    kinds = {"basis": "code basis", "plan": "plan", "findings": "findings", "answer": "answer",
             "review": "sent back", "revision": "revision", "note": "note", "final": "final answer"}
    rows = []
    for m in channel:
        c = color[m["from"]]
        to = (" → " + ", ".join("@" + t for t in m["to"])) if m.get("to") else ""
        rows.append(
            f'<article class="msg{" final" if m["kind"] == "final" else ""}">'
            f'<div class="av" style="background:{c}">{_initials(m["from"])}</div>'
            f'<div class="body"><header><b>@{html.escape(m["from"])}</b>'
            f'<span class="meta">{kinds.get(m["kind"], m["kind"])} · round {m["round"]}{html.escape(to)}</span></header>'
            f'<pre>{_fmt(m["text"])}</pre></div></article>')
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
.msg.final {{ background:var(--final) }}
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
