# Replicating SDHD on EvalPlus: what we found

*December 2026. All numbers in this report come from the files in `results/study/`, and the full
write-up is the paper in `paper/main.tex`.*

## In short

SDHD's headline F1 reproduces on our data, but the explanation behind it does not. On EvalPlus the
static half of the detector barely does anything, and most of what the dynamic half flags as
"hallucinated" is correct code that fails a wrong test written by the LLM. We checked this with three
LLMs, from a 7B model up to a 120B one, and a better test-writing model doesn't make the problem go
away.

## Where this started

LLMs write code that looks right and isn't. Sometimes it calls a function that doesn't exist,
sometimes it reads past the end of a list, and sometimes it just returns the wrong answer. Yang et al.
call these *code hallucinations*. In their IEEE TSE 2026 paper they sort them into eight types and
propose SDHD to catch them. SDHD works in two stages:

- a **static stage**, which analyses the code without running it and looks for type, access, identity,
  import and resource problems;
- a **dynamic stage** (their Algorithm 3), where an LLM reads the task description, writes about a
  dozen tests with inputs and expected outputs, and runs the code on them. If any test fails, the
  code is flagged.

Code counts as hallucinated if either stage fires. On MBPP the paper reports an F1 of 0.776, ahead of
CodeHalu, SelfCheckGPT and SAC3.

## Why we didn't take that number at face value

When we read the paper closely, three things bothered us.

First, we couldn't tell what data the number came from. The paper doesn't say which model generated
the MBPP code it evaluates, or how the "hallucinated" labels were decided, and MBPP itself ships
neither.

Second, MBPP has only three asserts per task. "Hallucinated" there really means "failed one of three
tests", which lets a lot of subtle bugs through.

Third, nobody checks the tests. Algorithm 3 trusts whatever expected output the LLM writes, and the
paper never measures how often those expected outputs are actually right.

So we set out to rerun SDHD on data where we knew the generating model, the labels and the correct
answers, and see which of its conclusions held up. Where they didn't, we wanted to offer a fix rather
than just a complaint. That gave us four questions:

1. How much does the way you define "hallucinated" change the score? (RQ1)
2. What does the static stage actually contribute on realistic code, and why? (RQ2)
3. How reliable are the tests the LLM writes, and can we work around them? (RQ3)
4. Can we tell *which kind* of hallucination it is more accurately by looking at what happened at
   runtime? (RQ4)

## How we went about it

We worked through it in roughly this order.

**The data.** We used the model outputs that EvalPlus has released: 1,626 programs written by six
different models for 542 HumanEval+ and MBPP+ tasks. Every program comes with a reference solution
and hundreds of extra test inputs, which is exactly what MBPP is missing.

**The labels.** We re-ran every program against all the base and extended tests with generous time
limits. Rather than pick one definition of "hallucinated", we kept three, so we could see how much the
choice alone moves the score.

**Rebuilding SDHD.** The authors' code wasn't available, so we built SDHD from the paper's description:
the SSA-based static analyser with its six rules, Algorithm 3, the union rule, and the two baselines
(SelfCheckGPT and SAC3).

**A gold set.** We drew 150 programs, stratified by type and with a fixed seed. I labelled all 150 by
hand. A second, blind pass was done by an LLM, and the 14 cases where we disagreed were settled by
written rules. Agreement was κ = 0.873.

**Running the LLM parts.** The paper used GPT-3.5. We didn't have a budget for that, so we used
qwen2.5-coder:7b locally and gemini-3.5-flash-lite through its free tier, both on the gold set.

**Checking the tests.** This is where things got interesting. We took every test the LLM wrote and
ran it against the *reference* solution. If the reference fails a test, the test is wrong. This was
only for analysis; no detector ever sees the reference.

**Trying fixes.** We built two changes. SDHD-T reads the hallucination type from the runtime error.
For SDHD-C we tried 12 ways of trusting the LLM's tests less, picked the best one on the gold set and
froze it.

