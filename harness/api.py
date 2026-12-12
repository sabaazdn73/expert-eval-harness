"""Minimal Claude Messages API client (standard library only), plus a mock model for offline tests."""
import base64
import json
import mimetypes
import os
import random
import re
import socket
import ssl
import time
import urllib.error
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"


class APIError(RuntimeError):
    pass


RETRY_CODES = (429, 500, 502, 503, 504, 529)
TRIES = 8


def _wait(attempt, headers=None):
    ra = headers.get("retry-after") if headers else None
    try:
        delay = float(ra) if ra else 0
    except ValueError:
        delay = 0
    time.sleep(max(delay, min(120, 5 * 2 ** attempt)) + random.uniform(0, 3))


def _key():
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise APIError("ANTHROPIC_API_KEY is not set. Export it in your own shell; never commit it.")
    return key


def file_block(path):
    """Turn a task file into a content block: text inline, PDFs as documents, images as images."""
    mime = mimetypes.guess_type(path)[0] or "text/plain"
    name = os.path.basename(path)
    if mime == "application/pdf":
        data = base64.b64encode(open(path, "rb").read()).decode()
        return {"type": "document", "source": {"type": "base64", "media_type": mime, "data": data}, "title": name}
    if mime in ("image/png", "image/jpeg", "image/gif", "image/webp"):
        data = base64.b64encode(open(path, "rb").read()).decode()
        return {"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}}
    text = open(path, encoding="utf-8").read()
    return {"type": "text", "text": f'<file name="{name}">\n{text}\n</file>'}


CACHE_1H = {"type": "ephemeral", "ttl": "1h"}


def with_cache_point(content, ttl=CACHE_1H):
    """Copy of content with a cache point on its last cacheable block, so the identical prefix
    (task files and prompt) is billed once per hour per model and read from the cache after that."""
    content = [dict(b) for b in content]
    for b in reversed(content):
        if b.get("type") in ("text", "document", "image"):
            b["cache_control"] = dict(ttl)
            break
    return content


def call(model, content, system=None, max_tokens=4000, temperature=None, effort=None, cache=True):
    """One streamed Messages API call with a single user message. Returns (text, usage dict with stop_reason).

    Thinking tokens count toward max_tokens on current models, so give a large max_tokens for hard tasks.
    temperature is sent only when given; newer models reject it, so it is dropped and retried.
    effort sets output_config.effort (low, medium, high, xhigh, max); None keeps the model's default."""
    if model.startswith("mock"):
        return mock_call(model, content)
    body = {"model": model, "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": with_cache_point(content) if cache else content}]}
    if temperature is not None:
        body["temperature"] = temperature
    if effort:
        body["output_config"] = {"effort": effort}
    if system:
        body["system"] = system
    res = _BATCHER.submit(body) if (_BATCHER and provider(model) == "anthropic") else create(body)
    text = "".join(b.get("text", "") for b in res.get("content", []) if b.get("type") == "text")
    return text, dict(res.get("usage", {}), stop_reason=res.get("stop_reason"))


_UPLOADS = None


def upload_file(path):
    """file_id for a local file, uploading it once: ids are kept in runs/.uploads.json by content hash,
    so the same file is not uploaded again on every run."""
    import hashlib, threading
    global _UPLOADS
    store = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "runs", ".uploads.json")
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    if _UPLOADS is None:
        try:
            _UPLOADS = json.load(open(store))
        except (OSError, ValueError):
            _UPLOADS = {}
    if digest in _UPLOADS:
        return _UPLOADS[digest]
    fid = _upload(path)
    _UPLOADS[digest] = fid
    os.makedirs(os.path.dirname(store), exist_ok=True)
    json.dump(_UPLOADS, open(store, "w"), indent=1)
    return fid


def _upload(path):
    import uuid
    boundary = uuid.uuid4().hex
    name = os.path.basename(path)
    mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
    data = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            f"Content-Type: {mime}\r\n\r\n").encode() + open(path, "rb").read() + f"\r\n--{boundary}--\r\n".encode()
    headers = {"x-api-key": _key(), "anthropic-version": API_VERSION,
               "content-type": f"multipart/form-data; boundary={boundary}"}
    req = urllib.request.Request(API_URL.replace("/messages", "/files"), data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read())["id"]
    except urllib.error.HTTPError as e:
        raise APIError(f"file upload failed, HTTP {e.code}: {e.read().decode(errors='replace')[:300]}")


