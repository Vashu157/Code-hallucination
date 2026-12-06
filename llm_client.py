"""
llm_client.py — the single gateway for every LLM call in the study.

Design goals
------------
* Keys come ONLY from the environment / local .env. No fallback key.
* Two providers: Gemini (GOOGLE_API_KEY or GEMINI_API_KEY) and Groq (GROQ_API_KEY,
  OpenAI-style chat API). LLM_PROVIDER picks one; default = gemini if its key is set.
* Every response is cached on disk (cache/llm/<sha256>.json), keyed on
  (model, prompt, temperature, candidate_count, json_mode, salt). Re-running an
  experiment costs zero API calls and is bit-for-bit reproducible.
* Free-tier friendly: client-side rate limit (LLM_RPM, default 8 requests/min)
  plus exponential back-off on 429 / RESOURCE_EXHAUSTED.
* If no key is configured, `available()` is False and callers must degrade
  explicitly (they never silently fake LLM output).

Env vars
--------
GOOGLE_API_KEY / GEMINI_API_KEY   Gemini key
GROQ_API_KEY     Groq key;  GROQ_MODEL default "llama-3.3-70b-versatile"
LLM_PROVIDER     gemini | groq | ollama  (default: gemini if a Gemini key is set, else groq)
                 ollama = local server (OLLAMA_HOST, default http://localhost:11434), no key, no limits
LLM_MODEL        overrides the model (default "gemini-3.5-flash-lite" / GROQ_MODEL)
LLM_RPM          default 8
LLM_OFFLINE=1    serve from cache only; a cache miss raises LLMUnavailable
LLM_RPD          daily request budget (0 = unknown: learn it from the API's daily-quota 429)
LLM_WAIT_FOR_RESET=1  on a daily-quota stop, sleep until the quota resets (midnight Pacific)
                 and carry on, instead of raising LLMUnavailable (used by run_llm_budgeted.py)
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any, List, Optional

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover
    pass

CACHE_DIR = Path(__file__).parent / "cache" / "llm"


def _gemini_key() -> Optional[str]:
    return (os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY") or "").strip() or None


def _groq_key() -> Optional[str]:
    return (os.environ.get("GROQ_API_KEY") or "").strip() or None


PROVIDER = (os.environ.get("LLM_PROVIDER") or ("gemini" if _gemini_key() else "groq" if _groq_key() else "gemini")).lower()
DEFAULT_MODEL = os.environ.get("LLM_MODEL") or (
    os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile") if PROVIDER == "groq"
    else os.environ.get("OLLAMA_MODEL", "qwen3") if PROVIDER == "ollama" else "gemini-3.5-flash-lite")


class LLMUnavailable(RuntimeError):
    """Raised when a live call is needed but no key is configured (or offline mode)."""


class _RateLimiter:
    def __init__(self, rpm: float):
        self.min_interval = 60.0 / max(rpm, 0.1)
        self._last = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            sleep_for = self._last + self.min_interval - now
            if sleep_for > 0:
                time.sleep(sleep_for)
            self._last = time.monotonic()


_limiter = _RateLimiter(float(os.environ.get("LLM_RPM", "8")))


def _pt_now():
    try:
        from zoneinfo import ZoneInfo

        return __import__("datetime").datetime.now(ZoneInfo("America/Los_Angeles"))
    except Exception:  # no tz database: Pacific Standard Time is UTC-8
        import datetime as _dt

        return _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=-8)))


class _DailyBudget:
    """Counts live requests per Pacific-time day (Gemini RPD resets at midnight PT), persisted
    in cache/llm_budget.json so several processes / restarts share one count."""

    def __init__(self, model: str):
        self._lock = threading.Lock()
        # quotas are per model, so is the counter
        self.PATH = Path(__file__).parent / "cache" / f"llm_budget_{re.sub(r'[^A-Za-z0-9.-]+', '_', model)}.json"

    def _load(self) -> dict:
        today = _pt_now().date().isoformat()
        try:
            st = json.loads(self.PATH.read_text(encoding="utf-8"))
        except Exception:
            st = {}
        if st.get("pt_date") != today:
            st = {"pt_date": today, "calls": 0, "observed_rpd": st.get("observed_rpd")}
        return st

    def _save(self, st: dict) -> None:
        self.PATH.parent.mkdir(parents=True, exist_ok=True)
        self.PATH.write_text(json.dumps(st), encoding="utf-8")

    def limit(self, st: dict) -> int:
        env = int(os.environ.get("LLM_RPD", "0") or 0)
        obs = st.get("observed_rpd") or 0
        # leave a 5% margin under a limit learned from the API
        return env or (int(obs * 0.95) if obs else 0)

    def acquire(self) -> None:
        while True:
            with self._lock:
                st = self._load()
                lim = self.limit(st)
                if not lim or st["calls"] < lim:
                    st["calls"] += 1
                    self._save(st)
                    return
            if os.environ.get("LLM_WAIT_FOR_RESET") != "1":
                raise LLMUnavailable(f"daily budget of {lim} requests used ({st['pt_date']} PT)")
            sleep_until_reset(f"daily budget of {lim} requests used")

    def refund(self) -> None:
        """A request that never reached the API (no network) does not count against the quota."""
        with self._lock:
            st = self._load()
            st["calls"] = max(0, st["calls"] - 1)
            self._save(st)

    def exhausted(self, observed: Optional[int]) -> None:
        with self._lock:
            st = self._load()
            if observed:
                st["observed_rpd"] = observed
            st["calls"] = max(st["calls"], self.limit(st) or st["calls"])
            st["exhausted"] = True
            self._save(st)

    def status(self) -> dict:
        with self._lock:
            st = self._load()
            return {**st, "limit": self.limit(st)}


_NET_MARKERS = ("getaddrinfo", "ConnectError", "ConnectTimeout", "Connection refused", "Connection reset",
                "WinError 10013", "WinError 10051", "WinError 10060", "WinError 10065", "Name or service not known",
                "Temporary failure in name resolution", "No route to host", "Network is unreachable")


def _is_network_error(e: Exception) -> bool:
    text = f"{type(e).__name__}: {e}"
    return any(m in text for m in _NET_MARKERS) and not any(k in text for k in ("429", "503", "RESOURCE_EXHAUSTED"))


def sleep_until_reset(why: str) -> None:
    import datetime as _dt

    now = _pt_now()
    nxt = (now + _dt.timedelta(days=1)).replace(hour=0, minute=2, second=0, microsecond=0)
    secs = (nxt - now).total_seconds()
    print(f"[llm] {why}; sleeping {secs/3600:.1f} h until the quota resets ({nxt:%Y-%m-%d %H:%M} PT)",
          file=sys.stderr, flush=True)
    time.sleep(max(60.0, secs))


BUDGET = _DailyBudget(f"{PROVIDER}_{DEFAULT_MODEL}")
_client = None
STATS = {"cache_hits": 0, "live_calls": 0, "failures": 0}


def available() -> bool:
    if PROVIDER == "ollama":
        return os.environ.get("LLM_OFFLINE") != "1"
    key = _groq_key() if PROVIDER == "groq" else _gemini_key()
    return bool(key) and os.environ.get("LLM_OFFLINE") != "1"


def _get_client():
    global _client
    if _client is None:
        if PROVIDER == "groq":
            if not _groq_key():
                raise LLMUnavailable("GROQ_API_KEY not set")
            from groq import Groq

            _client = Groq(api_key=_groq_key(), timeout=180.0)
        else:
            if not _gemini_key():
                raise LLMUnavailable("GOOGLE_API_KEY / GEMINI_API_KEY not set")
            from google import genai

            from google.genai import types as _t

            _client = genai.Client(api_key=_gemini_key(), http_options=_t.HttpOptions(timeout=180_000))
    return _client


def _call_once(model: str, prompt: str, temperature: float, candidate_count: int, json_mode: bool) -> List[str]:
    if PROVIDER == "ollama":
        import requests

        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        body = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False,
                "think": False,
                # no `format: json`: it forces an object, but the test/paraphrase prompts ask for
                # arrays. parse_json_loose() handles fences and surrounding text.
                "options": {"temperature": temperature, "num_predict": 2048, "num_ctx": 8192}}
        r = requests.post(f"{host}/api/chat", json=body, timeout=600)
        r.raise_for_status()
        return [r.json()["message"]["content"]]
    client = _get_client()
    if PROVIDER == "groq":
        # Groq: n must be 1, and json_object mode rejects top-level arrays -> parse loosely instead
        extra = {}
        if "gpt-oss" in model:
            # reasoning model: its hidden reasoning counts toward max_tokens, and Groq returns it
            # separately from the answer (message.reasoning), so only `content` is used below
            # Groq counts prompt + max_tokens against the 8,000 tokens/minute limit: stay under it
            budget = int(os.environ.get("GROQ_TPM", "8000")) - len(prompt) // 3 - 300
            extra = {"max_tokens": max(2048, min(8192, budget)),
                     "reasoning_effort": os.environ.get("GROQ_REASONING_EFFORT", "medium")}
        resp = client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": prompt}],
            temperature=temperature, **({"max_tokens": 2048} | extra))
        return [resp.choices[0].message.content or ""]
    from google.genai import types

    cfg = types.GenerateContentConfig(
        temperature=temperature,
        candidate_count=1,  # newer Gemini models reject >1; generate() pads with salted re-samples
        response_mime_type="application/json" if json_mode else None,
        max_output_tokens=8192,  # room for a thinking model's reasoning + the answer
    )
    resp = client.models.generate_content(model=model, contents=prompt, config=cfg)
    outs: List[str] = []
    for cand in resp.candidates or []:
        parts = getattr(cand.content, "parts", None) or []
        # thinking models (Gemma 4, Gemini 3.x) return their reasoning as `thought` parts: drop them
        answer = [p for p in parts if not getattr(p, "thought", False)]
        outs.append("".join(getattr(p, "text", "") or "" for p in (answer or parts)))
    return outs or [resp.text or ""]


def _retry_after(msg: str) -> Optional[float]:
    m = re.search(r"retry in ([\d.]+)s", msg) or re.search(r"retryDelay['\"]?: ?['\"]?(\d+)s", msg)
    if m:
        return float(m.group(1)) + 1
    m = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m)?([\d.]+)s", msg)  # groq: "try again in 7m12.5s"
    if m:
        h, mi, se = m.groups()
        return int(h or 0) * 3600 + int(mi or 0) * 60 + float(se) + 1
    return None


def _cache_key(payload: dict) -> str:
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def generate(
    prompt: str,
    *,
    model: Optional[str] = None,
    temperature: float = 0.0,
    candidate_count: int = 1,
    json_mode: bool = False,
    salt: str = "",
    max_retries: int = 6,
) -> List[str]:
    """Return a list of `candidate_count` text completions (cached)."""
    model = model or DEFAULT_MODEL
    payload = {
        "model": model,
        "prompt": prompt,
        "temperature": temperature,
        "n": candidate_count,
        "json": json_mode,
        "salt": salt,
    }
    key = _cache_key(payload)
    path = CACHE_DIR / f"{key}.json"
    if path.exists():
        STATS["cache_hits"] += 1
        return json.loads(path.read_text(encoding="utf-8"))["outputs"]

    if not available():
        raise LLMUnavailable("cache miss and no live LLM available")

    delay = 20.0
    last_err: Optional[Exception] = None
    attempt = 0
    while attempt < max_retries:
        attempt += 1
        BUDGET.acquire()
        _limiter.wait()
        try:
            outs = _call_once(model, prompt, temperature, candidate_count, json_mode)
            # Some models ignore candidate_count > 1; pad by re-sampling with a salt.
            while len(outs) < candidate_count:
                outs.extend(
                    generate(prompt, model=model, temperature=temperature, json_mode=json_mode,
                             salt=f"{salt}|pad{len(outs)}")
                )
            STATS["live_calls"] += 1
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"request": payload, "outputs": outs}, ensure_ascii=False), encoding="utf-8")
            return outs
        except Exception as e:  # rate limit / transient
            last_err = e
            msg = str(e)
            if _is_network_error(e):
                # never reached the API: give the request back to the daily budget and wait for the
                # network instead of failing the sample (a dropped Wi-Fi must not skip a whole step)
                BUDGET.refund()
                attempt -= 1
                print(f"[llm] network unavailable ({type(e).__name__}: {msg[:80]}); retrying in 60s",
                      file=sys.stderr, flush=True)
                time.sleep(60)
                continue
            if any(k in msg for k in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "500", "rate_limit", "Rate limit")):
                wait = _retry_after(msg) or delay
                if PROVIDER == "groq" and "(TPD)" in msg and _retry_after(msg):
                    # Groq's tokens-per-day limit is a rolling window and says exactly when tokens
                    # free up: wait that long instead of treating it as a request quota until midnight
                    BUDGET.refund()
                    print(f"[llm] Groq tokens/day limit: waiting {wait/60:.1f} min for the rolling window",
                          file=sys.stderr, flush=True)
                    time.sleep(wait + 5)
                    attempt -= 1
                    continue
                if "PerDay" in msg or "per day" in msg.lower() or "(TPD)" in msg or "(RPD)" in msg or wait > 600:
                    m = re.search(r"quotaValue['\"]?:\s*['\"]?(\d+)", msg) or re.search(r"[Ll]imit:? (\d+)", msg)
                    BUDGET.exhausted(int(m.group(1)) if m else None)
                    if os.environ.get("LLM_WAIT_FOR_RESET") == "1":
                        sleep_until_reset(f"daily quota hit (API limit {m.group(1) if m else '?'} requests/day)")
                        attempt = 0
                        continue
                    STATS["failures"] += 1
                    raise LLMUnavailable(f"daily quota exhausted: {msg[:300]}") from e
                print(f"[llm] {type(e).__name__}: retry in {min(wait, 120):.0f}s ({msg[:160]!r})", file=sys.stderr, flush=True)
                time.sleep(min(wait, 120))
                delay *= 1.7
                continue
            STATS["failures"] += 1
            raise
    STATS["failures"] += 1
    raise LLMUnavailable(f"giving up after {max_retries} retries: {last_err}")


def generate_json(prompt: str, **kw) -> Any:
    """Single JSON completion, parsed. Tolerates ```json fences."""
    text = generate(prompt, json_mode=True, **kw)[0]
    try:
        return parse_json_loose(text)
    except json.JSONDecodeError:
        # one fresh sample (the bad reply stays cached, so use a different cache key)
        kw["salt"] = kw.get("salt", "") + "|reparse"
        return parse_json_loose(generate(prompt, json_mode=True, **kw)[0])


def parse_json_loose(text: str) -> Any:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # last resort: outermost [...] or {...}
        for open_c, close_c in (("[", "]"), ("{", "}")):
            i, j = text.find(open_c), text.rfind(close_c)
            if i != -1 and j > i:
                for cand in (text[i : j + 1], _repair_pythonish_json(text[i : j + 1])):
                    try:
                        return json.loads(cand)
                    except json.JSONDecodeError:
                        continue
        # strings with unescaped code, one per line (SAC3 paraphrases, requirement-analysis lists),
        # alone or combined with Python literals
        for cand in (_repair_string_array(text), _repair_string_array(_repair_pythonish_json(text))):
            try:
                return json.loads(cand)
            except json.JSONDecodeError:
                continue
        raise


def _add_missing_commas(text: str) -> str:
    """A value line followed by a line that starts a new key / element needs a comma between them."""
    return re.sub(r'(["\d\]}el])[ \t]*\n(\s*["{\[])', r"\1,\n\2", text)


_BAD_ESCAPE = re.compile(r'\\(?![\\"/bfnrtu])')


def _repair_string_array(text: str) -> str:
    r"""Re-quote a JSON array whose elements are one string per line, written by a model that does not
    escape the code inside them: bare " quotes, \d or \' escapes, a missing closing quote, a missing ].
    Each element's text is kept as written; only its JSON quoting is redone."""
    out = []
    for line in text.strip().splitlines():
        st = line.strip()
        if st.startswith('"') and not _KV_LINE.match(line):
            body = st[1:]
            if body.endswith(","):
                body = body[:-1].rstrip()
            if body.endswith('"') and not body.endswith('\\"'):
                body = body[:-1]
            body = _BAD_ESCAPE.sub(r"\\\\", body)  # \d -> \\d, \' -> \\'
            body = re.sub(r'(?<!\\)"', r'\\"', body)  # bare " -> \"
            line = '"' + body + '",'
        out.append(line)
    joined = _add_missing_commas("\n".join(out).rstrip())
    if joined.lstrip().startswith("[") and not joined.endswith("]"):
        joined += "\n]"
    return re.sub(r",(\s*[\]}])", r"\1", joined)


def _strip_line_comments(text: str) -> str:
    """Drop // comments that are outside JSON strings."""
    out, in_str, esc, i = [], False, False, 0
    while i < len(text):
        c = text[i]
        if in_str:
            out.append(c)
            esc = (c == "\\") and not esc
            if c == '"' and not esc:
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif text.startswith("//", i):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


_KV_LINE = re.compile(r'^(\s*"[^"]+"\s*:\s*)(.+?)\s*(,?)\s*$')


def _repair_pythonish_json(text: str) -> str:
    """Small local models write Python inside JSON: `"expected": float('inf')`, `(50,)`, `None`,
    `"raises": ValueError`, `// comments`. The schema asks for Python expressions *as strings*, so a
    one-line value that is not valid JSON is kept verbatim as a JSON string (its meaning unchanged)."""
    lines = []
    for line in _strip_line_comments(text).splitlines():
        m = _KV_LINE.match(line)
        if m and not m.group(2).endswith(("[", "{")):
            val = m.group(2)
            try:
                json.loads(val)
            except json.JSONDecodeError:
                if val.endswith('"') and val.count('"') % 2 == 1:  # stray closing quote: (50,)"
                    val = val[:-1]
                if val.startswith('"') and val.count('"') % 2 == 1:  # stray opening quote: "(-1.0, 0.0)
                    val = val[1:]
                is_raises = m.group(1).strip().startswith('"raises"')
                line = m.group(1) + ("null" if is_raises and val in ("None", "False") else json.dumps(val)) + m.group(3)
        lines.append(line)
    return re.sub(r",(\s*[\]}])", r"\1", "\n".join(lines))


def extract_code(text: str) -> str:
    m = re.findall(r"```(?:python)?\s*(.*?)```", text, re.S)
    return (max(m, key=len) if m else text).strip()
