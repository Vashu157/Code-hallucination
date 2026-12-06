"""
exec_harness.py — child process that runs generated code against detector-generated tests.

Used by detect_study.run_tests(). Never import it from the parent: it executes
untrusted code.

Job (stdin, pickle):
  code      : str
  tests     : list of {"call": "<python expr>", "expected": "<python expr>"|None,
                       "raises": "ExcName"|None, "crash_only": bool, "raw_assert": str|None}
  limit_s   : per-test wall clock limit
Output (stdout, single JSON object):
  load_error : {...}|None
  results    : [{status: pass|fail|error|timeout|bad_test, exc_type, exc_msg, gen_line, got}]
  covered    : sorted list of executed line numbers of the generated code
"""

import io
import json
import math
import os
import pickle
import sys
import tempfile
import threading
import traceback

REAL_STDOUT = sys.stdout
COVERED = set()


def _tracer(frame, event, arg):
    if frame.f_code.co_filename == "<generated>":
        if event in ("call", "line"):
            COVERED.add(frame.f_lineno)
        return _tracer
    return None


def _close(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, float) or isinstance(b, float):
            return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6)
        return a == b
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return type(a) == type(b) and len(a) == len(b) and all(_close(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_close(a[k], b[k]) for k in a)
    try:
        return a == b
    except Exception:
        return False


def _exc_info(e):
    tb = traceback.extract_tb(e.__traceback__)
    frames = [f for f in tb if f.filename == "<generated>"]
    return {
        "exc_type": type(e).__name__,
        "exc_msg": str(e)[:240],
        "gen_line": frames[-1].lineno if frames else None,
        "in_generated": bool(frames),
    }


def _names_callee(t, e):
    """True if the undefined name is the function the test calls (real evidence: missing entry)."""
    name = getattr(e, "name", None)
    if not name:
        import re
        m = re.search(r"name '([^']+)'", str(e))
        name = m.group(1) if m else ""
    src = (t.get("call") or t.get("raw_assert") or "").lstrip()
    return src.startswith(name + "(") or ("assert " + name + "(") in src


def main():
    job = pickle.loads(sys.stdin.buffer.read())
    os.chdir(tempfile.mkdtemp(prefix="sdhd_t_"))
    sys.setrecursionlimit(3000)
    sys.stdout = io.StringIO()
    sys.stdin = io.StringIO("")
    out = {"load_error": None, "results": [], "covered": []}
    g = {"__name__": "__sdhd__"}
    sys.settrace(_tracer)
    threading.settrace(_tracer)
    try:
        exec(compile(job["code"], "<generated>", "exec"), g)
    except BaseException as e:  # noqa: BLE001
        out["load_error"] = _exc_info(e)
    if out["load_error"] is None:
        for t in job["tests"]:
            box = {}

            def run():
                try:
                    if t.get("raw_assert"):
                        exec(compile(t["raw_assert"], "<test>", "exec"), g)
                        box["got"] = True
                        box["raw"] = True
                    else:
                        box["got"] = eval(compile(t["call"], "<test>", "eval"), g)
                except AssertionError as e:
                    box["assert_fail"] = e
                except BaseException as e:  # noqa: BLE001
                    box["err"] = e

            th = threading.Thread(target=run, daemon=True)
            th.start()
            th.join(job["limit_s"])
            if th.is_alive():
                out["results"].append({"status": "timeout"})
                break  # the hung thread keeps the interpreter busy; stop here
            if "assert_fail" in box:
                out["results"].append({"status": "fail", "got": "AssertionError"})
                continue
            if "err" in box:
                e = box["err"]
                info = _exc_info(e)
                if t.get("raises") and (type(e).__name__ == t["raises"] or t["raises"] in [c.__name__ for c in type(e).__mro__]):
                    out["results"].append({"status": "pass", **info})
                elif isinstance(e, SyntaxError) and not info["in_generated"]:
                    # the test expression itself is malformed: not evidence about the code
                    out["results"].append({"status": "bad_test", **info})
                elif isinstance(e, NameError) and not info["in_generated"] and not _names_callee(t, e):
                    # the test refers to a free variable copied from prose (e.g. `is_happy(a)` for
                    # the string "a", or `f(n) => f(n-1) + ...`): the test is broken, not the code
                    out["results"].append({"status": "bad_test", **info})
                else:
                    out["results"].append({"status": "error", **info})
                continue
            if box.get("raw"):
                out["results"].append({"status": "pass"})
                continue
            got = box["got"]
            if t.get("crash_only"):
                out["results"].append({"status": "pass"})
                continue
            if t.get("raises"):
                out["results"].append({"status": "fail", "got": repr(got)[:160]})
                continue
            try:
                exp = eval(t["expected"], {"inf": float("inf"), "nan": float("nan")})
            except BaseException:  # noqa: BLE001
                out["results"].append({"status": "bad_test"})
                continue
            ok = _close(got, exp)
            out["results"].append({"status": "pass" if ok else "fail", "got": repr(got)[:160]})
    sys.settrace(None)
    out["covered"] = sorted(COVERED)
    REAL_STDOUT.write(json.dumps(out, default=repr))
    REAL_STDOUT.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
