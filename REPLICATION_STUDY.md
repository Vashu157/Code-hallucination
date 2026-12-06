# Replicating SDHD on EvalPlus: what changes when the dataset and the labels change

Replication study of Yang et al., *Advancing LLM-Generated Code Reliability: A Hybrid Approach for
Hallucination Detection* (SDHD), IEEE TSE 52(2), 2026.

All numbers below are produced by scripts in this repository from cached raw outputs. The numbered
tables (T1–T7) are in [results/study/STUDY_RESULTS.md](results/study/STUDY_RESULTS.md); dataset
statistics are in [results/study/DATASET_COMPARISON.md](results/study/DATASET_COMPARISON.md).
95% confidence intervals come from 2,000 bootstrap resamples. Paired comparisons use the exact
McNemar test.

> **Status.** All results are final, including the 400-item held-out test (4.5c), except one:
> SelfCheck and SAC3 with `gemini-3.5-flash-lite` are still running under the free tier's daily quota. The LLM results in Section 4.5 use
> qwen2.5-coder:7b (all three LLM detectors) and flash-lite (Algorithm 3).

---

## 1. Findings in one paragraph each

1. **The same detector scores 0.72–0.84 F1 depending only on how "hallucinated" is defined.**
   SDHD-EV [visible] on 1,626 samples scores:
   - **0.674** against the original EvalPlus labels;
   - **0.725** against re-verified labels;
   - **0.824** against a paper-style "base tests only" oracle.

   That spread (0.15) is five times the largest gap between any two dynamic or hybrid detector variants we measured (≤ 0.031 on the same labels).
   The paper does not say how its MBPP ground truth was produced, and its MBPP has three asserts
   per task. Its reported 0.776 is therefore not comparable to a number measured against a 100+
   input oracle (T2, T3, T3b).
2. **5.3% of the public EvalPlus labels we started from were wrong, and they cost about 0.05 F1.**
   86 of 1,626 samples were labelled hallucinated only because of sandbox timeouts on Windows.
   All 86 pass every base+plus input when re-executed with generous limits. Scoring against the
   uncorrected labels lowers every dynamic system by 0.02–0.05 F1 (0.05 for the visible-test systems; T2 vs T3).
3. **Static analysis contributes almost nothing on this data, unlike in the paper.**
   - Static-only reaches F1 0.11 on the pool and 0.18 on the gold set. The paper reports 0.48.
   - Precision is fine (0.77–0.89). Recall is 6–10%, because most hallucinations in real model
     output are wrong-but-runnable logic (LDH/LFH: 547 of 708 in the pool), which no static rule sees.
   - Even a perfect static analyser could reach at most F1 0.37 on this pool, so the paper's 0.48
     is out of reach. Ours catches 19% of its own target types: well for missing modules (14/15),
     almost nothing for input-dependent types (DCH, SAH, PCH). Section 4.3, T7b.
   - Adding static to dynamic (SDHD vs Dynamic-only, visible tests) changes 25 of 1,626 pool
     verdicts, about equally right and wrong (12 vs 13, McNemar p = 1.0).
4. **Typing hallucinations from runtime evidence improves per-type F1 by +0.36.** This is our
   proposed change. The paper's SDHD gives every dynamic finding one of two types: wrong output →
   LDH, crash → LFH. If you instead map the observed exception to the taxonomy, per-type macro-F1
   on the gold set rises:
   - 0.132 → 0.491 (SDHD-T);
   - 0.132 → 0.505 (SDHD-EV);
   - the paired-bootstrap 95% CI of the gain is [+0.26, +0.48].

   Examples of the mapping: TypeError/AttributeError → DCH, IndexError/KeyError → SAH,
   undefined entry point → IH, missing import → ESH, time/stack limit → PCH.

   Binary detection is unchanged by construction.
