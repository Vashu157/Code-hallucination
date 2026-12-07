# Findings report: replicating SDHD on EvalPlus

*Status as of 8 Dec 2026. Every number comes from files in `results/study/`. The paper is in `paper/main.tex`.*

**Contents**
1. The claim in one sentence
2. Background: the problem SDHD solves
3. The problem we set out to study
4. Approach, step by step
5. What we did differently from the paper
6. Problems we ran into and how we handled them
7. Findings 1–4
8. What is still open
9. Reproduce

## The claim in one sentence

SDHD's headline F1 reproduces. But on EvalPlus its static half contributes almost nothing, and its
dynamic half mostly detects **wrong LLM-generated tests rather than wrong code**. This holds across
three LLMs from 7B to 120B parameters, and a better test-writing model does not fix it.

## Background: the problem SDHD solves

LLMs write code that looks right but is not: calling functions that don't exist, indexing past the
end of a list, or returning the wrong answer. Yang et al. call these **code hallucinations**, sort
them into 8 types, and propose **SDHD** (IEEE TSE 2026) to detect them automatically:

- **Static stage:** analyse the code without running it (SSA form, six rules) to find type, access,
  identity, import and resource errors.
- **Dynamic stage (Algorithm 3):** an LLM reads the task description, writes about 12 tests with
  inputs and expected outputs, and the code is run on them. Any failing test flags the code.
- **Decision:** the code is hallucinated if either stage fires.

They report F1 0.776 on MBPP, ahead of CodeHalu, SelfCheckGPT and SAC3.

## The problem we set out to study

The paper's number is hard to interpret, for three reasons:

1. **The data is not specified.** The paper does not say which model generated the MBPP code or how
   the hallucination labels were made. MBPP itself ships neither.
2. **The labels are weak.** MBPP has 3 asserts per task, so "hallucinated" there means "fails one of
   three tests". Subtle errors pass.
3. **The test oracle is never checked.** Algorithm 3 trusts the LLM's expected outputs, but the paper
   never measures whether those expected outputs are correct.

**Goal:** replicate SDHD on data where the generating model, the labels and the reference solutions
are all known, and find out which of its conclusions survive. Where they don't, propose a fix.

Four research questions:

| RQ | Question |
|---|---|
| RQ1 | How much do the label definition and label noise change measured performance? |
| RQ2 | What does the static stage contribute on realistic model output, and why? |
| RQ3 | How reliable are the tests the LLM writes, and can their weakness be avoided? |
| RQ4 | Can the hallucination *type* be predicted better from runtime evidence? |

## Approach, step by step

| Step | What we did | Why |
|---|---|---|
| 1. Data | Took EvalPlus's released model outputs: 1,626 programs from 6 models on 542 HumanEval+ / MBPP+ tasks | Known generating model, a reference solution and hundreds of extra test inputs per task |
| 2. Labels | Re-executed every program on all base and extended inputs with generous time limits; kept three label definitions | To measure how much the label definition alone moves F1 (RQ1) |
| 3. Re-implementation | Rebuilt SDHD from the paper's description: SSA static analyser with six rules, Algorithm 3, union rule, and the SelfCheckGPT and SAC3 baselines | The authors' code was not available |
| 4. Gold set | Drew 150 samples (stratified, fixed seed). Annotator 1 (the author) labelled them by hand; Annotator 2 was a blind LLM; 14 disagreements settled by written rules (κ = 0.873) | A trustworthy, human-checked set for the LLM experiments |
| 5. LLM runs | Ran Algorithm 3 and the baselines with qwen2.5-coder:7b (local) and gemini-3.5-flash-lite (free API) on the gold set | The paper used GPT-3.5; we needed free or local models |
| 6. Test-oracle check | Re-ran every LLM-generated test against the reference solution (analysis only; no detector sees it) | To find out *why* Algorithm 3 has so many false alarms (RQ3) |
| 7. Proposed fixes | Designed SDHD-T (type from the runtime error) and scored 12 oracle-robust rules on gold; froze the best as SDHD-C | A fix is more convincing than a criticism alone |
| 8. Held-out test | Drew 400 further samples (seed 42), froze the list, then ran Algorithm 3 on them and scored the frozen rule | To check that gold-set results are not overfitting |
| 9. Larger model | Ran Algorithm 3 with gpt-oss-120b on 151 held-out samples | To test whether a stronger model removes the problem |
| 10. Explanation | Plotted false alarms against test accuracy; categorised every wrong test | To explain *why* a stronger model doesn't help |
| 11. Statistics | Bootstrap 95% CIs, exact McNemar, paired bootstrap throughout | So every comparison has a significance test |

