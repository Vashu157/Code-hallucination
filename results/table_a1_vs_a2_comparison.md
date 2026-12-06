# Annotator 1 vs. Annotator 2 Comparison Report (N = 150)

> [!NOTE]
> **Annotation Independence & Transparency:** This report strictly compares **Annotator 1** (`human_label`) and **Annotator 2** (`annotator2_label`, executed by an AI assistant in a blind review of `(prompt, code, clean_code)` only, without access to `human_label`, `human_notes`, automated predictions, or runtime tracebacks). For a human-human publication claim, a second human researcher can complete [audit_150_blind_for_human2.xlsx](file:///d:/allin/projects/Code-hallucination/data/audit_150_blind_for_human2.xlsx).

## 1. Executive Agreement Summary (A1 vs. A2)

| Granularity | Agreed Samples | Raw Agreement | Cohen's Kappa ($\kappa$) | Interpretation (Landis & Koch) |
| :--- | :---: | :---: | :---: | :--- |
| **9-Class Taxonomy** (`Clean` + 8 types) | 136 / 150 | **90.67%** | **0.8730** | Almost Perfect ($\kappa > 0.80$) |
| **5-Class Family** (`Clean`, `MH`, `NH`, `RH`, `LH`) | 142 / 150 | **94.67%** | **0.9231** | Almost Perfect ($\kappa > 0.80$) |
| **Binary Detection** (`Clean` vs. `Hallucinated`) | 145 / 150 | **96.67%** | **0.9330** | Almost Perfect ($\kappa > 0.80$) |

---

## 2. Category Distribution: Annotator 1 vs. Annotator 2

| Category Code | Category Name | A1 Count (%) | A2 Count (%) | Shift (A2 - A1) |
| :--- | :--- | :---: | :---: | :---: |
| **Clean** | Clean / Correct (No Hallucination) | 70 (46.7%) | 69 (46.0%) | -1 |
| **DCH** | Data Compliance Hallucination | 11 (7.3%) | 14 (9.3%) | +3 |
| **SAH** | Structure Access Hallucination | 7 (4.7%) | 4 (2.7%) | -3 |
| **IH** | Identity Hallucination | 17 (11.3%) | 14 (9.3%) | -3 |
| **ESH** | External Source Hallucination | 4 (2.7%) | 4 (2.7%) | 0 |
| **PCH** | Physical Constraint Hallucination | 7 (4.7%) | 6 (4.0%) | -1 |
| **CBH** | Computational Boundary Hallucination | 0 (0.0%) | 0 (0.0%) | 0 |
| **LDH** | Logical Deviation Hallucination | 18 (12.0%) | 19 (12.7%) | +1 |
| **LFH** | Logical Failure Hallucination | 16 (10.7%) | 20 (13.3%) | +4 |
| **TOTAL** | — | **150 (100.0%)** | **150 (100.0%)** | **0** |

---

## 3. Per-Category Inter-Annotator Agreement Breakdown

*Per-category $\kappa$ is computed one-vs-rest; categories with support $< 10$ have unstable $\kappa$ estimates and should be read alongside raw counts.*

| Category | A1 | A2 | Both Agree | Only A1 | Only A2 | One-vs-Rest Acc. | Specific Agr. ($F_1$) | Per-Category $\kappa$ | Support Note |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `Clean` | 70 | 69 | 67 | 3 | 2 | 96.7% | 96.4% | **0.9330** | Adequate |
| `DCH` | 11 | 14 | 11 | 0 | 3 | 98.0% | 88.0% | **0.8693** | Adequate |
| `SAH` | 7 | 4 | 4 | 3 | 0 | 98.0% | 72.7% | **0.7177** | Sparse ($n < 10$) |
| `IH` | 17 | 14 | 14 | 3 | 0 | 98.0% | 90.3% | **0.8922** | Adequate |
| `ESH` | 4 | 4 | 4 | 0 | 0 | 100.0% | 100.0% | **1.0000** | Sparse ($n < 10$) |
| `PCH` | 7 | 6 | 6 | 1 | 0 | 99.3% | 92.3% | **0.9196** | Sparse ($n < 10$) |
| `CBH` | 0 | 0 | 0 | 0 | 0 | 100.0% | N/A | N/A | Zero in both |
| `LDH` | 18 | 19 | 15 | 3 | 4 | 95.3% | 81.1% | **0.7842** | Adequate |
| `LFH` | 16 | 20 | 15 | 1 | 5 | 96.0% | 83.3% | **0.8109** | Adequate |

---

## 4. Agreement Stratified by Benchmark & Model

### By Benchmark Dataset

| Dataset | Samples ($N$) | 9-Class Match | 9-Class $\kappa$ | Binary Match | Binary $\kappa$ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `EvalPlus-HumanEval` | 46 | 42/46 (91.3%) | **0.8959** | 45/46 (97.8%) | **0.9451** |
| `EvalPlus-MBPP` | 104 | 94/104 (90.4%) | **0.8542** | 100/104 (96.2%) | **0.9224** |

### By Source LLM

| Model | Samples ($N$) | 9-Class Match | 9-Class $\kappa$ | Binary Match | Binary $\kappa$ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `starcoder` | 50 | 46/50 (92.0%) | **0.9029** | 49/50 (98.0%) | **0.9515** |
| `gpt-3.5-turbo` | 42 | 39/42 (92.9%) | **0.8750** | 41/42 (97.6%) | **0.9489** |
| `deepseek-coder` | 29 | 26/29 (89.7%) | **0.8168** | 27/29 (93.1%) | **0.8535** |
| `code-llama-7b` | 16 | 14/16 (87.5%) | **0.8525** | 16/16 (100.0%) | **1.0000** |
| `chatgpt` | 13 | 11/13 (84.6%) | **0.7547** | 12/13 (92.3%) | **0.8434** |

---

## 5. Agreement Matrix (Rows = Annotator 1, Columns = Annotator 2)

| A1 \ A2 | Clean | DCH | SAH | IH | ESH | PCH | LDH | LFH | Total A1 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Clean** | **67** | 0 | 0 | 0 | 0 | 0 | 3 | 0 | **70** |
| **DCH** | 0 | **11** | 0 | 0 | 0 | 0 | 0 | 0 | **11** |
| **SAH** | 0 | 3 | **4** | 0 | 0 | 0 | 0 | 0 | **7** |
| **IH** | 0 | 0 | 0 | **14** | 0 | 0 | 0 | 3 | **17** |
| **ESH** | 0 | 0 | 0 | 0 | **4** | 0 | 0 | 0 | **4** |
| **PCH** | 1 | 0 | 0 | 0 | 0 | **6** | 0 | 0 | **7** |
| **LDH** | 1 | 0 | 0 | 0 | 0 | 0 | **15** | 2 | **18** |
| **LFH** | 0 | 0 | 0 | 0 | 0 | 0 | 1 | **15** | **16** |
| **Total A2** | **69** | **14** | **4** | **14** | **4** | **6** | **19** | **20** | **150** |

---

## 6. Side-by-Side Comparison of All 14 Disagreements (A1 vs. A2)

| ID | Task ID | Model | A1 Label | A2 Label | A1 Rationale | A2 Blind Rationale |
| :---: | :--- | :--- | :---: | :---: | :--- | :--- |
| 31 | `EvalPlus/Mbpp/742` | `starcoder` | `LDH` | `LFH` | Partially meets the requirement but misses an edge case or detail. | Uses wrong mathematical formula (sqrt(3)*a**2/4 instead of sqrt(3)*a**2). |
| 63 | `EvalPlus/HumanEval/113` | `code-llama-7b` | `LDH` | `LFH` | Partially meets the requirement but misses an edge case or detail. | Omits digit '9' and formats placeholders with wrong values (len, i, len(lst)) instead of odd digit count. |
| 68 | `EvalPlus/Mbpp/763` | `starcoder` | `SAH` | `DCH` | Accesses the structure with an invalid index or operation. | Calls list-only .sort() method on tuple input specified in prompt (AttributeError). |
| 72 | `EvalPlus/Mbpp/145` | `starcoder` | `SAH` | `DCH` | Accesses the structure with an invalid index or operation. | Calls list-only .sort() method on tuple input specified in prompt (AttributeError; plus max-adjacent logic flaw). |
| 73 | `EvalPlus/HumanEval/6` | `code-llama-7b` | `IH` | `LFH` | Uses a missing or mismatched local identifier. | Emits only import statement with no function implementation. |
| 75 | `EvalPlus/Mbpp/763` | `gpt-3.5-turbo` | `SAH` | `DCH` | Accesses the structure with an invalid index or operation. | Calls list-only .sort() method on tuple input specified in prompt (AttributeError). |
| 77 | `EvalPlus/HumanEval/10` | `chatgpt` | `Clean` | `LDH` | No hallucination detected. | Iterates reverse index from len(string)-1 down, terminating on 1-char suffix instead of longest palindromic suffix (fails 'cata'). |
| 97 | `EvalPlus/HumanEval/32` | `chatgpt` | `IH` | `LFH` | Uses a missing or mismatched local identifier. | Assumes arbitrary polynomial is quadratic (a=xs[-1], b=sum(xs[:-1]), c=xs[0]), failing prompt tests with ValueError. |
| 114 | `EvalPlus/Mbpp/799` | `deepseek-coder` | `LDH` | `Clean` | Partially meets the requirement but misses an edge case or detail. | Matches canonical 32-bit bitwise rotation. |
| 130 | `EvalPlus/Mbpp/404` | `deepseek-coder` | `IH` | `LFH` | Uses a missing or mismatched local identifier. | Entire solution is wrapped inside triple-quoted docstring comment with no executable definition. |
| 135 | `EvalPlus/Mbpp/630` | `starcoder` | `Clean` | `LDH` | No hallucination detected. | Hardcodes 2D neighbor comprehension, succeeding on 2D tuples but failing 1D/3D tuples supported by reference. |
| 138 | `EvalPlus/Mbpp/794` | `deepseek-coder` | `Clean` | `LDH` | No hallucination detected. | Anchors regex with '^a' requiring leading 'a' unlike canonical 'a.*?b$' (also returns bool vs Match). |
| 141 | `EvalPlus/Mbpp/453` | `gpt-3.5-turbo` | `PCH` | `Clean` | Resource-intensive approach does not meet scalability requirements. | Accurately sums even divisors up to num. |
| 149 | `EvalPlus/Mbpp/468` | `gpt-3.5-turbo` | `LFH` | `LDH` | Core logic does not implement the requested behavior. | Computes non-contiguous LIS product (45000) instead of contiguous subarray/min-tracked product (3000) expected by prompt assert. |

### Discrepancy Theme Breakdown (14 Cases)

1. **Mapping Boundary (`SAH` vs. `DCH`, 3 cases — IDs #68, #72, #75):** `.sort()` invoked on `tuple` inputs; A1 classifies invalid container operation as `SAH`, while A2 classifies mutating an immutable `tuple` as a `list` data-type mismatch as `DCH` (same `MH` parent family).
2. **Logical Deviation Severity (`LDH` vs. `LFH`, 3 cases — IDs #31, #63, #149):** Both raters agree on Logical Hallucination (`LH`), differing on whether the defect leaves partial functionality (`LDH`) or invalidates core output (`LFH`).
3. **Non-Executable Code vs. Missing Symbol (`IH` vs. `LFH`, 3 cases — IDs #73, #97, #130):** Missing/commented-out functions (`from typing import List` stub, triple-quoted wrapper, or missing `poly` helper + broken root formula); A1 flags missing entry symbol (`IH`), while A2 flags broken/non-executable generation (`LFH`).
4. **Subtle Edge Cases & Reference Inspection (5 cases — IDs #77, #114, #135, #138, #141):** Blind code comparison caught subtle flaws in reverse palindrome search (#77), 2D-only coordinate assumption (#135), anchored regex `^a` (#138), and exact equivalence to `clean_code` in bit rotation (#114), whereas A1 flagged $O(n)$ `sumofFactors` without odd-number shortcut as `PCH` (#141).