5. **Execution-validated static analysis is a small, non-significant gain.** This is the second
   half of our proposal. We drop a static claim when the tests executed that exact line and
   nothing raised there. This removes 11 of the 20 SDHD false positives on the pool at the cost of
   5 true positives: precision 0.954 → 0.978, F1 0.724 → 0.725, McNemar p = 0.21. Before we fixed a
   scope bug in the static analyser (Section 4.3), the same filter removed 32 false alarms. The gain
   largely reflects how noisy the static stage is.
6. **More generated tests are not automatically better.** Type-aware input mutation with
   crash-only oracles adds 16 true and 45 false detections on the pool. Boundary mutants add a
   further 73 errors for 25 corrections. Both changes are significant (p = 3e-4 and p = 1e-6).
   Crashing on an input outside the specification is not a hallucination.
7. **Detection difficulty depends on the generating model.** With the same detector (SDHD-EV,
   visible tests, MBPP):
   - code from gpt-3.5-turbo: F1 **0.597** (26% hallucinated);
   - code from StarCoder: F1 **0.833** (52% hallucinated).

   Stronger models make subtler mistakes that prompt examples do not exercise (T6). The paper uses
   GPT-3.5 for detection but does not say which model generated the MBPP code it evaluates.
8. **The paper's LLM-generated tests mostly flag correct code.** SDHD with Algorithm 3 reaches F1
   0.723 (qwen2.5-coder:7b) and 0.718 (gemini-3.5-flash-lite) on the gold set, close to the paper's
   0.776. Precision, however, is only about 0.59: 55 of 69 clean items are flagged. The cause is the
   test oracle. Only 60% (qwen) and 76% (flash-lite) of the expected values the LLM writes are
   correct, and 51 of 55 (qwen) and 45 of 51 (flash-lite) false alarms fail only on tests that the
   reference solution fails as well. On the same items, the prompt's own examples are significantly
   better than LLM tests (54 vs 28 corrections, p = 0.005). Runtime typing still lifts per-type
   macro-F1 from 0.144 to 0.646 with LLM tests (Section 4.5).
9. **Confirmed on 400 held-out items: LLM-written expected values hurt; the prompt's examples are
   the better oracle.** On a frozen random 400 non-gold items, the paper's Algorithm 3 scores F1
   0.656 (P 0.50): it flags 71% of clean code, and 155 of its 162 false alarms are caused by wrong
   tests. Our rule SDHD-C (prompt examples as the value oracle, LLM inputs only for crashes and
   hangs; frozen on gold) beats it (0.725 vs 0.656, p = 1e-9). It is no better than simply running
   the prompt's examples, though (0.729, p = 0.14). Its apparent gain over that baseline on gold
   (0.805) was selection optimism. Runtime typing keeps a significant held-out gain
   (+0.23 [+0.14, +0.34] macro-F1 with LLM tests). Sections 4.5b–c.

---

## 2. How our evaluation data differs from the paper's

| | Paper (Table II) | This study |
|---|---|---|
| Benchmarks | MBPP (974 tasks), CodeHaluEval (699), HalluCode (5,664) | EvalPlus HumanEval+ (164 tasks) and MBPP+ (378 tasks) |
| Generated code | not stated for MBPP | 1,626 public EvalPlus samples: ChatGPT, CodeLlama-7B, StarCoder (HumanEval); GPT-3.5-turbo, DeepSeek-Coder, StarCoder (MBPP) |
| Tests per task | 3.0 (MBPP) | 1.0–2.1 visible in the prompt; 3.1–9.6 base; 109–758 base+plus |
| Ground truth | not described for MBPP; CodeHalu execution (CHE); manual (HC) | differential execution vs. the reference solution on all base+plus inputs, re-run with 20×/2 s per-input limits; plus a 150-item human/AI-adjudicated gold set with types |
| Hallucination rate | not reported | 57.3% HumanEval, 37.6% MBPP (re-verified); 51.6% / 27.8% with base tests only |
| Type mix | not reported | pool (v2 labeller): LFH 337, LDH 210, PCH 52, IH 43, DCH 32, ESH 15, SAH 15, CBH 4; gold: LDH 20, LFH 19, DCH 14, IH 14, PCH 6, ESH 4, SAH 4 |

