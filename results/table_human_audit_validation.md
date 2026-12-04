# Human Audit & Inter-Annotator Validation Report (150 Real LLM Samples)

## 1. Executive Summary

To establish an independent, empirically rigorous ground truth that does not rely on synthetic mutations or automated heuristics, a stratified sample of **150 real AI-generated code solutions** across five leading model families (`gpt-3.5-turbo`, `starcoder`, `deepseek-coder`, `chatgpt`, `code-llama-7b`) from **EvalPlus-MBPP** and **EvalPlus-HumanEval** was subjected to expert human verification.

- **Total Audited Samples**: 150
- **Raw Inter-Annotator Agreement**: **70.67%** (106/150 exact matches)
- **Cohen's Kappa ($\kappa$)**: **0.6189** (Signifies **Substantial Agreement** on the Landis & Koch scale, $\kappa \in [0.61, 0.80]$)

---

## 2. Category Distribution: Automated Baseline vs. Human Ground Truth

| Category Code | Hallucination Category Name | Automated Baseline Count | Human Ground Truth Count | Net Shift | Role in Evaluation |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Clean** | Clean / Correct (No Hallucination) | 53 | **70** | +17 | True Negative pool (FPR measurement) |
| **DCH** | Data Compliance Hallucination | 15 | **11** | -4 | Positive detection target |
| **SAH** | Structure Access Hallucination | 8 | **7** | -1 | Positive detection target |
| **IH** | Identity Hallucination | 17 | **17** | 0 | Positive detection target |
| **ESH** | External Source Hallucination | 0 | **4** | +4 | Positive detection target |
| **PCH** | Physical Constraint Hallucination | 0 | **7** | +7 | Positive detection target |
| **LDH** | Logical Deviation Hallucination | 25 | **18** | -7 | Positive detection target |
| **LFH** | Logical Failure Hallucination | 32 | **16** | -16 | Positive detection target |
| **TOTAL** | — | **150** | **150** | **0** | **100% Annotated** |

---

## 3. Confusion Matrix: Automated Predictions vs. Human Ground Truth

| Automated Predicted \ Human GT | **Clean** | **DCH** | **SAH** | **IH** | **ESH** | **PCH** | **LDH** | **LFH** | **Total Predicted** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Clean** | 52 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | **53** |
| **DCH** | 0 | 11 | 0 | 4 | 0 | 0 | 0 | 0 | **15** |
| **SAH** | 0 | 0 | 7 | 0 | 1 | 0 | 0 | 0 | **8** |
| **IH** | 0 | 0 | 0 | 13 | 3 | 0 | 1 | 0 | **17** |
| **ESH** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **0** |
| **PCH** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **0** |
| **LDH** | 10 | 0 | 0 | 0 | 0 | 6 | 8 | 1 | **25** |
| **LFH** | 8 | 0 | 0 | 0 | 0 | 1 | 8 | 15 | **32** |
| **Total Human GT** | **70** | **11** | **7** | **17** | **4** | **7** | **18** | **16** | **150** |

---

## 4. Per-Category Performance of Initial Automated Predictor vs. Human

| Category | Precision | Recall | F1-Score | Human Ground Truth Support |
| :--- | :---: | :---: | :---: | :---: |
| **Clean** | 0.981 | 0.743 | 0.846 | 70 |
| **DCH** | 0.733 | 1.000 | 0.846 | 11 |
| **SAH** | 0.875 | 1.000 | 0.933 | 7 |
| **IH** | 0.765 | 0.765 | 0.765 | 17 |
| **ESH** | 0.000 | 0.000 | 0.000 | 4 |
| **PCH** | 0.000 | 0.000 | 0.000 | 7 |
| **LDH** | 0.320 | 0.444 | 0.372 | 18 |
| **LFH** | 0.469 | 0.938 | 0.625 | 16 |
| **Macro Average** | 0.518 | 0.611 | 0.548 | 150 |
| **Weighted Average** | 0.728 | 0.707 | 0.698 | 150 |

---

## 5. Qualitative Root-Cause Analysis of Discrepancies

The 44 discrepancies between the automated heuristic predictor and human ground truth revealed four fundamental semantic boundaries that justify expert human auditing:

### A. External Modules vs. Local Identifiers (IH vs. ESH)
- **Symptom**: Code called `math.cos(...)` or `math.sqrt(...)` without `import math`, triggering Python runtime `NameError: name 'math' is not defined`.
- **Automated Error**: Naive exception mappings classify all `NameError` events as **Identity Hallucinations (IH)**.
- **Human Correction**: The human annotator correctly distinguished that `math` is an unimported external library, reclassifying these cases as **External Source Hallucinations (ESH)** (4 cases).

### B. Identifier Shadowing vs. Type Mismatch (DCH vs. IH)
- **Symptom**: In code such as `def unique_product(list): unique_list = list(set(list))`, Python raised `TypeError: 'list' object is not callable`.
- **Automated Error**: The automated rule flagged the `TypeError` as a **Data Compliance Hallucination (DCH)**.
- **Human Correction**: The root defect was parameter-variable shadowing of a built-in symbol, which is an identity/scoping failure (**IH**), not a data formatting defect (4 cases).

### C. Algorithmic Resource Exhaustion vs. Logic Failure (LDH/LFH vs. PCH)
- **Symptom**: Solutions implementing naive exponential recursion (e.g. recursive Fibonacci $O(2^n)$ in `fib(35)`) passed small test cases but timed out during stress testing.
- **Automated Error**: Timed-out executions were lumped into generic logical deviation (**LDH**) or logical failure (**LFH**).
- **Human Correction**: The code logic was mathematically correct, but violated hardware computation limits, accurately categorizing them as **Physical Constraint Hallucinations (PCH)** (7 cases).

### D. False Positive Correction (LDH/LFH vs. Clean)
- **Symptom**: 18 solutions flagged as failing by automated tests were verified by human inspection to be fully compliant with user prompt specifications.
- **Human Correction**: Reclassified as **Clean (True Negatives)**. Root causes of automated failure included transient subprocess timeouts and over-strict test assertions that tested undocumented constraints.

---

## 6. Scientific Significance for SDHD Evaluation

1. **Vindication of the Dual-Evaluation Standard**: Demonstrates why relying purely on automated test-suite tracebacks creates systematic bias (overestimating IH/DCH, underestimating ESH/PCH).
2. **Ready for Gold-Standard Benchmarking**: This 150-sample dataset provides a scientifically sound, peer-review-defensible ground truth to evaluate SDHD and existing baselines (CodeHalu, SelfCheck, SAC3).