## What we did differently from the paper

| | SDHD paper (Yang et al., TSE 2026) | This replication |
|---|---|---|
| Data | MBPP; the code-generating model and the labelling are not stated | 1,626 programs from 6 models, EvalPlus (HumanEval+ / MBPP+) |
| Labels | 3 asserts per task | Re-executed under 3 explicit definitions; 5.3% of public labels corrected |
| Evaluation sets | One set | 150-item human-adjudicated gold set + frozen random 400-item held-out set |
| Statistics | Point estimates | Bootstrap 95% CIs, exact McNemar, paired bootstrap |
| Test-oracle check | None | Every LLM test re-run on the reference solution (analysis only) |
| LLMs | GPT-3.5 | qwen2.5-coder-7b, gemini-3.5-flash-lite, gpt-oss-120b |

## Problems we ran into and how we handled them

**Data and labels**

| Problem | Effect | How we handled it |
|---|---|---|
| The paper's datasets are not usable: MBPP has no generated code or labels, HalluCode was never released, the CodeHaluEval copy has no generated-code field | We could not run on the paper's data | Used EvalPlus, where code, model and reference are all known; stated in the paper that we test a different distribution |
| 86 public EvalPlus labels (5.3%) were wrong because the original sandbox timed out | Every dynamic detector lost 0.02–0.05 F1 | Re-executed all 1,626 programs with time limits of max(2 s, 20× the reference's time) |
| 139 programs pass every base test but fail extended inputs | A few-assert oracle calls them correct | Kept three label definitions and reported all of them (Finding 1) |
| HumanEval/116's docstring example contradicts its own reference | One false positive for every visible-test detector | Kept it and documented it, rather than editing the benchmark |

**Implementation**

| Problem | Effect | How we handled it |
|---|---|---|
| The authors' code is not available | Our version may differ from theirs | Implemented strictly from the paper's description; listed it as a threat to validity |
| Scope bug in the inherited static analyser: names bound in comprehensions, loops, `with`, lambdas or later definitions were treated as undefined | Caused 25 of 37 static false positives | Fixed with a binding pre-pass; reported the bug and its effect |
| The local 7B model often returned malformed JSON (Python literals, missing commas, unescaped code) | Samples failed to parse | Layered repair that only re-quotes, never changes content; all 1,743 cached replies now parse |
| Paths containing spaces broke subprocess calls | The report step failed | Switched to argument-list `subprocess` calls |

**LLM access and cost**

| Problem | Effect | How we handled it |
|---|---|---|
| No GPT-3.5 budget | Could not use the paper's model | Used qwen (local), gemini-flash-lite (free) and gpt-oss-120b (free Groq tier) |
| Gemini free tier: about 475 requests/day | SAC3 (≈ 6 calls per sample) stopped at 35/150 | Dropped the SAC3 flash-lite row from the paper; the claims don't depend on it |
| A network outage after a restart used up the Gemini quota on failed calls | A day's budget lost | Network errors are now retried and refunded, not counted |
| Groq: "request too large" (413) and a token-per-day limit mistaken for a request quota (a 21-hour sleep) | Runs stalled | Sized replies to the 8k tokens/min limit; wait only for the rolling window |
| Groq's ~200k tokens/day allow only ~60 samples/day | gpt-oss covers 151 of 400 held-out samples, mostly HumanEval+ | Compared gpt-oss with qwen only on the same 151 samples, and say so |
| Every runner can be interrupted (laptop restarts) | Lost progress | All replies cached; runs resume where they stopped; one runner per model enforced with a lock |

**Validity**

| Problem | Effect | How we handled it |
|---|---|---|
| No second human annotator | Agreement is human-vs-LLM | Annotator 2 ran blind; disagreements settled by written rules; disclosed in the paper |
| Choosing the best of 12 rules on 150 items is optimistic | SDHD-C's gold advantage (0.805) could be luck | Froze the choice, then tested on 400 unseen samples. It held against the paper's rule but not against visible tests, and we report exactly that |
| Two typing rules were corrected after looking at gold | The gold typing gain is partly in-sample | Quote the held-out gain (+0.23), not the gold one (+0.50) |
| The independent-error formula 1 − q^n over-predicts false alarms | A naive claim would be wrong | Present it as an upper bound; show the measured points (Figure) |
| The cross-file analyser cannot be evaluated on single-file EvalPlus | That original project aim is not tested | Implemented and unit-tested (13 tests); evaluation left to a multi-file benchmark |

## Finding 1: the label definition matters more than the method

**What "how hallucinated is defined" means.** To score a detector, every program needs a true label:
hallucinated or not. That label comes from running tests against the program, and which tests you
run changes the answer:

| Label definition | Hallucinated (of 1,626) | Meaning |
|---|---|---|
| Base-only | 569 | Fails the original few tests (close to MBPP's 3 asserts, the paper's setting) |
| Re-verified (our default) | 708 | Fails base **or** extended EvalPlus tests, re-run by us with generous time limits |
| Original public | 794 | EvalPlus's published labels |

The same detector outputs, scored against each label set (pool, N = 1,626):

| System | Original | Re-verified | Base-only |
|---|---|---|---|
| Dynamic-only [visible] | 0.666 | 0.717 | 0.815 |
| SDHD [visible] | 0.675 | 0.724 | 0.814 |
| SDHD-EV [visible] | 0.674 | 0.725 | 0.824 |

- One detector's F1 moves by up to **0.15** (0.674 → 0.824) without any change to the detector.
- The largest gap between any two detector variants under one label set is **0.031**.
- So the label definition matters about five times more than the method.
- The SDHD paper does not say how its labels were made, so its 0.776 is hard to interpret.

**Label noise.** 86 of the 1,626 public labels (5.3%) are wrong. All are MBPP+ programs marked as
failing only because the original sandbox timed out; all pass every test when re-run.

**Why base-only inflates F1.** 139 programs pass every base test but fail extended inputs. A
few-assertion oracle calls them correct, and these are exactly the subtle errors detectors miss.

## Finding 2: the static stage is nearly inert on this data

| | Paper | Ours (pool) | Ours (gold) |
|---|---|---|---|
| Static-only F1 | 0.48 | **0.108** | 0.178 |
| Ceiling of a *perfect* static analyser | — | 0.37 | 0.68 |

- 547 of 708 hallucinations in the pool are logic errors, which no static rule can see. So 0.48 is
  unreachable on this distribution.
- Our analyser also catches only 17–19% of its own target types.

**Consequence:** almost all of SDHD's performance here comes from the dynamic stage, so its quality
depends entirely on whether the tests are right.

## Finding 3 (main): the LLM-written tests flag correct code

Held-out 400, qwen:

| System | Precision | Recall | F1 [95% CI] |
|---|---|---|---|
| Paper's Algorithm 3 | **0.500** | 0.953 | 0.656 [0.60, 0.70] |
| SDHD-C (ours, frozen before the run) | 0.812 | 0.655 | 0.725 [0.66, 0.78] |
| Prompt examples only, no LLM | 0.936 | 0.596 | 0.729 [0.66, 0.78] |

- Algorithm 3 flags **71% of correct programs**: 162 of 229.
- SDHD-C beats the paper's rule (p ≈ 1e-9) but not the prompt-example baseline (p = 0.14).

### What SDHD-C is (our own rule)

The paper's rule flags a program if **any** LLM-generated test fails, including tests whose expected
answer the LLM got wrong. SDHD-C ("C" for crash) changes only how far the LLM's tests are trusted.
It flags a program if:

1. the static analyser fires (unchanged from SDHD), **or**
2. an example given in the task prompt fails (those answers come from the task author, so they are
   trustworthy), **or**
3. the program **crashes or hangs** on an input the LLM generated, and the LLM did not say that input
   should raise an error.

The LLM's *expected values* are never used. A crash such as an `IndexError` is a bug whatever the
right answer is, so the LLM's inputs stay useful even when its answers are wrong.

**How it was chosen fairly.** We scored 12 candidate rules on the 150-item gold set (e.g. "flag only
if ≥ k tests fail", "flag only on crashes"), picked the best, and froze the choice in
`results/study/oracle_robust_choice.json`. Only then did we score it on the 400 held-out samples.

### Lower recall, but higher F1

F1 balances precision and recall:

- **The paper's rule** reaches recall 0.95 by flagging almost everything. Precision 0.50 means half
  its alarms are on correct code.
- **SDHD-C** misses more hallucinations (recall 0.66), but 81% of its alarms are right. The precision
  gain outweighs the recall loss, so F1 rises from 0.656 to 0.725.
- **In practice,** a detector that flags 7 of every 10 correct programs is not usable, however high
  its recall.

### What "p ≈ 1e-9" means

It is not a rule. It is the result of **McNemar's test**, which compares two detectors on the same
samples. Only the samples where exactly one of them is right count:

| | Samples |
|---|---|
| SDHD-C right, paper's rule wrong | 143 |
| Paper's rule right, SDHD-C wrong | 57 |

If the two detectors were equally good, a 143 vs 57 split would occur by chance with probability
about 0.000000001. So SDHD-C being better is not luck.

Against the prompt examples alone, the split is 10 vs 19 (p = 0.14), which is not significant. The
real lesson is that the LLM's expected values hurt: once you stop trusting them, you are back to
roughly the quality of the examples already in the prompt.

### Does a bigger model fix it? No.

| Run | Test accuracy q | Correct programs flagged | False alarms with ≥ 1 wrong test |
|---|---|---|---|
| qwen-7b, gold | 0.60 | 80% (55/69) | 55/55 |
| qwen-7b, held-out | 0.64 | 71% (162/229) | 162/162 |
| gemini-flash-lite, gold | 0.76 | 74% (51/69) | 49/51 |
| **gpt-oss-120b, held-out\*** | **0.83** | **68% (44/65)** | 44/44 |

![False-alarm rate vs test accuracy](results/study/fa_vs_q.png)

- Test accuracy rises **23 points**, while false alarms fall only **12 points**.
- **310 of 312** false alarms contain a test that the reference solution also fails.
- **Why:** Algorithm 3 flags a program if *any* of about 12 tests fails, so every single test must
  be right. If errors were independent, P(false alarm) = 1 − q¹². Observed rates sit below that
  curve because wrong tests cluster on hard tasks, but they are still far too high.
- \*gpt-oss covers 151 held-out samples: the run was stopped at Groq's daily token limit. They are
  **not a random subset**: the run went through the list in benchmark order, so they are all 121
  HumanEval+ held-out samples plus 30 MBPP+. Treat the gpt-oss result as mostly a HumanEval+
  result. Paired
  with qwen on the same 151, the F1 values are 0.774 vs 0.765 (paper rule) and 0.735 vs 0.738
  (SDHD-C); no difference is significant.

### Stronger models are wrong in a different way

Share of each model's wrong tests:

| Cause | qwen gold | flash-lite gold | qwen held-out | gpt-oss held-out |
|---|---|---|---|---|
| Wrong expected value | 52% | 29% | 54% | 17% |
| Wrong type | 13% | 5% | 11% | 10% |
| **Expects an unspecified exception** | 9% | 35% | 14% | **53%** |
| Input outside the specification | 10% | 22% | 9% | 15% |

The small model miscomputes answers. The stronger models invent defensive behaviour, such as
`ValueError` on empty input, that the task never asks for. Both kinds of test fail on correct code.

## Finding 4: our improvement, runtime-evidence typing (SDHD-T)

### The task

Detecting *that* code is hallucinated is one task. The paper also assigns *which kind* it is, from
its 8-type taxonomy. In SDHD, every finding of the dynamic stage is typed as only one of two
things: LDH (wrong output) or LFH (crash or hang). The other types, DCH, SAH, IH and PCH, can only
come from the static stage, and on this data the static stage almost never fires (Finding 2). So
SDHD rarely produces those types even when they are present.

### Our change (SDHD-T)

SDHD-T keeps every yes/no decision of SDHD and changes only the type label. It reads it from the
error the program actually raised when it ran:

| Runtime evidence | Assigned type |
|---|---|
| `TypeError`, `AttributeError` | DCH, data compliance |
| `IndexError`, `KeyError` | SAH, structure access |
| Required function missing | IH, identity |
| Missing import | ESH, external source |
| Time or recursion limit hit | PCH, physical constraint |
| Runs but returns a wrong value | LDH, logic deviation |
| Any other crash | LFH, logic breakdown |

### How we prove it with numbers

**Metric.** For each type we compute a one-vs-rest F1: how well the detector finds exactly that type
among all samples. Macro-F1 is the plain average over the types, so rare types count as much as
common ones.

**Significance.** A paired bootstrap: 2,000 resamples of the same items, recomputing
macro-F1(SDHD-T) − macro-F1(SDHD) each time. If the 95% interval of the difference excludes 0, the
gain is real.

**Gold set** (150 items, human labels):

| Type | Paper (reported) | SDHD [visible] | SDHD-T [visible] | SDHD [Alg. 3] | SDHD-T [Alg. 3] |
|---|---|---|---|---|---|
| DCH | 0.798 | 0.000 | 0.786 | 0.000 | 0.684 |
| SAH | 0.479 | 0.000 | 0.333 | 0.000 | 0.462 |
| IH | 0.416 | 0.000 | 0.833 | 0.000 | 0.923 |
| ESH | 0.771 | 0.600 | 0.800 | 0.600 | 1.000 |
| PCH | 0.608 | 0.000 | 0.000 | 0.000 | 0.667 |
| LDH | 0.820 | 0.244 | 0.270 | 0.300 | 0.370 |
| LFH | 0.366 | 0.082 | 0.417 | 0.105 | 0.417 |
| **Macro (7 types)** | 0.608 | **0.132** | **0.491** | **0.144** | **0.646** |

| Comparison | Gain | 95% CI |
|---|---|---|
| SDHD → SDHD-T, visible tests | +0.359 | [+0.253, +0.462] |
| SDHD → SDHD-T, LLM tests | +0.502 | [+0.384, +0.603] |

**Held-out set** (400 unseen samples, automatic type labels):

| Type (support) | SDHD [visible] | SDHD-T [visible] | SDHD [Alg. 3] | SDHD-T [Alg. 3] |
|---|---|---|---|---|
| DCH (5) | 0.200 | 0.600 | 0.200 | 0.296 |
| SAH (3) | 0.000 | 0.000 | 0.000 | 0.174 |
| IH (8) | 0.154 | 0.857 | 0.154 | 0.824 |
| ESH (4) | 0.800 | 0.889 | 0.800 | 1.000 |
| PCH (10) | 0.000 | 0.000 | 0.000 | 0.286 |
| CBH (1) | 0.000 | 0.000 | 0.000 | 0.182 |
| LDH (43) | 0.224 | 0.244 | 0.233 | 0.266 |
| LFH (97) | 0.018 | 0.220 | 0.165 | 0.353 |
| **Macro (8 types)** | **0.174** | **0.351** | **0.194** | **0.423** |

| Comparison | Gain | 95% CI |
|---|---|---|
| SDHD → SDHD-T, visible tests | +0.177 | [+0.104, +0.269] |
| SDHD → SDHD-T, LLM tests | +0.229 | [+0.143, +0.337] |

### What the numbers show

- **The gain is significant everywhere.** None of the four confidence intervals comes near 0.
- **It is largest where SDHD scores exactly 0.** DCH, SAH, IH and PCH can now be found at all; IH,
  for example, goes from 0.154 to 0.857 on held-out data.
- **With LLM tests, SDHD-T reaches 0.646 on gold, above the paper's reported 0.608.** This is the one
  place where our system outperforms the paper's own number. LLM tests also make PCH detectable,
  because their large inputs hit the time limit, which the prompt's examples never do.
- **It costs nothing.** No extra LLM calls, and the yes/no detection decisions are identical.

### Caveats, stated in the paper too

- The gain is smaller on held-out data (+0.23) than on gold (+0.50). Two typing rules were corrected
  after looking at gold disagreements, so the gold number is partly in-sample. **The held-out number
  is the one to quote.**
- The held-out type labels come from an automatic labeller that also reads exceptions, so they are
  not fully independent of SDHD-T.
- Logic errors (LDH) stay hard for every method (about 0.25–0.37): a wrong value carries no exception
  to read.

## What is still open

| Item | Status | Why it matters |
|---|---|---|
| Paper author details | Placeholders, set in three lines at the top of `paper/main.tex` | Needed before submission |
| Leaked Google API key in git history | Must be rotated | The repository URL is in the paper, so the repo will be read by others |
| Gemini SAC3 baseline | 35/150, dropped from the paper | Would complete the baseline table; no claim depends on it |
| gpt-oss on the rest of the held-out set and on gold | 151/400, stopped | Would make the gpt-oss result cover MBPP+ and narrow the CIs |
| Human second annotator | Not started | Replaces the AI annotator in the gold set |
| Grounding filter for generated tests | Proposed in the paper's Discussion, not built | Drop tests whose expected exception or input class is not in the task text; a cheap next experiment |
| Cross-file analyser | Implemented, 13 unit tests, **not evaluated** | EvalPlus is single-file; needs a multi-file benchmark |

## Reproduce

```
python run_study.py report --llm-model qwen2.5-coder:7b
python oracle_robust.py
python llm_test_validity.py --set heldout400
python test_oracle_analysis.py
```

All of these run offline from the cached outputs. None calls an LLM.