Why we could not use the paper's data:
- MBPP ships neither generated code nor hallucination labels.
- HalluCode was never released.
- The CodeHaluEval copy available to us has 8,883 rows over 670 tasks (the paper says 699). It
  contains no generated-code field, so there is nothing for a detector to inspect.

**Where "hallucinated" stops being a property of the code.** On 139 pool samples (8.5%), the code
passes every base test and fails only on EvalPlus' extra inputs. Under the paper's three-assert
style of oracle these count as correct.

On the gold set, both annotators independently labelled 7 such samples Clean: they judged against
the requirement and its examples, and the code met them. The strict oracle says hallucinated. All
headline gold-set numbers use the human label. T1b reports the same 150 items under the oracle's
label.

---

## 3. What was implemented

| Component | Implementation | Faithfulness to the paper |
|---|---|---|
| Static stage | the repository's SSA analyser (CFG, dominators, φ-nodes, renaming) and six static rules for DCH, SAH, IH, ESH, PCH, CBH | rules follow Section III-C; one scope bug fixed (Section 4.3) |
| Dynamic stage, paper version | Algorithm 3: LLM requirement analysis on the requirement only, then black-box ECP/BVA test generation; union of suites across rounds; C_min = 10, I_max = 3 | faithful; we stop at the first failing round because line 10's union means later rounds cannot reverse a failure |
| Dynamic stage, LLM-free variants | prompt-visible examples (`visible`); plus type-aware crash-only mutants (`+mutants`); plus boundary values (`+boundary`) | added so the static/dynamic interplay can be measured on all 1,626 samples without an LLM |
| Aggregation | D_Output = O1 ∪ O2 (`SDHD`) | faithful |
| Typing | static types from static rules; dynamic: wrong output → LDH, crash/hang → LFH (`SDHD`) | faithful to Section III-D |
| Proposed: SDHD-T | same flags; type taken from the runtime exception when the dynamic stage fired | new |
| Proposed: SDHD-EV | SDHD-T, plus a static claim is dropped if its line executed under the tests without raising | new |
| Baselines | SelfCheckGPT-style sampling consistency; SAC3-style paraphrase + cross-check consistency | prompts adapted to code; CodeHalu not re-run (its benchmark has no generated code to inspect) |
| LLM | `qwen2.5-coder:7b` (local, Ollama) for all three LLM detectors; `gemini-3.5-flash-lite` (free API) for Algorithm 3, with its baselines still running. Temperature 0 for analysis and 0.7 for test generation; every response cached. Malformed JSON replies (Python literals, unescaped code) are repaired by re-quoting only, never re-asked | paper used GPT-3.5 |

Generated code runs in a child process with per-test thread timeouts and line coverage tracing
(`exec_harness.py`, `oracle_runner.py`).

---

## 4. Results

### 4.1 Against the paper's MBPP numbers (gold set, N = 150, human labels)

| System | P | R | F1 [95% CI] | Paper (MBPP) F1 |
|---|---:|---:|---|---:|
| Static-only | 0.889 | 0.099 | 0.178 [0.071, 0.292] | 0.480 |
| Dynamic-only [visible] | 0.960 | 0.593 | 0.733 [0.636, 0.812] | 0.724 |
| SDHD [visible] | 0.944 | 0.630 | 0.756 [0.667, 0.835] | 0.776 |
| SDHD-EV [visible] | 0.962 | 0.617 | 0.752 [0.656, 0.830] | – |
| SDHD [LLM tests, Alg. 3], qwen2.5-coder:7b | 0.583 | 0.951 | 0.723 [0.650, 0.788] | 0.776 |
| SelfCheck / SAC3, qwen2.5-coder:7b | 0.682 | 0.185 | 0.291 / 0.291 | 0.201 / 0.324 |

Dynamic-only and SDHD land within the paper's range, and the paper's values fall inside our CIs.
Static-only does not. Our detectors trade recall for precision:
- the paper reports P ≈ R (0.775 / 0.778);
- we get P ≈ 0.95 and R ≈ 0.6.

