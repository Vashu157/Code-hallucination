# Dataset comparison: SDHD paper vs this replication

## Table II analogue

| Benchmark | Source | # tasks | # samples | Tests / task | Avg tokens / sample | Labels from |
|---|---|---:|---:|---|---:|---|
| MBPP (paper) | paper Table II | 974 | n/r | 3.0 | 24.2 | not reported (MBPP); CodeHalu execution (CHE); manual (HC) |
| CodeHaluEval (paper) | paper Table II | 699 | n/r | 12.8 | 293.2 | not reported (MBPP); CodeHalu execution (CHE); manual (HC) |
| HalluCode (paper) | paper Table II | 5664 | n/r | N/A | 54.1 | not reported (MBPP); CodeHalu execution (CHE); manual (HC) |
| EvalPlus-HumanEval (ours) | chatgpt, code-llama-7b, starcoder | 164 | 492 | 2.1 visible / 9.6 base / 758 base+plus | 46.6 | EvalPlus differential oracle, re-executed |
| EvalPlus-MBPP (ours) | deepseek-coder, gpt-3.5-turbo, starcoder | 378 | 1134 | 1.0 visible / 3.1 base / 109 base+plus | 35.4 | EvalPlus differential oracle, re-executed |

n/r = not reported. The paper does not say which LLM produced the MBPP code it evaluated or how the MBPP ground-truth hallucination labels were obtained; MBPP itself ships no generated code and no hallucination labels.

## Label definition changes the positive class

| Benchmark | original EvalPlus labels | re-verified (base+plus) | base tests only (paper-style 3-assert oracle) | spurious-timeout flips | hallucinations only visible with plus inputs |
|---|---:|---:|---:|---:|---:|
| EvalPlus-HumanEval | 57.3% | 57.3% | 51.6% | 0 | 28 |
| EvalPlus-MBPP | 45.1% | 37.6% | 27.8% | 86 | 111 |

## Human gold vs execution oracle (150 audited items)

7 of 150 items disagree. In every case both annotators independently labelled the code Clean, and the code passes the base tests; it fails only on EvalPlus' extra (plus) inputs: edge cases, very large values, or inputs whose expected behaviour the prompt leaves to the reference solution. The gold set keeps the human judgement; these items show where 'hallucination' stops being a property of the code alone and starts depending on how strict the oracle is.

| audit id | task | model | oracle base/plus | inputs passed |
|---:|---|---|---|---:|
| 70 | EvalPlus/Mbpp/739 | deepseek-coder | pass/fail | 104/106 |
| 78 | EvalPlus/Mbpp/119 | gpt-3.5-turbo | pass/fail | 31/110 |
| 113 | EvalPlus/Mbpp/593 | gpt-3.5-turbo | pass/fail | 3/104 |
| 116 | EvalPlus/Mbpp/278 | deepseek-coder | pass/fail | 117/124 |
| 118 | EvalPlus/Mbpp/639 | gpt-3.5-turbo | pass/fail | 5/114 |
| 120 | EvalPlus/Mbpp/577 | gpt-3.5-turbo | pass/fail | 20/108 |
| 122 | EvalPlus/Mbpp/410 | deepseek-coder | pass/fail | 99/107 |

## Hallucination type mix (v2 oracle-side labeller, pool)

| Benchmark | Clean | DCH | SAH | IH | ESH | PCH | CBH | LDH | LFH |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| EvalPlus-HumanEval | 210 | 7 | 3 | 11 | 6 | 22 | 0 | 83 | 150 |
| EvalPlus-MBPP | 708 | 25 | 12 | 32 | 9 | 30 | 4 | 127 | 187 |

Gold-150 type mix: Clean 69, LDH 20, LFH 19, DCH 14, IH 14, PCH 6, ESH 4, SAH 4