class StreamCut(ConnectionError):
    """The stream ended before message_stop, or the API sent an overloaded/api_error event: retry the request."""


class BudgetExceeded(APIError):
    pass


# ---- cost meter (estimates, USD per million tokens; see the pricing page for the current figures) ----
PRICES = {  # model prefix: (input, output, cache-read multiplier)
    "claude-haiku-5-5": (0.10, 0.50, 0.10),
    "claude-sonnet-5-5": (2.0, 10.0, 0.05),
    "claude-opus-5-5": (4.0, 20.0, 0.05),
    "claude-fable-5-1": (10.0, 50.0, 0.025),
    # Gemini on Vertex AI (Agent Platform pricing page, global endpoint, Standard tier, checked 2026-11-02):
    # Argon introductory price ended 30 Nov 2026 (2 / 10 before); 3.8 Flash introductory until 31 Dec 2026 (then 1.5 / 7.5)
    "gemini-4-argon": (4.0, 20.0, 0.05),
    "gemini-3.8-flash": (0.75, 3.75, 0.1),
    "gemini-3.1-pro": (2.0, 12.0, 0.1),
    "gemini-3-flash": (0.5, 3.0, 0.1),
    "gemini-3.1-flash-lite": (0.25, 1.5, 0.1),
}


def provider(model):
    """Who bills a model: 'anthropic' (Claude Console), 'google' (Google Cloud Agent Platform) or 'mock'.
    The two are metered and budgeted separately, because they are paid from different accounts."""
    if model.startswith("mock"):
        return "mock"
    return "google" if model.startswith("gemini") else "anthropic"


PROVIDERS = ("anthropic", "google")
import threading as _threading
_METER = {"usd": {p: 0.0 for p in PROVIDERS}, "budget": {p: None for p in PROVIDERS}, "by_model": {}}
_METER_LOCK = _threading.Lock()
_UNPRICED = set()