The missed hallucinations are almost all LDH/LFH whose failing inputs are not among the prompt's
examples. For example, the confusion matrix of SDHD-EV [visible] on gold shows 15 of 20 LDH
items predicted Clean.

### 4.2 Label definition and label noise (pool, N = 1,626)

| System | original labels (T3) | re-verified (T2) | base tests only (T3b) |
|---|---:|---:|---:|
| Static-only | 0.099 | 0.108 | 0.122 |
| Dynamic-only [visible] | 0.666 | 0.717 | 0.815 |
| SDHD [visible] | 0.675 | 0.724 | 0.814 |
| SDHD-EV [visible] | 0.674 | 0.725 | 0.824 |

Caveat on the base-only column: prompt examples are largely a subset of the base tests, so
the [visible] rows there are partly scored on their own tests. That is exactly the kind of
circularity a three-assert benchmark invites. The LLM-test rows on the gold set (T1c) are free of
it.

### 4.3 The static stage

**Why Static-only scores 0.11 (pool) / 0.18 (gold) against the paper's 0.48.** Two factors, which
T7b separates:

| True type | gold: flagged / items | pool: flagged / items |
|---|---:|---:|
| ESH (missing module / library) | 3 / 4 | **14 / 15** |
| IH (undefined / invented name) | 4 / 14 | 13 / 43 |
| DCH (type mismatch) | 0 / 14 | 2 / 32 |
| SAH (index / key error) | 0 / 4 | 1 / 15 |
| PCH (too slow / recursion) | 0 / 6 | 0 / 52 |
| CBH | 0 / 0 | 0 / 4 |
| LDH + LFH (wrong but runnable logic) | 1 / 39 | 11 / 547 |
| Clean (false alarms) | 1 / 69 | 12 / 918 |

1. **The dataset caps any static analyser.** In the pool, only 161 of 708 hallucinations (23%) are
   of the six static-detectable types; the rest is wrong-but-runnable logic. Even a perfect static
   analyser, catching all 161 with no false alarms, would reach recall 0.23 and **F1 at most
   0.37**, below the paper's 0.48. The EvalPlus tasks are short, self-contained functions with
   almost no external libraries, so the API and dependency hallucinations that static analysis
   catches best are rare (15 ESH in 1,626 samples). The paper's MBPP F1 of 0.48 cannot be
   reached on this distribution. This is the dataset effect.
2. **Our analyser also misses most of its own target types (19% pool, 17% gold).** It works for
   ESH (14 of 15) and partly for IH (about 30%). It finds almost nothing for DCH, SAH and PCH.
   Those failures depend on input values (which list length, which argument type, how large an
   input), which execution exposes and a conservative static rule cannot prove. The gold set
   over-samples these types: 52% of its hallucinations are static types, so its ceiling is 0.68.
   On gold, therefore, the low score (0.18) is mainly the analyser's weakness, not the data's. It
   stays precise throughout: 12 of 918 clean samples flagged.

So both explanations hold. On realistic code-generation data, most of the gap to the paper is
the distribution of hallucination types. The rest is a static stage that, like any rule-based one,
cannot see input-dependent failures. The paper does not report static recall per type, so this
part cannot be compared directly.

- T7: on the pool, static ESH, IH and SAH claims are always on hallucinated code (24/24, 16/16,
  3/3), but they rarely name the right type: 13 of 24 for ESH and 2 of 16 for IH. DCH and CBH
  claims are 50% and 40% precise. 17 of their 22 samples have every finding refuted by execution.
- **Bug found and fixed.** The inherited analyser registered a name as defined only once the
  visitor had reached its binding. That missed:
  - comprehension, `for`, `with` and unpacking targets;
  - lambda arguments;
  - functions defined later in the file.

  It reported, for example, `[c.upper() for c in s]` as an External Source Hallucination on `c`.
  This caused 25 of the 37 static false positives on the pool. A module-wide binding pre-pass
  (`StaticDetector.visit_Module`) removes them. The pre-fix results are kept in
  `results/study/STUDY_RESULTS_static_v1.md`. With the bug, SDHD-EV's execution check looked like
  a large precision win (0.908 → 0.972); without it, the gain is 0.954 → 0.978.

