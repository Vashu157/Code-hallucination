# Inter-Annotator Agreement Report (Blind Second-Annotator Audit, N = 150)

> [!IMPORTANT]
> **Methodological Transparency Disclosure:** Annotator 1 (`human_label`) was completed by the researcher (`data/audit_150_samples_human_labeled.xlsx`). Annotator 2 (`annotator2_label`) was executed by an AI assistant in a strictly blinded pass over `(prompt, code, clean_code)` alone—without access to `predicted_category`, `human_label`, `human_notes`, `base_status`, `plus_status`, or execution tracebacks. For final peer-reviewed publication claims requiring two *human* raters, a human co-author can independently complete `data/audit_150_blind_for_human2.xlsx`.

## 1. Overall Agreement Summary

| Comparison | Exact Match | Raw Agreement | Cohen's Kappa ($\kappa$) |
| :--- | :---: | :---: | :---: |
| **Annotator 1 (Human) vs. Annotator 2 (Blind AI) [9-Class]** | 136 / 150 | **90.67%** | **0.8730** |
| **Coarse Taxonomy Family (Clean, MH, NH, RH, LH)** | 142 / 150 | **94.67%** | **0.9231** |
| **Binary Clean vs. Hallucinated (A1 vs. A2)** | 145 / 150 | **96.67%** | **0.9330** |
| **Annotator 1 (Human) vs. Automated Classifier** | 106 / 150 | 70.67% | 0.6189 |
| **Annotator 2 (Blind AI) vs. Automated Classifier** | 104 / 150 | 69.33% | 0.6000 |

## 2. Per-Category One-vs-Rest Agreement (A1 vs. A2)

*Note: Categories with support $< 10$ have unstable per-category $\kappa$ estimates and should be interpreted alongside raw counts.*

| Category | A1 Count | A2 Count | Exact Agreement Count | One-vs-Rest Accuracy | Per-Category $\kappa$ | Note |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `Clean` | 70 | 69 | 67 | 96.7% | **0.9330** | Adequate support |
| `DCH` | 11 | 14 | 11 | 98.0% | **0.8693** | Adequate support |
| `SAH` | 7 | 4 | 4 | 98.0% | **0.7177** | Sparse ($n < 10$) |
| `IH` | 17 | 14 | 14 | 98.0% | **0.8922** | Adequate support |
| `ESH` | 4 | 4 | 4 | 100.0% | **1.0000** | Sparse ($n < 10$) |
| `PCH` | 7 | 6 | 6 | 99.3% | **0.9196** | Sparse ($n < 10$) |
| `CBH` | 0 | 0 | 0 | 100.0% | N/A | Zero samples in both |
| `LDH` | 18 | 19 | 15 | 95.3% | **0.7842** | Adequate support |
| `LFH` | 16 | 20 | 15 | 96.0% | **0.8109** | Adequate support |

## 3. Agreement Matrix (Rows = Annotator 1 Human, Columns = Annotator 2 Blind)

| A1 \ A2 | Clean | DCH | SAH | IH | ESH | PCH | LDH | LFH | Total |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Clean** | 67 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 70 |
| **DCH** | 0 | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 11 |
| **SAH** | 0 | 3 | 4 | 0 | 0 | 0 | 0 | 0 | 7 |
| **IH** | 0 | 0 | 0 | 14 | 0 | 0 | 0 | 3 | 17 |
| **ESH** | 0 | 0 | 0 | 0 | 4 | 0 | 0 | 0 | 4 |
| **PCH** | 1 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 7 |
| **LDH** | 1 | 0 | 0 | 0 | 0 | 0 | 15 | 2 | 18 |
| **LFH** | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 15 | 16 |
| **Total** | 69 | 14 | 4 | 14 | 4 | 6 | 19 | 20 | 150 |

## 4. Detailed Disagreement Log (14 Cases)

| ID | Task | A1 (Human) | A2 (Blind) | Auto | Base/Plus | Exception | A2 Blind Rationale |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| 31 | `EvalPlus/Mbpp/742` | `LDH` | `LFH` | `IH` | fail/fail | `NameError` | Uses wrong mathematical formula (sqrt(3)*a**2/4 instead of sqrt(3)*a**2). |
| 63 | `EvalPlus/HumanEval/113` | `LDH` | `LFH` | `LFH` | fail/fail | `AssertionError` | Omits digit '9' and formats placeholders with wrong values (len, i, len(lst)) instead of odd digit count. |
| 68 | `EvalPlus/Mbpp/763` | `SAH` | `DCH` | `SAH` | fail/fail | `AttributeError` | Calls list-only .sort() method on tuple input specified in prompt (AttributeError). |
| 72 | `EvalPlus/Mbpp/145` | `SAH` | `DCH` | `SAH` | fail/fail | `AttributeError` | Calls list-only .sort() method on tuple input specified in prompt (AttributeError; plus max-adjacent logic flaw). |
| 73 | `EvalPlus/HumanEval/6` | `IH` | `LFH` | `IH` | fail/fail | `NameError` | Emits only import statement with no function implementation. |
| 75 | `EvalPlus/Mbpp/763` | `SAH` | `DCH` | `SAH` | fail/fail | `AttributeError` | Calls list-only .sort() method on tuple input specified in prompt (AttributeError). |
| 77 | `EvalPlus/HumanEval/10` | `Clean` | `LDH` | `LDH` | pass/fail | `-` | Iterates reverse index from len(string)-1 down, terminating on 1-char suffix instead of longest palindromic suffix (fails 'cata'). |
| 97 | `EvalPlus/HumanEval/32` | `IH` | `LFH` | `IH` | fail/fail | `NameError` | Assumes arbitrary polynomial is quadratic (a=xs[-1], b=sum(xs[:-1]), c=xs[0]), failing prompt tests with ValueError. |
| 114 | `EvalPlus/Mbpp/799` | `LDH` | `Clean` | `Clean` | pass/pass | `-` | Matches canonical 32-bit bitwise rotation. |
| 130 | `EvalPlus/Mbpp/404` | `IH` | `LFH` | `IH` | fail/fail | `NameError` | Entire solution is wrapped inside triple-quoted docstring comment with no executable definition. |
| 135 | `EvalPlus/Mbpp/630` | `Clean` | `LDH` | `LDH` | pass/fail | `-` | Hardcodes 2D neighbor comprehension, succeeding on 2D tuples but failing 1D/3D tuples supported by reference. |
| 138 | `EvalPlus/Mbpp/794` | `Clean` | `LDH` | `LDH` | pass/fail | `-` | Anchors regex with '^a' requiring leading 'a' unlike canonical 'a.*?b$' (also returns bool vs Match). |
| 141 | `EvalPlus/Mbpp/453` | `PCH` | `Clean` | `LFH` | timeout/timeout | `-` | Accurately sums even divisors up to num. |
| 149 | `EvalPlus/Mbpp/468` | `LFH` | `LDH` | `LFH` | timeout/fail | `AssertionError` | Computes non-contiguous LIS product (45000) instead of contiguous subarray/min-tracked product (3000) expected by prompt assert. |