def cost_of(model, u):
    p = next((v for k, v in PRICES.items() if model.startswith(k)), None)
    if not p:
        if not model.startswith("mock") and model not in _UNPRICED:
            _UNPRICED.add(model)
            print(f"note: no price for {model} in api.PRICES; its cost is not in the estimate or --budget", flush=True)
        return 0.0
    inp, out, rd = p
    prompt = sum((u.get(k, 0) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    if model.startswith("claude-haiku-5-5") and prompt > 100_000:  # Haiku 5.5 bills long prompts at 5x
        inp, out = inp * 5, out * 5
    cc = u.get("cache_creation") or {}
    w1h = cc.get("ephemeral_1h_input_tokens")
    w5m = cc.get("ephemeral_5m_input_tokens")
    if w1h is None and w5m is None:  # no breakdown: price every write at the 1-hour rate (the higher one)
        w1h, w5m = u.get("cache_creation_input_tokens", 0) or 0, 0
    tok = ((u.get("input_tokens", 0) or 0) * inp + (u.get("output_tokens", 0) or 0) * out
           + (u.get("cache_read_input_tokens", 0) or 0) * inp * rd + (w1h or 0) * inp * 2 + (w5m or 0) * inp * 1.25)
    return tok / 1e6


def set_budget(usd, prov="anthropic"):
    """Estimated USD after which no new trial starts that would spend on this provider's account."""
    _METER["budget"][prov] = usd


def reset_meter():
    with _METER_LOCK:
        _METER["usd"] = {p: 0.0 for p in PROVIDERS}
        _METER["budget"] = {p: None for p in PROVIDERS}
        _METER["by_model"] = {}


def add_spend(prov, usd):
    """Count spend from an earlier session of the same run (a resume), so the budget covers the whole run."""
    with _METER_LOCK:
        if prov in _METER["usd"]:
            _METER["usd"][prov] += usd


def spent():
    """(total USD over both providers, USD by model). Use spent_by_provider() for the two bills separately."""
    return sum(_METER["usd"].values()), dict(_METER["by_model"])


def spent_by_provider():
    return dict(_METER["usd"])


def _charge(model, usage, factor=1.0):
    c = cost_of(model, usage) * factor
    p = provider(model)
    with _METER_LOCK:
        if p in _METER["usd"]:
            _METER["usd"][p] += c
        _METER["by_model"][model] = _METER["by_model"].get(model, 0.0) + c


def check_budget(provs=PROVIDERS):
    """Raise BudgetExceeded if any of these providers has reached its budget (a trial checks the provider of the
    model under test and the providers of its graders, since grading spends too)."""
    for p in ([provs] if isinstance(provs, str) else provs):
        b = _METER["budget"].get(p)
        if b is not None and _METER["usd"].get(p, 0.0) >= b:
            name = {"anthropic": "Claude (Anthropic Console)", "google": "Gemini (Google Cloud)"}.get(p, p)
            raise BudgetExceeded(f"{name} budget of ${b:.2f} reached (estimated spend ${_METER['usd'][p]:.2f}); "
                                 "stopping new requests on that account")


def _assemble(r):
    """Rebuild a full Messages response (content blocks, usage, stop reason, container) from an SSE stream.
    Raises StreamCut if the stream ends before message_stop or carries a retryable error event."""
    msg, blocks, partial, stopped = {}, {}, {}, False
    for raw in r:
        line = raw.decode("utf-8", errors="replace").strip()
        if not line.startswith("data:"):
            continue
        ev = json.loads(line[5:].strip())
        t = ev.get("type")
        if t == "message_start":
            msg = ev["message"]
        elif t == "content_block_start":
            blocks[ev["index"]] = dict(ev["content_block"])
        elif t == "content_block_delta":
            b, d = blocks[ev["index"]], ev["delta"]
            dt = d.get("type")
            if dt == "text_delta":
                b["text"] = b.get("text", "") + d["text"]
            elif dt == "thinking_delta":
                b["thinking"] = b.get("thinking", "") + d["thinking"]
            elif dt == "signature_delta":
                b["signature"] = d["signature"]
            elif dt == "input_json_delta":
                partial[ev["index"]] = partial.get(ev["index"], "") + d.get("partial_json", "")
            elif dt == "citations_delta":
                b.setdefault("citations", []).append(d.get("citation"))
        elif t == "content_block_stop":
            i = ev["index"]
            if i in partial:
                blocks[i]["input"] = json.loads(partial.pop(i) or "{}")
        elif t == "message_delta":
            d = ev.get("delta", {})
            if d.get("stop_reason"):
                msg["stop_reason"] = d["stop_reason"]
            if d.get("container"):
                msg["container"] = d["container"]
            u = msg.setdefault("usage", {})
            u.update({k: v for k, v in ev.get("usage", {}).items() if v is not None})
        elif t == "message_stop":
            stopped = True
        elif t == "error":
            err = ev.get("error") or {}
            if err.get("type") in ("overloaded_error", "api_error", "rate_limit_error"):
                raise StreamCut(f"stream error: {err}")
            raise APIError(f"stream error: {err}")
    if not stopped:
        raise StreamCut("stream ended before message_stop")
    msg["content"] = [blocks[i] for i in sorted(blocks)]
    return msg


def create(body):
    """One streamed Messages API request with a raw body. Returns the assembled response dict.

    Streamed so that long turns (thinking plus tool calls) do not hit HTTP read timeouts. Retries rate limits,
    overloads, dropped connections and cut streams. Every completed response is charged to the cost meter, and
    no new trial starts once the --budget is reached (checked by the runner, so a trial already under way finishes)."""
    headers = {"x-api-key": _key(), "anthropic-version": API_VERSION, "content-type": "application/json"}
    body = dict(body, stream=True)
    for attempt in range(TRIES):
        req = urllib.request.Request(API_URL, data=json.dumps(body).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=600) as r:  # timeout between chunks
                msg = _assemble(r)
            _charge(body["model"], msg.get("usage", {}))
            return msg
        except urllib.error.HTTPError as e:
            raw = e.read().decode(errors="replace")
            if e.code == 400 and "temperature" in raw and "temperature" in body:
                body.pop("temperature")
                continue
            if e.code in RETRY_CODES and attempt < TRIES - 1:
                _wait(attempt, e.headers)
                continue
            raise APIError(f"HTTP {e.code}: {raw[:400]}")
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, ssl.SSLError, OSError) as e:
            if attempt < TRIES - 1:
                _wait(attempt)
                continue
            raise APIError(f"could not reach the API: {getattr(e, 'reason', e)}")
    raise APIError("gave up after repeated retries")


# ---- Message Batches API: half price for calls nobody is waiting on ----
BATCH_URL = API_URL + "/batches"
BATCH_DISCOUNT = 0.5  # batch usage is billed at half the standard price; it stacks with prompt caching
BATCH_MAX_REQUESTS = 100_000
BATCH_MAX_BYTES = 200 * 1024 * 1024  # the API's limit is 256 MB per batch; keep a margin
_BATCHER = None


class Batcher:
    """Sends the plain Messages calls that the run's threads make at about the same time as one Message Batch.

    Each calling thread waits for its own result. A batch goes out once no new call has arrived for `idle`
    seconds, so all model calls of a run leave together, and later all their grading calls. Results are matched
    by custom_id (they can come back in any order); a request that errored, expired or was canceled raises
    APIError in its own thread (not charged), and the others are unaffected. Only api.call() is batched:
    tool loops (code execution, the code library, the local sandbox) need a reply per turn and stay streamed."""

    def __init__(self, idle=20.0, poll=30.0, log=None):
        self.idle, self.poll = idle, poll
        self.log = log or (lambda m: print(m, flush=True))
        self.lock = _threading.Lock()
        self.pending, self.last, self.seq, self.flusher, self.ids = [], 0.0, 0, None, []

    def submit(self, body):
        slot = {"done": _threading.Event()}
        with self.lock:
            self.seq += 1
            cid = re.sub(r"[^a-zA-Z0-9_-]", "-", f"r{self.seq:05d}_{body['model']}")[:64]
            self.pending.append((cid, {k: v for k, v in body.items() if k != "stream"}, slot))
            self.last = time.monotonic()
            if self.flusher is None:
                self.flusher = _threading.Thread(target=self._flush_loop, daemon=True)
                self.flusher.start()
        slot["done"].wait()
        if "error" in slot:
            raise APIError(slot["error"])
        return slot["message"]

    def _flush_loop(self):
        while True:
            with self.lock:
                if not self.pending:
                    self.flusher = None
                    return
                wait = self.idle - (time.monotonic() - self.last)
                take = None
                if wait <= 0:
                    take, self.pending = self.pending, []
            if take is None:
                time.sleep(min(max(wait, 0.05), 1.0))
                continue
            chunk, size = [], 0
            for item in take:  # stay under the per-batch request and size limits
                n = len(json.dumps(item[1]))
                if chunk and (len(chunk) >= BATCH_MAX_REQUESTS or size + n > BATCH_MAX_BYTES):
                    _threading.Thread(target=self._run, args=(chunk,), daemon=True).start()
                    chunk, size = [], 0
                chunk.append(item)
                size += n
            _threading.Thread(target=self._run, args=(chunk,), daemon=True).start()

    def _run(self, chunk):
        try:
            b = _batch_request("POST", BATCH_URL, {"requests": [{"custom_id": c, "params": p} for c, p, _ in chunk]})
            with self.lock:
                self.ids.append(b["id"])
            self.log(f"batch {b['id']}: {len(chunk)} requests sent; checking every {self.poll:g} s "
                     "(most batches end within an hour, at most 24 h)")
            while b.get("processing_status") != "ended":
                time.sleep(self.poll)
                b = _batch_request("GET", f"{BATCH_URL}/{b['id']}")
            rc = b.get("request_counts") or {}
            self.log(f"batch {b['id']} ended: " + ", ".join(f"{k} {rc.get(k, 0)}" for k in
                                                             ("succeeded", "errored", "expired", "canceled")))
            results = {r.get("custom_id"): r.get("result") or {} for r in _batch_results(b["results_url"])}
            for cid, params, slot in chunk:
                res = results.get(cid) or {}
                kind = res.get("type")
                if kind == "succeeded":
                    msg = res["message"]
                    _charge(params["model"], msg.get("usage", {}), BATCH_DISCOUNT)
                    slot["message"] = msg
                elif kind == "errored":
                    err = res.get("error") or {}
                    err = err.get("error", err)
                    slot["error"] = f"batch request errored: {err.get('type')}: {str(err.get('message'))[:300]}"
                else:
                    slot["error"] = f"batch request {kind or 'missing from the results'} (not charged)"
        except Exception as e:
            for _, _, slot in chunk:
                slot.setdefault("error", f"batch failed: {type(e).__name__}: {str(e)[:300]}")
        finally:
            for _, _, slot in chunk:
                slot["done"].set()


def enable_batch(idle=20.0, poll=30.0, log=None):
    """Route api.call() for Claude models through the Message Batches API from now on."""
    global _BATCHER
    _BATCHER = Batcher(idle, poll, log)
    return _BATCHER


def disable_batch():
    global _BATCHER
    _BATCHER = None


def batch_ids():
    return list(_BATCHER.ids) if _BATCHER else []


def _batch_request(method, url, body=None):
    """Create (POST) or read (GET) a batch. A GET is retried on any failure. A POST is retried only when the API
    refused it (429, 5xx), never after a dropped connection, so a batch is not created and paid for twice."""
    headers = {"x-api-key": _key(), "anthropic-version": API_VERSION, "content-type": "application/json"}
    data = json.dumps(body).encode() if body is not None else None
    for attempt in range(TRIES):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            raw = e.read().decode(errors="replace")
            if e.code in RETRY_CODES and attempt < TRIES - 1:
                _wait(attempt, e.headers)
                continue
            raise APIError(f"batch {method} HTTP {e.code}: {raw[:400]}")
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, ssl.SSLError, OSError) as e:
            if method == "GET" and attempt < TRIES - 1:
                _wait(attempt)
                continue
            raise APIError(f"batch {method} could not reach the API: {getattr(e, 'reason', e)}")
    raise APIError("gave up after repeated retries")