### 4.4 Proposed improvement: runtime-evidence typing (gold set, Table VII analogue)

| Type | support | Paper MBPP | SDHD [visible] | SDHD-T [visible] | SDHD-EV [visible] |
|---|---:|---:|---:|---:|---:|
| DCH | 14 | 0.798 | 0.000 | 0.786 | 0.815 |
| SAH | 4 | 0.479 | 0.000 | 0.333 | 0.400 |
| IH | 14 | 0.416 | 0.000 | 0.833 | 0.833 |
| ESH | 4 | 0.771 | 0.600 | 0.800 | 0.800 |
| PCH | 6 | 0.608 | 0.000 | 0.000 | 0.000 |
| LDH | 20 | 0.820 | 0.244 | 0.270 | 0.270 |
| LFH | 19 | 0.366 | 0.082 | 0.417 | 0.417 |
| macro (7 types) | | 0.608 | 0.132 | 0.491 | 0.505 |

(Exact values: see T4; the macro-F1 gain is +0.359 [+0.253, +0.462] for SDHD-T and
+0.373 [+0.257, +0.480] for SDHD-EV.)

The paper's SDHD can only produce DCH/SAH/IH/ESH/PCH/CBH from static analysis. In practice, most of
those hallucinations show up as exceptions at run time rather than as statically visible patterns.

What runtime typing cannot fix:
- **PCH:** these are slow programs whose failure needs large inputs, which visible tests do not
  contain.
- **LDH vs LFH:** this is a judgement about intent, not about the failure mode. The gold set
  separates them with a rule (R4: wrong-but-related logic vs lost context), which execution alone
  does not settle.

### 4.5 LLM components (gold set)

Two LLMs were run, both standing in for the paper's GPT-3.5:
- **qwen2.5-coder:7b**, run locally through Ollama. All three LLM detectors are complete on the 150 gold
  items. Tables: [STUDY_RESULTS__qwen2.5-coder-7b.md](results/study/STUDY_RESULTS__qwen2.5-coder-7b.md).
- **gemini-3.5-flash-lite**, on the free API tier. Algorithm 3 is complete; SelfCheck and SAC3 are
  still running under the daily quota, so its baseline rows are added later.

**Binary detection, gold labels** (T1; qwen unless stated):

| System | P | R | F1 [95% CI] | Paper (MBPP) F1 |
|---|---:|---:|---|---:|
| SDHD [visible] (no LLM, for reference) | 0.944 | 0.630 | 0.756 [0.667, 0.835] | 0.776 |
| SDHD [LLM tests, Alg. 3], qwen | 0.583 | 0.951 | 0.723 [0.650, 0.788] | 0.776 |
| SDHD [LLM tests, Alg. 3], flash-lite | 0.592 | 0.914 | 0.718 | 0.776 |
| SDHD [LLM tests, Alg. 3, valid inputs], qwen | 0.607 | 0.914 | 0.729 [0.653, 0.794] | – |
| SelfCheck, qwen | 0.682 | 0.185 | 0.291 [0.172, 0.404] | 0.201 |
| SAC3, qwen | 0.682 | 0.185 | 0.291 [0.180, 0.404] | 0.324 |

With LLM tests, SDHD and SDHD-EV give identical verdicts (McNemar 0 vs 0). The static stage adds
nothing that the LLM tests do not already flag. SelfCheck and SAC3 happen to have the same
confusion matrix on gold labels but differ on individual items (T1b: 0.309 vs 0.291).

What the numbers say:

1. **Algorithm 3 lands near the paper's F1 with a very different error profile.** The paper reports
   P ≈ R (0.775 / 0.778). Both of our LLMs give R > 0.9 and P ≈ 0.59. The 0.72 F1 hides an 80%
   false-alarm rate on clean code: qwen flags 55 of the 69 Clean items.