**A held-out test.** To make sure we weren't fooling ourselves, we drew 400 more programs with seed 42,
froze the list before running anything on it, and then tested the frozen rule there.

**A much bigger model.** To check whether a stronger LLM fixes things, we ran Algorithm 3 with
gpt-oss-120b on part of the held-out set.

**Understanding why.** Finally, we plotted false alarms against test accuracy and sorted every wrong
test by what went wrong.

Throughout, every comparison comes with bootstrap confidence intervals, and paired comparisons use
McNemar's test or a paired bootstrap.

Compared with the original paper, the main differences look like this:

| | SDHD paper | This replication |
|---|---|---|
| Data | MBPP; generating model and labelling not stated | 1,626 programs from 6 models on HumanEval+ / MBPP+ |
| Labels | 3 asserts per task | Re-run under 3 explicit definitions; 5.3% of public labels corrected |
| Evaluation | One set | 150-item hand-labelled gold set plus a frozen 400-item held-out set |
| Statistics | Point estimates | Confidence intervals and paired significance tests |
| Checking the tests | Not done | Every LLM test checked against the reference solution |
| LLMs | GPT-3.5 | qwen2.5-coder-7b, gemini-3.5-flash-lite, gpt-oss-120b |

## What got in the way

Not everything went smoothly, and some of these problems shaped the results, so they're worth
recording.

**We couldn't use the paper's own data.** MBPP has no generated code or labels, HalluCode was never
released, and the copy of CodeHaluEval we could get has no generated code in it. That's why we moved
to EvalPlus. It also means our results describe how SDHD behaves on a different, well-labelled
dataset; they don't prove the paper's own numbers wrong.

**The public labels had errors.** 86 of them (5.3%) marked programs as failing only because the
original sandbox timed out. When we re-ran them with sensible limits, every one passed. We also found
139 programs that pass every basic test but fail the extended ones, which is exactly the kind of bug
a three-assert benchmark never sees. And one HumanEval task (116) has a docstring example that
contradicts its own reference solution; we left it in and noted it rather than editing the benchmark.

**The static analyser we started from had a bug.** It treated names defined inside comprehensions,
loops, `with` blocks, lambdas, or later in the file as undefined. That one bug caused 25 of the 37
static false positives. We fixed it and report the fix.

**The 7B model's JSON was messy.** It often returned Python-style literals, missing commas or
unescaped code. We added a repair step that only fixes quoting and never changes content. All 1,743
cached replies now parse.

**Free tiers are slow and fragile.** Gemini's free tier allows about 475 requests a day, and SAC3 needs
about six per sample, so that run stopped at 35 of 150 and we left it out of the paper. A network
outage once burned a whole day's quota on failed calls, so failed calls are now retried and not
counted. On Groq we hit "request too large" errors and once mistook a token limit for a daily quota,
which put the run to sleep for 21 hours. With about 200k tokens a day, gpt-oss managed roughly 60
samples a day, so we stopped it at 151 of the 400. Because everything is cached, any run can be
stopped and picked up again where it left off.

**Some things limit how far we can push the conclusions.** The second annotator is an LLM, not a
second person. Picking the best of 12 rules on only 150 items is bound to look optimistic, which is
exactly why we froze the choice and tested it on held-out data. Two of the typing rules were adjusted
after looking at the gold set, so we quote the held-out typing gain rather than the gold one. And the
cross-file analyser, one of the original aims of the project, can't really be tested on single-file
EvalPlus tasks. It's implemented and passes its 13 unit tests, but it still needs a multi-file
benchmark.

## Finding 1: the definition of "hallucinated" matters more than the detector

Every program needs a true label before you can score a detector, and that label depends on which
tests you run. We kept three versions:

