# Gold-label adjudication (N = 150)

Annotator 1 = the researcher. Annotator 2 = an AI assistant run **blind** on (prompt, code, reference solution) only, with no access to A1's labels, the automated prediction or tracebacks. A2 is not a human rater. Inter-annotator figures elsewhere are human-vs-blind-LLM agreement.

## Rules

- **R1.** Type-incompatible but syntactically valid operation (e.g. list-only `.sort()` on a tuple) -> DCH. SAH is reserved for index/key/slice access errors on a data structure.
- **R2.** No executable implementation (empty body, import-only stub, or the solution wrapped in a docstring/comment) -> LFH, regardless of the proximate exception (a NameError symptom does not make it IH).
- **R3.** Disputes that hinge on a checkable runtime claim are settled by re-execution against the reference on all EvalPlus base+plus inputs, not by rationale text.
- **R4.** Code that runs to completion but returns wrong values for in-spec inputs -> LDH (paper Sec. III-D: 'does not result in errors ... output fails to meet the expected outcome'). LFH is reserved for loss of the task context (wrong problem solved, placeholders/structure broken, no implementation).

## Decisions on the 14 disagreements

| ID | Task | Model | A1 | A2 | Gold | Winner | Rule | Basis |
|---:|---|---|---|---|---|---|---|---|
| 31 | `EvalPlus/Mbpp/742` | starcoder | LDH | LFH | **LDH** | A1 | R4 | Formula off by a factor of 4 (sqrt(3)a^2/4 vs sqrt(3)a^2); runs, wrong value. The sheet's stored NameError('math') is stale: the code never references math. |
| 63 | `EvalPlus/HumanEval/113` | code-llama-7b | LDH | LFH | **LFH** | A2 | R4 | Format placeholders filled with len(lst[i]), i, len(lst) instead of the odd count; digit '9' omitted; the output template itself is broken -> context breakdown. |
| 68 | `EvalPlus/Mbpp/763` | starcoder | SAH | DCH | **DCH** | A2 | R1 | tuple.sort() -> AttributeError; wrong method for the input type. |
| 72 | `EvalPlus/Mbpp/145` | starcoder | SAH | DCH | **DCH** | A2 | R1 | tuple.sort() -> AttributeError; wrong method for the input type. |
| 73 | `EvalPlus/HumanEval/6` | code-llama-7b | IH | LFH | **LFH** | A2 | R2 | Only `from typing import List`; no function body was generated. |
| 75 | `EvalPlus/Mbpp/763` | gpt-3.5-turbo | SAH | DCH | **DCH** | A2 | R1 | tuple.sort() -> AttributeError; wrong method for the input type. |
| 77 | `EvalPlus/HumanEval/10` | chatgpt | Clean | LDH | **LDH** | A2 | R3 | Passes base, fails plus (e.g. 'cata'): suffix search stops at a 1-char suffix. |
| 97 | `EvalPlus/HumanEval/32` | chatgpt | IH | LFH | **LFH** | A2 | R4 | Drops the required `poly` helper and treats an arbitrary polynomial as a quadratic. |
| 114 | `EvalPlus/Mbpp/799` | deepseek-coder | LDH | Clean | **Clean** | A2 | R3 | Re-executed: identical to the reference on all 108 base+plus inputs (0 mismatches). |
| 130 | `EvalPlus/Mbpp/404` | deepseek-coder | IH | LFH | **LFH** | A2 | R2 | Entire solution wrapped in a triple-quoted string; no executable definition. |
| 135 | `EvalPlus/Mbpp/630` | starcoder | Clean | LDH | **LDH** | A2 | R3 | Passes base, fails plus: neighbour comprehension hard-codes 2-D tuples. |
| 138 | `EvalPlus/Mbpp/794` | deepseek-coder | Clean | LDH | **LDH** | A2 | R3 | Passes base, fails plus: regex anchored with '^a' unlike the reference. |
| 141 | `EvalPlus/Mbpp/453` | gpt-3.5-turbo | PCH | Clean | **Clean** | A2 | R3 | Re-executed: 0/108 mismatches, max 0.07 s at n~1e6 (reference 0.075 s). The recorded 'timeout' was a sandbox artefact, not a PCH. |
| 149 | `EvalPlus/Mbpp/468` | gpt-3.5-turbo | LFH | LDH | **LDH** | A2 | R4 | Runs to completion; computes a different DP quantity (45000 vs 3000). |

## Gold distribution

| Label | n |
|---|---:|
| Clean | 69 |
| DCH | 14 |
| SAH | 4 |
| IH | 14 |
| ESH | 4 |
| PCH | 6 |
| CBH | 0 |
| LDH | 20 |
| LFH | 19 |
| **Total** | **150** |

## Consistency with the re-verified execution oracle

Binary gold (Clean vs hallucinated) disagrees with the re-executed EvalPlus oracle on **7** of 150 items.

| ID | Task | Model | Gold | Oracle base/plus |
|---:|---|---|---|---|
| 70 | `EvalPlus/Mbpp/739` | deepseek-coder | Clean | pass/fail |
| 78 | `EvalPlus/Mbpp/119` | gpt-3.5-turbo | Clean | pass/fail |
| 113 | `EvalPlus/Mbpp/593` | gpt-3.5-turbo | Clean | pass/fail |
| 116 | `EvalPlus/Mbpp/278` | deepseek-coder | Clean | pass/fail |
| 118 | `EvalPlus/Mbpp/639` | gpt-3.5-turbo | Clean | pass/fail |
| 120 | `EvalPlus/Mbpp/577` | gpt-3.5-turbo | Clean | pass/fail |
| 122 | `EvalPlus/Mbpp/410` | deepseek-coder | Clean | pass/fail |