2. **The false alarms are wrong tests, not wrong code.** We re-ran each generated test against the
   benchmark's reference solution. This is analysis only; no detector sees the reference
   (`llm_test_validity.py`).

   | | qwen2.5-coder:7b | gemini-3.5-flash-lite |
   |---|---:|---:|
   | generated tests with a correct expected value | 980 / 1,635 (59.9%) | 1,261 / 1,660 (76.0%) |
   | false positives where every failing test also fails on the reference | **51 of 55** | **45 of 51** |

   Algorithm 3 asks the LLM for expected outputs from the requirement alone, and one wrong
   expected value out of about 12 tests is enough to flag correct code. A model with 16 points
   higher test accuracy (flash-lite) barely changes F1 (0.718 vs 0.723), because a test suite is
   only as good as its worst test. The paper does not report the oracle accuracy of its generated
   tests.
3. **Visible examples beat LLM tests on this data.** On the same 150 items, SDHD [visible] is right
   where SDHD [LLM tests] is wrong 54 times, and the reverse happens 28 times (McNemar p = 0.005).
   The prompt's own examples are a small but correct oracle.
4. **Dropping invalid-input tests helps a little but not significantly.** The `valid inputs`
   variant drops tests where the LLM predicted an exception the requirement never asks for, such as
   lists of unequal length: F1 0.723 → 0.729, 3 vs 7 changed verdicts, p = 0.34.
5. **SDHD beats the consistency baselines, but not significantly with a 7B model.** SDHD [LLM
   tests] is right where SelfCheck is wrong 64 times, and the reverse 50 times (p = 0.22); against
   SAC3 the split is 63 vs 49 (p = 0.22). Both baselines are precise but miss more than 80% of
   hallucinations. Our SelfCheck is above the paper's figure (0.291 vs 0.201) and our SAC3 is below
   it (0.291 vs 0.324), with CIs wide enough to cover both.
6. **The typing improvement holds with LLM tests** (T4). Per-type macro-F1 goes from 0.144 (SDHD) to
   0.646 (SDHD-T / SDHD-EV); the gain is +0.502 [+0.384, +0.603]. This is above the paper's 0.608,
   though on tiny per-type supports (Section 5). With LLM tests, PCH becomes detectable (F1 0.667):
   the generated large inputs trigger the time limit, which visible examples never do.

### 4.5b Proposed fix: trust the LLM's inputs, not its expected values (SDHD-C)

If the LLM's expected values are the problem, its inputs may still be useful. `oracle_robust.py`
scores twelve decision rules that change only when SDHD believes the LLM tests. Every rule keeps
`static OR dynamic`, and none of them sees the reference, the plus inputs or the labels. The rules:
- at least k failing tests;
- a minimum share of failing tests;
- a crash/hang oracle;
- each of the above combined with the visible examples.

The best rule on the gold set, **SDHD-C**, is: flag if static analysis fires, OR a prompt-visible
example fails, OR the code crashes or hangs on an LLM-generated input that the LLM did not expect to
raise. The LLM's expected values are ignored. Results on the gold set (qwen, T1 / T1b / T1c):

| System | P | R | F1 [95% CI], gold labels | F1, base+plus labels | F1, base-only labels |
|---|---:|---:|---|---:|---:|
| SDHD [visible] | 0.944 | 0.630 | 0.756 [0.667, 0.835] | – | – |
| SDHD [LLM tests, Alg. 3] (paper) | 0.583 | 0.951 | 0.723 [0.650, 0.788] | 0.764 | 0.626 |
| **SDHD-C** | **0.849** | **0.765** | **0.805** [0.734, 0.870] | **0.795** | **0.794** |

- **Against the paper's rule:** SDHD-C is right where the paper's rule is wrong 46 times, and the
  reverse happens 17 times (p = 0.0003). False alarms drop from 55 to 11, at the cost of 15 missed
  hallucinations.
- **Against SDHD [visible]:** 11 vs 8, p = 0.65. SDHD-C trades 8 more false alarms for 11 more
  detections. The gain is not significant on 150 items.