| Label definition | Programs counted as hallucinated (of 1,626) | What it means |
|---|---|---|
| Base-only | 569 | Fails the original few tests (closest to the paper's setting) |
| Re-verified (our default) | 708 | Fails the base or the extended tests, re-run by us |
| Original public | 794 | The labels EvalPlus published |

Then we scored the exact same detector outputs against each one:

| Detector | Original | Re-verified | Base-only |
|---|---|---|---|
| Dynamic-only [visible] | 0.666 | 0.717 | 0.815 |
| SDHD [visible] | 0.675 | 0.724 | 0.814 |
| SDHD-EV [visible] | 0.674 | 0.725 | 0.824 |

Nothing about the detector changes from column to column, yet its F1 swings by up to 0.15. Under any
single definition, the biggest gap between two detectors is 0.031. In other words, how you label the
data moves the score about five times more than which detector you use. Since the SDHD paper doesn't
say how its labels were made, it's hard to know what its 0.776 really means.

## Finding 2: the static stage barely contributes here

| | Paper | Ours (all 1,626) | Ours (gold set) |
|---|---|---|---|
| Static-only F1 | 0.48 | 0.108 | 0.178 |
| Best possible for a perfect static analyser | — | 0.37 | 0.68 |

Part of the gap is the data itself. 547 of the 708 hallucinations are logic errors: the code runs fine
and just gives the wrong answer. No static rule can see that. Even a perfect static analyser would top
out at an F1 of 0.37 on this data, so the paper's 0.48 simply isn't reachable here. The other part is
our analyser: it catches only 17–19% of the types it's designed for, mostly because those errors
depend on input values that only show up when the code runs.

This matters for everything that follows. If the static stage contributes almost nothing, then
SDHD's performance comes down to the dynamic stage, and that depends entirely on whether the tests
are right.

## Finding 3: the LLM's tests flag correct code

This is the main result. On the 400 held-out programs, with qwen writing the tests:

| Approach | Precision | Recall | F1 [95% CI] |
|---|---|---|---|
| Paper's Algorithm 3 | 0.500 | 0.953 | 0.656 [0.60, 0.70] |
| SDHD-C (our rule, frozen beforehand) | 0.812 | 0.655 | 0.725 [0.66, 0.78] |
| Just the examples in the prompt, no LLM | 0.936 | 0.596 | 0.729 [0.66, 0.78] |

The paper's method catches almost every hallucination, but only because it flags almost everything.
It flagged 162 of the 229 correct programs, 71% of them. Half of its alarms are false.

### What SDHD-C is

SDHD-C is our rule. The original flags code if *any* LLM test fails, even when it's the test that's
wrong. SDHD-C keeps everything else and only changes how far the LLM is trusted. It flags code when:

1. the static analyser fires (same as before), or
2. one of the examples in the task prompt fails (the task author wrote those, so they're reliable), or
3. the code crashes or hangs on an input the LLM came up with, and the LLM didn't say that input
   should raise an error.

It never uses the LLM's expected answers. A crash like an `IndexError` is a bug no matter what the
right answer is, so the LLM's inputs are still useful even when its answers aren't.

To keep this honest, we tried 12 candidate rules on the gold set, picked the best, wrote the choice
to `results/study/oracle_robust_choice.json`, and only then looked at the held-out data.

### Why lower recall still means a higher F1

F1 balances precision against recall. The paper's rule gets recall 0.95 by flagging nearly
everything, at precision 0.50. SDHD-C misses more hallucinations (recall 0.66), but 81% of its alarms
are real. That trade is worth it, and F1 goes from 0.656 to 0.725. In practice, nobody would use a
detector that raises an alarm on seven out of every ten correct programs, however good its recall.

### What "p ≈ 1e-9" means

That's not a rule. It's the result of McNemar's test, which compares two detectors on the same
programs by looking only at the cases where exactly one of them gets it right. SDHD-C was right and
the paper's rule wrong on 143 programs; the reverse happened on 57. If the two were really equally
good, a split that lopsided would turn up by chance about once in a billion times.

The same test against the prompt examples alone gives 10 against 19 (p = 0.14), which isn't
significant. So the honest takeaway is less "we built a better detector" and more "the LLM's expected
answers are what hurt". Stop trusting them, and you're back to about as good as the examples already
sitting in the prompt.

### Doesn't a bigger model fix this?

We expected it to help more than it did:

| Run | Tests that are correct | Correct programs flagged | False alarms with a wrong test |
|---|---|---|---|
| qwen 7B, gold | 60% | 80% (55 of 69) | 55 of 55 |
| qwen 7B, held-out | 64% | 71% (162 of 229) | 162 of 162 |
| gemini flash-lite, gold | 76% | 74% (51 of 69) | 49 of 51 |
| gpt-oss 120B, held-out* | 83% | 68% (44 of 65) | 44 of 44 |

![False-alarm rate against test accuracy](results/study/fa_vs_q.png)

Going from the smallest model to the largest, the share of correct tests goes up by 23 points, but
false alarms drop by only 12. Across all four runs, 310 of the 312 false alarms involve a test that
the reference solution fails too.

The reason is the decision rule. A program gets flagged if any one of roughly 12 tests fails, so all
12 have to be right. If test errors were independent, the chance of a false alarm would be
1 − q¹², which is still about 85% even when 83% of tests are correct. The real numbers come in a bit
lower, because wrong tests tend to bunch up on the same hard tasks, but they're still far too high to
be useful.

\*One caveat on gpt-oss. We stopped it at 151 programs because of Groq's daily token limit, and since
the run went through the list in order, those 151 are all 121 HumanEval+ held-out programs plus 30
MBPP+ ones. That's not a random sample, so treat it as mostly a HumanEval+ result. Compared with qwen
on exactly the same 151, the two models end up nearly level: F1 0.774 against 0.765 with the paper's
rule, and 0.735 against 0.738 with SDHD-C. Neither difference is significant.

### Stronger models get it wrong in a different way

When we sorted the wrong tests by what went wrong, the models split clearly:

| What went wrong | qwen, gold | flash-lite, gold | qwen, held-out | gpt-oss, held-out |
|---|---|---|---|---|
| Wrong expected value | 52% | 29% | 54% | 17% |
| Wrong type | 13% | 5% | 11% | 10% |
| Expects an exception the task never mentions | 9% | 35% | 14% | 53% |
| Uses an input the task rules out | 10% | 22% | 9% | 15% |

The small model mostly gets the answer wrong. The bigger models mostly get the answer right but
invent requirements, like raising a `ValueError` on an empty list when the task never asks for one.
Either way, correct code fails the test. That points to a cheap fix we haven't tried yet: throw out
any test that expects an exception the task description doesn't mention.

## Finding 4: a better way to name the hallucination (SDHD-T)

### The problem

Saying *that* code is hallucinated is only half the job. The paper also names *which kind* it is. But
in SDHD, the dynamic stage only ever produces two labels: LDH (wrong output) or LFH (crash or hang).
Every other type has to come from the static stage, which, as Finding 2 shows, hardly ever fires
here. So SDHD almost never names those other types, even when they're present.

### What we changed

SDHD-T makes exactly the same yes/no decisions as SDHD. The only difference is that it reads the
type off the error the program actually threw:

| What happened at runtime | Type assigned |
|---|---|
| `TypeError` or `AttributeError` | DCH, data compliance |
| `IndexError` or `KeyError` | SAH, structure access |
| The required function is missing | IH, identity |
| An import is missing | ESH, external source |
| Time or recursion limit reached | PCH, physical constraint |
| Runs but returns the wrong value | LDH, logic deviation |
| Any other crash | LFH, logic breakdown |

### How we know it works

For each type we measured how well the detector finds that type among all the programs (a
one-vs-rest F1), then averaged across types so rare ones count as much as common ones (macro-F1). To
test whether the improvement is real, we resampled the same programs 2,000 times and recomputed the
difference each time. If the 95% range of that difference stays above zero, the gain isn't luck.

On the gold set (150 programs, labelled by hand):

| Type | Paper (reported) | SDHD [visible] | SDHD-T [visible] | SDHD [Alg. 3] | SDHD-T [Alg. 3] |
|---|---|---|---|---|---|
| DCH | 0.798 | 0.000 | 0.786 | 0.000 | 0.684 |
| SAH | 0.479 | 0.000 | 0.333 | 0.000 | 0.462 |
| IH | 0.416 | 0.000 | 0.833 | 0.000 | 0.923 |
| ESH | 0.771 | 0.600 | 0.800 | 0.600 | 1.000 |
| PCH | 0.608 | 0.000 | 0.000 | 0.000 | 0.667 |
| LDH | 0.820 | 0.244 | 0.270 | 0.300 | 0.370 |
| LFH | 0.366 | 0.082 | 0.417 | 0.105 | 0.417 |
| **Average (7 types)** | 0.608 | **0.132** | **0.491** | **0.144** | **0.646** |

That's a gain of +0.359 [+0.253, +0.462] with the prompt's examples and +0.502 [+0.384, +0.603]
with the LLM's tests.

On the 400 held-out programs (types from the automatic labeller):

| Type (how many) | SDHD [visible] | SDHD-T [visible] | SDHD [Alg. 3] | SDHD-T [Alg. 3] |
|---|---|---|---|---|
| DCH (5) | 0.200 | 0.600 | 0.200 | 0.296 |
| SAH (3) | 0.000 | 0.000 | 0.000 | 0.174 |
| IH (8) | 0.154 | 0.857 | 0.154 | 0.824 |
| ESH (4) | 0.800 | 0.889 | 0.800 | 1.000 |
| PCH (10) | 0.000 | 0.000 | 0.000 | 0.286 |
| CBH (1) | 0.000 | 0.000 | 0.000 | 0.182 |
| LDH (43) | 0.224 | 0.244 | 0.233 | 0.266 |
| LFH (97) | 0.018 | 0.220 | 0.165 | 0.353 |
| **Average (8 types)** | **0.174** | **0.351** | **0.194** | **0.423** |

Here the gain is +0.177 [+0.104, +0.269] with the prompt's examples and +0.229 [+0.143, +0.337]
with the LLM's tests.

### What this tells us

All four confidence ranges sit well above zero, so the improvement is real. Most of it comes from
types where SDHD scored exactly zero: the identity type (IH), for instance, goes from 0.154 to 0.857
on held-out data. With the LLM's tests, SDHD-T reaches 0.646 on the gold set, above the paper's own
0.608. It's the one place we beat their number. The LLM's tests also make the resource type (PCH)
detectable, because their large inputs hit the time limit, which the small prompt examples never do.
And it's free: no extra LLM calls, and no change to any yes/no decision.

There are caveats, and the paper states them too. The gain shrinks from +0.50 on gold to +0.23 on
held-out data, partly because two of the typing rules were adjusted after looking at the gold set, so
+0.23 is the number to quote. The held-out types come from an automatic labeller that also looks at
exceptions, which flatters SDHD-T a little. And plain logic errors stay hard for everyone (around
0.25–0.37), because a wrong answer doesn't come with an error message to read.

## What's still left

- **Author details in the paper.** These are placeholders in three lines at the top of
  `paper/main.tex`.
- **A second human annotator.** This would replace the LLM's blind pass on the gold set.
- **The rest of the gpt-oss run.** It stopped at 151 of 400. Finishing it would cover MBPP+ properly
  and tighten the confidence ranges.
- **The Gemini SAC3 baseline.** It stopped at 35 of 150. It would complete the baseline table, but no
  conclusion depends on it.
- **A filter for invented requirements.** The idea is to drop generated tests that expect exceptions
  or inputs the task never mentions. It's suggested in the paper's discussion but not built yet, and
  it would be a cheap next experiment.
- **The cross-file analyser.** It's built and unit-tested, but it needs a multi-file benchmark before
  it can be evaluated.

## Reproducing the numbers

Everything above can be regenerated from the cached outputs without calling any LLM:

```
python run_study.py report --llm-model qwen2.5-coder:7b
python oracle_robust.py
python llm_test_validity.py --set heldout400
python test_oracle_analysis.py
```
