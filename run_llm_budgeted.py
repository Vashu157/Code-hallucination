"""
run_llm_budgeted.py — run every LLM detector over every sample within Gemini's free-tier limits.

Works through a priority plan of (detector, sample set) steps, one request at a time:

  1. dyn_llm   on gold   (150)   SDHD Algorithm 3: the paper's method, needed for the main table
  2. selfcheck on gold   (150)   baseline
  3. sac3      on gold   (150)   baseline
  4. dyn_llm   on all    (1,626) Algorithm 3 on the whole pool (gold items are reused)
  5. selfcheck on all, 6. sac3 on all      (only with --baselines-on-pool: ~11 calls/sample)

Default model: gemini-3.5-flash-lite (paced at 10/min; daily limit learned from the API).
Gemma 4 31B (free: 30/min, 14,400/day) when Google has capacity for it:
  python run_llm_budgeted.py --model gemma-4-31b-it --rpm 25 --rpd 13500 Local alternative, no limits:
  python run_llm_budgeted.py --provider ollama --model qwen3 --rpm 0 --rpd 0

Limits it respects (Gemini API, per project):
  * requests/minute  : --rpm (default 25), client-side spacing + the API's own retry-after on 429
  * requests/day     : --rpd if you know it (AI Studio > Rate limits); otherwise it is learned
                       from the first daily-quota 429. When the day's budget is used, the run
                       sleeps until the quota resets at midnight Pacific time and continues.
  * 503 "high demand": exponential back-off; after repeated failures the step pauses 5 min.
Every response is cached (cache/llm/), every finished sample is appended to
results/study/raw_<model>/<detector>__<set>.jsonl, so the run can be stopped and restarted at any time
without losing or repeating work.

Usage
  python run_llm_budgeted.py                       # gold first, then Algorithm 3 on the pool
  python run_llm_budgeted.py --model gemini-3.5-flash-lite --rpm 10 --rpd 0   # another model
  python run_llm_budgeted.py --status              # progress, budget used today, ETA
  python run_llm_budgeted.py --baselines-on-pool   # also SelfCheck/SAC3 on all 1,626 (slow)
Detached on Windows (survives closing the terminal):
  .\\run_llm_budgeted.ps1
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from argparse import Namespace
from pathlib import Path

ROOT = Path(__file__).parent
CALLS_PER_SAMPLE = {"dyn_llm": 2.3, "selfcheck": 5.0, "sac3": 6.0}  # measured averages (live requests)


def plan(baselines_on_pool: bool):
    steps = [("dyn_llm", "gold"), ("selfcheck", "gold"), ("sac3", "gold"), ("dyn_llm", "all")]
    if baselines_on_pool:
        steps += [("selfcheck", "all"), ("sac3", "all")]
    return steps


def progress(steps):
    import run_study as rs

    samples, gold = rs.load_samples(), rs.load_gold()
    rows = []
    for det, set_name in steps:
        uids = rs.eval_set(set_name, samples, gold)
        have = rs.load_raw(det, set_name)
        done = sum(1 for u in uids if u in have)
        rows.append((det, set_name, done, len(uids)))
    return rows


def pidfile() -> Path:
    import run_study as rs

    return ROOT / "results" / "study" / f"llm_runner_{rs.model_slug()}.pid"  # one runner per model


def running_pid():
    """PID of a live runner, or None (stale pid files are ignored)."""
    try:
        import psutil

        pid = int(pidfile().read_text().split()[0])
        p = psutil.Process(pid)
        return pid if "run_llm_budgeted" in " ".join(p.cmdline()) else None
    except Exception:
        return None


def show_status(steps, rpd_hint: int):
    import llm_client

    rows = progress(steps)
    b = llm_client.BUDGET.status()
    rpd = b["limit"] or rpd_hint
    pid = running_pid()
    print(f"runner: {'RUNNING (pid %d)' % pid if pid else 'NOT running - start it with: python run_llm_budgeted.py'}")
    print(f"model: {llm_client.PROVIDER}:{llm_client.DEFAULT_MODEL}")
    print(f"budget today ({b['pt_date']} PT): {b['calls']} requests used; daily limit "
          f"{b['limit'] or 'unknown (learned from the first daily-quota 429)'}")
    left_calls = 0.0
    for det, s, done, n in rows:
        need = (n - done) * CALLS_PER_SAMPLE[det]
        left_calls += need
        print(f"  {det:9s} on {s:4s}: {done:5d}/{n:<5d}  ~{need:,.0f} requests left")
    if rpd:
        print(f"ETA at {rpd} requests/day: ~{left_calls / rpd:.1f} days")
    else:
        print(f"~{left_calls:,.0f} requests left in total")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rpm", type=float, default=10.0, help="requests per minute (client-side pacing)")
    ap.add_argument("--rpd", type=int, default=0, help="requests per day; 0 = learn from the API")
    ap.add_argument("--provider", default=os.environ.get("LLM_PROVIDER", "gemini"))
    ap.add_argument("--model", default=os.environ.get("LLM_MODEL", "gemini-3.5-flash-lite"))
    ap.add_argument("--baselines-on-pool", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--gold-only", action="store_true", help="only the three detectors on the 150 gold items")
    ap.add_argument("--heldout", action="store_true",
                    help="the three gold steps, then Algorithm 3 on the frozen random 400 non-gold items")
    ap.add_argument("--steps", default="",
                    help="explicit plan, overriding the others, e.g. 'dyn_llm:heldout400,dyn_llm:gold'")
    args = ap.parse_args()

    # llm_client reads these at import time
    os.environ["LLM_PROVIDER"] = args.provider
    os.environ["LLM_MODEL"] = args.model
    os.environ["LLM_RPM"] = str(args.rpm if args.rpm > 0 else 100000)
    if args.rpd:
        os.environ["LLM_RPD"] = str(args.rpd)
    os.environ["LLM_WAIT_FOR_RESET"] = "1"
    os.environ.pop("LLM_OFFLINE", None)

    import llm_client
    import run_study as rs

    steps = plan(args.baselines_on_pool)
    if args.gold_only or args.heldout:
        steps = steps[:3]
    if args.heldout:
        steps.append(("dyn_llm", "heldout400"))
    if args.steps:
        steps = [tuple(s.split(":")) for s in args.steps.split(",") if s.strip()]
    if args.status:
        show_status(steps, args.rpd)
        return
    if running_pid():
        sys.exit(f"A runner is already going (pid {running_pid()}); not starting a second one. "
                 "Check it with: python run_llm_budgeted.py --status")
    pidfile().parent.mkdir(parents=True, exist_ok=True)
    pidfile().write_text(str(os.getpid()))
    if not llm_client.available():
        sys.exit("No API key: put GEMINI_API_KEY (or GOOGLE_API_KEY) in .env")

    print(f"[budgeted] {time.strftime('%Y-%m-%d %H:%M')}  model {llm_client.PROVIDER}:{llm_client.DEFAULT_MODEL}  "
          f"rpm={args.rpm} rpd={args.rpd or 'auto'}", flush=True)
    show_status(steps, args.rpd)
    for det, set_name in steps:
        stuck_rounds = 0
        while True:
            (_, _, done, n), = progress([(det, set_name)])
            if done >= n:
                print(f"[budgeted] {det} on {set_name}: complete ({n})", flush=True)
                break
            print(f"[budgeted] {time.strftime('%H:%M')} {det} on {set_name}: {done}/{n} done, running the rest",
                  flush=True)
            try:
                rs.cmd_run(Namespace(detectors=det, set=set_name, workers=1, limit=0))
            except Exception as e:  # never let one bad sample kill a multi-day run
                print(f"[budgeted] step error {type(e).__name__}: {str(e)[:200]}", flush=True)
            (_, _, after, _), = progress([(det, set_name)])
            if after < n:
                # stopped early: repeated 503s / unavailable model / errors on some samples
                stuck = after == done
                stuck_rounds = stuck_rounds + 1 if stuck else 0
                if stuck_rounds >= 4:  # the remaining samples fail deterministically: move on
                    print(f"[budgeted] {det} on {set_name}: no progress in 4 attempts, skipping "
                          f"{n - after} sample(s) (see errors above)", flush=True)
                    break
                print(f"[budgeted] {det} on {set_name}: {after}/{n}; pausing {'15' if stuck else '5'} min", flush=True)
                time.sleep(900 if stuck else 300)
    print(f"[budgeted] all steps complete {time.strftime('%Y-%m-%d %H:%M')}", flush=True)
    rs_report = ROOT / "run_study.py"
    import subprocess

    subprocess.run([sys.executable, str(rs_report), "report", "--llm-model", args.model], cwd=ROOT)
    (ROOT / "results" / "study" / "LLM_BUDGETED_DONE.txt").write_text(time.strftime("%Y-%m-%d %H:%M"), encoding="utf-8")


if __name__ == "__main__":
    main()