- **Per-type typing:** macro-F1 is 0.603 with runtime-evidence typing, on par with the paper's 0.608.

**Caveat.** The rule was picked as the best of twelve on these same 150 items. The gold numbers
above are therefore optimistic. The rule was frozen
(`results/study/oracle_robust_choice.json`) before the held-out run below was scored. The held-out
data confirm the gain over the paper's rule, but not the gain over SDHD [visible] (4.5c).

### 4.5c Held-out confirmation (random 400 non-gold items)

Algorithm 3 (qwen) was run on 400 pool items outside the gold set:
- The items were drawn with seed 42, stratified by benchmark and source model, and frozen in
  `gold/heldout400.json`.
- 42.8% of them are hallucinated, against 42.0% in the non-gold pool.
- Labels are the re-verified EvalPlus oracle.
- Tables: T8, [ORACLE_ROBUST.md](results/study/ORACLE_ROBUST.md),
  `llm_test_validity_heldout400.json` and `typing_heldout.json`.

| System | P | R | F1 [95% CI] |
|---|---:|---:|---|
| Static-only | 0.769 | 0.058 | 0.109 [0.047, 0.173] |
| SDHD [visible] (no LLM) | 0.936 | 0.596 | 0.729 [0.664, 0.782] |
| SDHD-EV [visible] | 0.962 | 0.596 | 0.736 [0.672, 0.789] |
| SDHD [LLM tests, Alg. 3] (paper) | 0.500 | 0.953 | 0.656 [0.604, 0.700] |
| SDHD [LLM tests, valid inputs] | 0.517 | 0.901 | 0.657 [0.603, 0.704] |
| **SDHD-C** (rule frozen on gold) | 0.812 | 0.655 | 0.725 [0.664, 0.780] |

**What held up out of sample:**

1. **The wrong-test finding, at almost three times the scale.** The paper's rule flags 163 of 229
   clean items (71%). Only 64.1% of qwen's 4,444 judged tests have a correct expected value. In 155
   of its 162 false alarms, every failing test also fails on the reference solution: the test is
   wrong, not the code.
2. **Visible examples beat the paper's LLM tests by a wider margin than on gold.** SDHD [visible]
   is right where the paper's rule is wrong 162 times; the reverse happens 67 times
   (p = 3e-10).
3. **SDHD-C beats the paper's rule** (0.725 vs 0.656): 143 vs 57 corrections, p = 1e-9.
4. **Runtime typing still helps.** Against the v2 labeller's types, macro-F1 gains +0.229
   [+0.143, +0.337] with LLM tests (0.194 → 0.423) and +0.177 [+0.104, +0.269] with visible tests.
   This is smaller than on gold, as an in-sample estimate predicts. The v2 labeller also reads
   exceptions, so it is not independent of runtime typing; the human-labelled gold set remains the
   primary evidence.

**What did not hold up:**
- **SDHD-C's advantage over SDHD [visible].** It vanishes on held-out data: 0.725 vs 0.729; [visible]
  is right 19 times where SDHD-C is wrong, against 10 the other way (p = 0.14). On gold SDHD-C
  looked 0.05 better. That was the optimism of picking the best of twelve rules on 150 items.
- **The honest conclusion.** Once the LLM's wrong expected values are neutralised, its inputs add
  nothing measurable over the prompt's own examples. Over the paper's method, SDHD-C's gain comes
  from *not* trusting LLM-written oracles, not from LLM-generated inputs.
- **Another rule did better on held-out data.** `vis+frac>=0.5` scored 0.743 there, the best
  held-out F1, but it was not the pre-registered choice and is not claimed.

### 4.6 Taxonomy labelling of the pool

The oracle-side labeller (`taxonomy_labeler_v2.py`) labels all 1,626 samples with a type, for the
pool-level type mix.