def _batch_results(url):
    """The batch's results file: one JSON object per line, in any order."""
    headers = {"x-api-key": _key(), "anthropic-version": API_VERSION}
    for attempt in range(TRIES):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=600) as r:
                return [json.loads(line) for line in r.read().decode("utf-8").splitlines() if line.strip()]
        except urllib.error.HTTPError as e:
            if e.code in RETRY_CODES and attempt < TRIES - 1:
                _wait(attempt, e.headers)
                continue
            raise APIError(f"batch results HTTP {e.code}: {e.read().decode(errors='replace')[:400]}")
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, ssl.SSLError, OSError) as e:
            if attempt < TRIES - 1:
                _wait(attempt)
                continue
            raise APIError(f"batch results could not be read: {getattr(e, 'reason', e)}")
    raise APIError("gave up after repeated retries")


def mock_call(model, content):
    """Offline stand-in. mock-good answers from the task's mock_answer, mock-bad returns nonsense."""
    prompt = " ".join(b.get("text", "") for b in content if b.get("type") == "text")
    if "GRADER" in prompt:  # judge call
        verdict = "pass" if "MOCK_GOOD" in prompt else "fail"
        return json.dumps({"items": [{"id": "all", "verdict": verdict, "reason": "mock judge"}]}), {}
    marker = "<mock_answer>"
    if model == "mock-good" and marker in prompt:
        ans = prompt.split(marker, 1)[1].split("</mock_answer>", 1)[0]
        return "MOCK_GOOD reasoning.\n```json\n" + ans + "\n```", {"input_tokens": 0, "output_tokens": 0}
    return "MOCK_BAD.\n```json\n{}\n```", {"input_tokens": 0, "output_tokens": 0}
