"""
llm_test_validity.py — why do LLM-generated tests (SDHD Algorithm 3) raise false alarms?

For every model with a dyn_llm gold run, re-runs the model's tests against the benchmark's
REFERENCE solution (analysis only; no detector ever sees it) and reports:
  * the share of generated tests whose expected value is correct;
  * how many false positives fail ONLY on tests that the reference solution fails too
    (the test is wrong, not the code).
Writes results/study/llm_test_validity[_<set>].json.
Usage: python llm_test_validity.py [--set gold|heldout400]  (gold: human labels; heldout400: re-verified labels)
"""
import json, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
import os; os.environ["LLM_OFFLINE"]="1"; os.chdir(os.path.dirname(os.path.abspath(__file__)))
from evalplus.data import get_human_eval_plus, get_mbpp_plus
import detect_study as ds, run_study as rs
samples, gold = rs.load_samples(), rs.load_gold()
refs = {**get_human_eval_plus(), **get_mbpp_plus()}
import argparse
ap = argparse.ArgumentParser(); ap.add_argument("--set", default="gold"); SET = ap.parse_args().set
in_set = set(rs.eval_set(SET, samples, gold))
label = (lambda u: gold[u]["gold_is_hallucinated"]) if SET == "gold" else (lambda u: samples[u]["label_bin"])
out = {"set": SET}
for slug in ("qwen2.5-coder-7b", "gemini-3.5-flash-lite", "openai-gpt-oss-120b"):
    path = f"results/study/raw_{slug}/dyn_llm__{SET}.jsonl"
    if not os.path.exists(path):
        continue
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    rows = {r["uid"]: r for r in rows if r["uid"] in in_set}
    tp=fp=fn=tn=0; fp_wrong_test=0; fp_detail=[]; tests_total=tests_ok=0
    for u, r in rows.items():
        g = label(u); f = r["flag"]
        tp += f and g; fp += f and not g; fn += (not f) and g; tn += (not f) and not g
        s = samples[u]; ref = refs[s["task_id"].replace("EvalPlus/", "")]
        tests = r["evidence"].get("tests", [])
        if not tests: continue
        run = ds.run_tests(ref["prompt"] + ref["canonical_solution"], tests)
        judged = [x for x in run["results"] if x["status"] != "bad_test"]
        tests_total += len(judged); tests_ok += sum(x["status"] == "pass" for x in judged)
        if f and not g:
            code_run = r["evidence"].get("run") or ds.run_tests(s["code"], tests)
            failing = {x["call"] for x in code_run["results"] if x["status"] not in ("pass", "bad_test")} if code_run.get("results") and "call" in code_run["results"][0] else None
            if failing is None:
                code_run = ds.run_tests(s["code"], tests)
                failing = {t["call"] for t, x in zip(tests, code_run["results"]) if x["status"] not in ("pass", "bad_test")}
            ref_fail = {t["call"] for t, x in zip(tests, run["results"]) if x["status"] not in ("pass", "bad_test")}
            wrong = bool(failing) and failing <= ref_fail
            fp_wrong_test += wrong
    p = tp/(tp+fp) if tp+fp else 0; rc = tp/(tp+fn) if tp+fn else 0
    out[slug] = dict(n=len(rows), tp=tp, fp=fp, fn=fn, tn=tn, P=round(p,3), R=round(rc,3), F1=round(2*p*rc/(p+rc),3) if p+rc else 0,
                     fp_all_failures_also_fail_reference=fp_wrong_test, tests_judged=tests_total, tests_correct=tests_ok,
                     test_correct_rate=round(tests_ok/tests_total,3))
    print(slug, out[slug], flush=True)
json.dump(out, open("results/study/llm_test_validity.json" if SET == "gold" else f"results/study/llm_test_validity_{SET}.json", "w"), indent=1)
