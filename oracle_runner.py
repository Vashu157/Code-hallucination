"""
oracle_runner.py — child-process harness used by reverify_oracle.py.

Runs ONE generated program against a list of inputs and streams one JSON line per
input to stdout. Each input gets its own wall-clock limit (thread join); if an
input hangs, the runner reports `timeout` for it and hard-exits so the parent
never waits longer than the per-input limit.

Input (stdin, pickle): {code, entry_point, dataset, inputs, expected, limits, atol}
Output (stdout, JSONL):  {"i": k, "ok": bool, "status": "pass|fail|error|timeout", ...}
The final line is {"done": true}.

Never import this from the parent process: it executes untrusted code.
"""

import io
import json
import os
import pickle
import sys
import tempfile
import threading
import traceback

REAL_STDOUT = sys.stdout


def emit(obj):
    REAL_STDOUT.write(json.dumps(obj, default=repr) + "\n")
    REAL_STDOUT.flush()


def _is_floats(x):
    if isinstance(x, float):
        return True
    if isinstance(x, (list, tuple)) and x:
        return all(isinstance(i, float) for i in x)
    return False


def compare(dataset, entry_point, inp, out, exp, atol):
    """Mirror of evalplus.eval.unsafe_execute's oracle (incl. special oracles)."""
    import numpy as np
    from evalplus.eval._special_oracle import (
        MBPP_OUTPUT_NOT_NONE_TASKS,
        MBPP_OUTPUT_SET_EQ_TASKS,
        _digit_distance_nums,
        _poly,
        _surface_Area,
    )

    exact = out == exp
    if dataset == "mbpp":
        if entry_point == "are_equivalent":
            exact = True
        elif entry_point == "sum_div":
            exact = exact or out == 0
        elif entry_point == "surface_Area":
            exact = exact or abs(out - _surface_Area(*inp)) <= atol
        elif entry_point == "digit_distance_nums":
            exact = exact or out == _digit_distance_nums(*inp)
        elif entry_point in MBPP_OUTPUT_SET_EQ_TASKS:
            exact = set(out) == set(exp)
        elif entry_point in MBPP_OUTPUT_NOT_NONE_TASKS:
            exact = (out == exp) if isinstance(out, bool) else (exp == (out is not None))
    if dataset == "humaneval" and entry_point == "find_zero":
        return abs(_poly(*inp, out)) <= atol
    if atol == 0 and _is_floats(exp):
        atol = 1e-6
    if not exact and atol != 0:
        if type(out) != type(exp):
            return False
        if isinstance(exp, (list, tuple)) and len(out) != len(exp):
            return False
        return bool(np.allclose(out, exp, rtol=1e-07, atol=atol))
    return bool(exact)


def _short_tb(exc):
    tb = traceback.extract_tb(exc.__traceback__)
    frames = [f for f in tb if f.filename == "<generated>"]
    line = frames[-1].lineno if frames else None
    return {
        "exc_type": type(exc).__name__,
        "exc_msg": str(exc)[:300],
        "gen_line": line,
        "tb": "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-1500:],
    }


def main():
    job = pickle.loads(sys.stdin.buffer.read())
    os.chdir(tempfile.mkdtemp(prefix="sdhd_run_"))
    sys.setrecursionlimit(5000)
    sink = io.StringIO()
    sys.stdout = sink
    sys.stdin = io.StringIO("")
    g = {"__name__": "__sdhd__"}
    try:
        exec(compile(job["code"], "<generated>", "exec"), g)
        fn = g[job["entry_point"]]
    except BaseException as e:  # noqa: BLE001
        emit({"i": -1, "ok": False, "status": "load_error", **_short_tb(e)})
        emit({"done": True})
        os._exit(0)

    import time as _time

    t_start = _time.monotonic()
    total = job.get("total_limit", float("inf"))
    for i, inp in enumerate(job["inputs"]):
        box = {}

        def call():
            try:
                import copy

                box["out"] = fn(*copy.deepcopy(inp))
            except BaseException as e:  # noqa: BLE001
                box["err"] = e

        t = threading.Thread(target=call, daemon=True)
        t.start()
        remaining = total - (_time.monotonic() - t_start)
        t.join(max(0.05, min(job["limits"][i], remaining)))
        if t.is_alive():
            emit({"i": i, "ok": False, "status": "timeout", "limit_s": job["limits"][i],
                  "total_budget_hit": remaining < job["limits"][i]})
            emit({"done": True, "aborted": True})
            os._exit(0)
        if "err" in box:
            emit({"i": i, "ok": False, "status": "error", **_short_tb(box["err"])})
            continue
        try:
            ok = compare(job["dataset"], job["entry_point"], inp, box["out"], job["expected"][i], job["atol"])
        except BaseException as e:  # noqa: BLE001
            ok = False
        rec = {"i": i, "ok": ok, "status": "pass" if ok else "fail"}
        if not ok:
            rec["got"] = repr(box["out"])[:200]
            rec["expected"] = repr(job["expected"][i])[:200]
            rec["input"] = repr(inp)[:200]
        emit(rec)
    emit({"done": True})
    os._exit(0)


if __name__ == "__main__":
    main()