| Labeller | 9-class accuracy | κ (9 classes) | κ (5 families) | κ (binary) |
|---|---:|---:|---:|---:|
| Round 1 (`traceback_classifier`) | 0.693 | 0.600 | 0.708 | 0.782 |
| v2 | 0.827 | 0.769 | 0.858 | 0.905 |

The v2 rules were written after looking at round-1 errors on the same 150 items, so v2's figures
are an in-sample upper bound.

---

## 5. Threats to validity and disclosures

- **Annotator 2 is an AI.** The second annotator was a blind LLM pass (no access to Annotator 1's
  labels or to the automatic label), not a human. Inter-annotator κ (0.873 after round 2) is
  therefore human–AI agreement. The 14 disagreements were adjudicated with four written rules
  (R1–R4, `gold/ADJUDICATION.md`). Two of them were settled by re-execution: IDs 114 and 141 are
  both Clean.
- **The gold set rewards runtime typing somewhat by construction.** R1 and R3 refer to runtime
  behaviour, so a typer that reads exceptions is aligned with how the gold was defined. Also, two
  typing rules (missing entry point → IH; time/stack limit → PCH, per CodeHalu's definition) were
  corrected after seeing gold disagreements. The +0.36 macro-F1 gain is large compared with its CI,
  but should be confirmed on an independently labelled set.
- **Small LLMs instead of GPT-3.5.** The paper used GPT-3.5. We used a local 7B coder model
  (qwen2.5-coder:7b) and a free API model (`gemini-3.5-flash-lite`), because neither costs anything
  to run. The two give nearly the same Algorithm 3 F1 (0.723 vs 0.718) despite very different test
  accuracy (60% vs 76%), so the conclusions in 4.5 do not seem to hinge on the model. A stronger
  model could still write more correct expected values. LLM outputs are cached, so reruns are
  deterministic.
- **Visible-test leakage.** Prompt examples are part of the base tests (see 4.2). We never use
  plus inputs, reference solutions or oracle outputs in any detector.
- **Benchmark prompt errors.** HumanEval/116's docstring example contradicts its own reference.
  That is one false positive for every visible-test detector, and we did not remove it.
- **Scale.** The gold set has 150 items and some types have tiny support (SAH 4, ESH 4, PCH 6;
  no CBH). Per-type F1 for those types is very noisy.
- **Not replicated.** CodeHaluEval and HalluCode results (no generated code / not released);
  efficiency numbers (Table VIII); cross-file analysis (Phase 10, deferred).

## 6. Reproducing

```powershell
python reverify_oracle.py --workers 5
```

```powershell
python build_gold_labels.py
```

```powershell
python run_study.py run --detectors static,dyn_visible,dyn_mut,dyn_mut_b --set all --workers 4
```

```powershell
python taxonomy_labeler_v2.py
```

```powershell
python run_llm_budgeted.py --provider ollama --model qwen2.5-coder:7b --rpm 0 --rpd 0 --gold-only
```

```powershell
python llm_test_validity.py
```

```powershell
python oracle_robust.py
```

```powershell
python llm_test_validity.py --set heldout400
```

```powershell
python typing_heldout.py
```

```powershell
python run_study.py report
```

```powershell
python dataset_stats.py
```

Commands in order: re-verify labels (about 40 min) → gold labels → LLM-free detectors →
pool labels → LLM detectors (local Ollama, about 11 h for the gold set on an RTX 3050) → LLM test
validity check → tables T1–T7 → dataset comparison. The LLM runner also writes its own
`STUDY_RESULTS__<model>.md` when it finishes (`python run_study.py report --llm-model <model>`).

For Gemini instead of Ollama, run `python run_llm_budgeted.py --gold-only`. It reads
`GEMINI_API_KEY` or `GOOGLE_API_KEY` from `.env`, keeps under the daily quota, and sleeps until the
quota resets. `--provider groq` with `GROQ_API_KEY` also works. Every run resumes from cache, and
keys are read only from the environment or the gitignored `.env`.

**Security note:** a Google API key was committed in earlier history (commits d5fbb1e … d006083). It
has been removed from the working tree, but it remains in git history and must be rotated.
