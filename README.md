# Code Hallucination Detection — SDHD Replication Study

Replication and robustness study of **SDHD** (Yang et al., *"Advancing LLM-Generated Code Reliability: A Hybrid Approach for Hallucination Detection"*, IEEE TSE 52(2), 2026) on **1,626 EvalPlus programs** (`HumanEval+` and `MBPP+`).

Accompanying draft paper: [`paper/main.tex`](paper/main.tex) (*"What Changes When the Data and the Labels Change? A Replication of Hybrid Hallucination Detection for LLM-Generated Code"*).  
Plain-language summary: [`FINDINGS_REPORT.md`](FINDINGS_REPORT.md) | Detailed technical log: [`REPLICATION_STUDY.md`](REPLICATION_STUDY.md).

---

## Summary of Findings

On EvalPlus outputs with known generating models and re-executed test oracles, SDHD's headline binary F1 (`~0.72` on our gold set vs. `0.776` reported on MBPP) is reproducible in magnitude, **but not in substance**:

1. **RQ1 — Label definitions dominate detector differences:** Scoring identical detector outputs under three explicit label sets (`Original` public EvalPlus = 794 hallucinated, `Re-verified base+plus` = 708, `Base-only` = 569) swings F1 by **0.15** (`0.674` to `0.824` for `SDHD-EV [visible]`), five times larger than the `<= 0.031` difference between detector variants under any single definition. Re-execution also caught **86 / 1,626 (5.3%)** false MBPP+ timeout labels and **139** samples that pass basic prompt/base tests but fail extended EvalPlus `plus` tests.
2. **RQ2 — Static analysis contributes very little on self-contained code:** Static-only F1 is **0.108** on the 1,626-item pool (`0.178` on gold) vs. `0.480` reported. Because **547 / 708 (77%)** pool hallucinations are runnable logic errors (`LDH`/`LFH`), even a theoretically perfect static analyser is capped at **0.37 F1** (`0.68` on gold). Fixed a module-scope AST bug in [`static_analysis.py`](static_analysis.py) that caused `25 / 37` static false positives; after fixing, adding the static stage changes `25 / 1,626` pool verdicts (`13` helped, `12` hurt; McNemar `p = 1.0`).
3. **RQ3 — LLM-written tests flag most clean programs (7B to 120B):** Checking every Algorithm 3 test against the task's reference solution ([`llm_test_validity.py`](llm_test_validity.py), [`test_oracle_analysis.py`](test_oracle_analysis.py)) reveals per-test accuracy `q` of `59.9%` (`qwen2.5-coder:7b` gold), `64.1%` (`qwen` held-out), `76.0%` (`gemini-3.5-flash-lite` gold), and `82.7%` (`gpt-oss-120b`, partial held-out). Because Algorithm 3 flags a program if *any* of `~12` tests fail, **68–80% of clean code is falsely flagged** (`71%` = `162/229` on held-out with `qwen`; `310 / 312` false alarms across all four runs contain at least one test the reference also fails). Stronger models stop miscomputing values (`52–54%` on `qwen`) and instead **invent unspecified exceptions** (`35%` on `flash-lite`, `53%` on `gpt-oss-120b`).
   - **Proposed crash-only oracle (`SDHD-C`):** Frozen from 12 candidate rules on gold ([`oracle_robust.py`](oracle_robust.py)), `SDHD-C` flags on static findings, prompt visible-example failures, or unexpected crashes/hangs on LLM inputs while ignoring LLM expected return values. On the frozen 400-item held-out set, `SDHD-C` lifts F1 over Algorithm 3 (`0.725` vs. `0.656`, precision `0.812` vs. `0.500`, `p = 1.03e-9`), **but does not beat running the prompt's visible examples alone** (`0.729`, `p = 0.14`).
4. **RQ4 — Runtime-evidence typing (`SDHD-T`) works out of sample:** Standard SDHD maps all dynamic failures to `LDH` or `LFH`, leaving static rules to assign the rest. [`SDHD-T`](study_report.py) (using runtime evidence captured by [`detect_study.py`](detect_study.py)) preserves binary verdicts and assigns taxonomy types directly from observed exceptions, missing entry points, and timeouts at zero extra LLM cost:
   - **Gold set (7 types present):** macro-F1 improves from `0.132 -> 0.491` (`+0.359 [+0.253, +0.462]`) with visible tests and `0.144 -> 0.646` (`+0.502 [+0.384, +0.603]`) with Algorithm 3 (`qwen`).
   - **Held-out 400 (8 types, automatic v2 labeller):** macro-F1 improves from `0.174 -> 0.351` (`+0.177 [+0.104, +0.269]`) with visible tests and `0.194 -> 0.423` (`+0.229 [+0.143, +0.337]`) with Algorithm 3.

---

## Taxonomy (8 Hallucination Types)

| Code | Name | Runtime / Code Signal (used by `SDHD-T` & v2 labeller) |
|---|---|---|
| `DCH` | Data Compliance Hallucination | Type/attribute incompatibility (`TypeError`, `AttributeError`) |
| `SAH` | Structure Access Hallucination | Invalid indexing/slicing/key lookup (`IndexError`, `KeyError`, zero-step slice) |
| `IH` | Identity Hallucination | Missing target entry point, shadowed builtin, undefined identifier |
| `ESH` | External Source Hallucination | Missing module / library import (`ImportError`, `ModuleNotFoundError`, stdlib `NameError`) |
| `PCH` | Physical Constraint Hallucination | Execution timeout (after 20x/2s verification) or `RecursionError` / `MemoryError` |
| `CBH` | Computational Boundary Hallucination | Arithmetic / numeric boundary error (`ZeroDivisionError`, `OverflowError`, `ValueError` in math domain) |
| `LDH` | Logic Deviation Hallucination | Executes without crashing, fails some tests / wrong output logic |
| `LFH` | Logic Breakdown Hallucination | Fatal logic failure, non-executable stub, or fails broadly / uncategorized runtime error |

---

## Dataset & Evaluation Splits

| Split / Set | Size | Ground-Truth Source & Notes |
|---|---|---|
| **EvalPlus Pool** | `1,626` | `492` HumanEval+ (`164` tasks: `chatgpt`, `code-llama-7b`, `starcoder`) + `1,134` MBPP+ (`378` tasks: `gpt-3.5-turbo`, `deepseek-coder`, `starcoder`) |
| **Gold Set** | `150` | Stratified sample adjudicated into 9 classes (`81` hallucinated, `69` clean) in [`gold/gold_labels_150.json`](gold/gold_labels_150.json); A1 (human) + blind A2 (LLM), `κ = 0.873` 9-class / `0.933` binary; 14 disagreements resolved in [`gold/ADJUDICATION.md`](gold/ADJUDICATION.md) |
| **Held-Out Set** | `400` | Seed-42 stratified non-gold pool draw (`42.8%` hallucinated) frozen in [`gold/heldout400.json`](gold/heldout400.json) prior to `SDHD-C` evaluation |

---

## Repository Layout

```text
.
├── paper/
│   ├── main.tex                  # Draft IEEEtran paper
│   ├── refs.bib                  # BibTeX references
│   └── fa_vs_q.pdf               # Figure: false-alarm rate vs. test accuracy q
├── presentation/
│   └── SDHD_replication.pptx     # 15-slide project presentation
├── gold/
│   ├── oracle_reverified.json    # Re-executed base+plus verdicts for all 1,626 pool items
│   ├── gold_labels_150.json      # Adjudicated 150-item gold labels
│   ├── heldout400.json           # Frozen 400-item held-out split (seed=42)
│   ├── pool_labels_v2.json       # Automatic oracle-side taxonomy labels (all 1,626)
│   └── ADJUDICATION.md           # Gold labeling rules (R1–R4) & disagreement log
├── results/study/
│   ├── STUDY_RESULTS.md          # Main metric tables T1–T7b (gemini-3.5-flash-lite LLM rows)
│   ├── STUDY_RESULTS__qwen2.5-coder-7b.md  # Full tables including T8 (heldout400) for Qwen 7B
│   ├── ORACLE_ROBUST.md          # Gold rule selection & held-out evaluation for SDHD-C
│   ├── TEST_ORACLE_ANALYSIS.md   # Wrong-test taxonomy & 1 - q^n failure analysis (+ fa_vs_q.png)
│   ├── DATASET_COMPARISON.md     # Pool vs. SDHD paper benchmark comparison (Table II analogue)
│   ├── raw/                      # Cached LLM-free outputs (static, dyn_visible, dyn_mut, dyn_mut_b)
│   ├── raw_qwen2.5-coder-7b/     # Cached Qwen 7B runs (gold + heldout400)
│   ├── raw_gemini-3.5-flash-lite/# Cached Flash-Lite runs (gold: dyn_llm, selfcheck, 35/150 sac3)
│   └── raw_openai-gpt-oss-120b/  # Partial cached GPT-OSS-120B held-out run (151/400)
├── data/                         # Bundled sample fixtures (downloaded EvalPlus records are gitignored)
├── static_analysis.py            # SSA-based static analyser (6 rules + scope fix)
├── detect_study.py               # Detector implementations (static, visible, mutants, Alg. 3, baselines)
├── run_study.py                  # Study runner, bootstrap CIs (2,000), exact McNemar, CLI reporting
├── study_report.py               # Composes SDHD, SDHD-T, SDHD-EV tables and metrics JSON
├── oracle_robust.py              # 12 candidate oracle-robust rules + frozen SDHD-C evaluation
├── llm_test_validity.py          # Checks generated LLM tests against EvalPlus reference solutions
├── test_oracle_analysis.py       # Plots P(FA) vs q and categorizes wrong LLM-generated tests
├── typing_heldout.py             # Evaluates SDHD-T per-type macro-F1 on heldout400
├── dataset_stats.py              # Reproduces dataset & label-definition statistics
├── reverify_oracle.py            # Re-executes all 1,626 pool samples with generous timeouts
├── build_gold_labels.py          # Locks adjudicated 150-item gold labels & ADJUDICATION.md
├── taxonomy_labeler_v2.py        # Oracle-side pool type labeller for scale-up analysis
├── fetch_multi_model_benchmarks.py # Fetches & converts official EvalPlus releases into data/evalplus/
├── llm_client.py                 # Rate-limited, SHA-256 disk-cached client (Gemini / Groq / Ollama)
├── run_llm_budgeted.py           # Resumable quota-aware runner for free-tier APIs & local Ollama
├── cross_file_analyzer.py        # Prototype multi-file static analyzer (implemented, unit-tested only)
├── FINDINGS_REPORT.md            # Accessible plain-English summary of results and open items
├── new_report.md                 # Alternate narrative summary
└── REPLICATION_STUDY.md          # Complete technical study report
```

> **Note:** `SDHD_Final_Report.md` is an older superseded report containing early overclaims and should be ignored. Exploratory prototypes (`cli.py`, `sdhd_pipeline.py`, `evaluate_rq1.py`, `evaluate_rq3.py`, `ablation.py`) predate the final [`run_study.py`](run_study.py) replication harness.

---

## Environment & Setup

Tested with **Python 3.13.2** on Windows. There is currently no `requirements.txt`; external libraries used across the scripts are:

```bash
pip install evalplus numpy pandas scikit-learn matplotlib python-dotenv requests psutil google-genai groq
```

- Minimal installs work if you only run offline reports:
  - [`run_study.py`](run_study.py), [`oracle_robust.py`](oracle_robust.py), [`typing_heldout.py`](typing_heldout.py), [`dataset_stats.py`](dataset_stats.py): Python stdlib + `numpy` (requires `data/evalplus/*_records.json` — see below).
  - [`llm_test_validity.py`](llm_test_validity.py), [`test_oracle_analysis.py`](test_oracle_analysis.py): additionally need `evalplus` (and `matplotlib` for `test_oracle_analysis.py`).
  - API SDKs (`google-genai`, `groq`) are only needed when running live LLM queries.

Because downloaded EvalPlus outputs under `data/evalplus/` are gitignored, populate them once on a fresh clone (no LLM calls required):

```bash
python fetch_multi_model_benchmarks.py
```

---

## Reproducing Paper Tables & Figures (Offline)

All detector predictions and raw LLM test suites are checked in under [`results/study/`](results/study/), so every table and figure in [`paper/main.tex`](paper/main.tex) can be regenerated without querying any LLM:

```bash
# 1. Regenerate main metric tables (qwen2.5-coder:7b includes heldout400 T8; default is gemini-3.5-flash-lite)
python run_study.py report --llm-model qwen2.5-coder:7b
python run_study.py report

# 2. Oracle-robust rule selection on gold + frozen SDHD-C evaluation on heldout400
python oracle_robust.py

# 3. Validate LLM-generated tests against reference solutions
python llm_test_validity.py --set gold
python llm_test_validity.py --set heldout400

# 4. Wrong-test error breakdown & false-alarm curve (writes results/study/fa_vs_q.png & paper/fa_vs_q.pdf)
python test_oracle_analysis.py

# 5. Held-out per-type macro-F1 for SDHD-T
python typing_heldout.py --model qwen2.5-coder:7b

# 6. Benchmark comparison statistics (DATASET_COMPARISON.md)
python dataset_stats.py
```

---

## Re-Running Detection From Scratch (Optional)

### 1. LLM-free pipeline (re-verifies oracles, gold labels, static + visible/mutant detectors)
On Windows PowerShell:
```powershell
.\run_all_llmfree.ps1
```
Or step by step:
```bash
python reverify_oracle.py --workers 5
python build_gold_labels.py
python run_study.py run --detectors static,dyn_visible,dyn_mut,dyn_mut_b --set all --workers 5
python taxonomy_labeler_v2.py
```

### 2. LLM-based detectors (`dyn_llm`, `selfcheck`, `sac3`)
Configure credentials in `.env` or environment variables ([`llm_client.py`](llm_client.py)):
- `GOOGLE_API_KEY` or `GEMINI_API_KEY` (for Gemini)
- `GROQ_API_KEY` (for Groq)
- `LLM_PROVIDER` (`gemini` | `groq` | `ollama`), `LLM_MODEL`, `OLLAMA_HOST` (default `http://localhost:11434`)
- Rate & budget controls: `LLM_RPM` (default `8`), `LLM_RPD`, `LLM_WAIT_FOR_RESET=1`, `LLM_OFFLINE=1` (serve cache only)

Run via the quota-aware resumable orchestrator ([`run_llm_budgeted.py`](run_llm_budgeted.py)):
```bash
# Check progress
python run_llm_budgeted.py --status

# Local Ollama example (no rate limits)
python run_llm_budgeted.py --provider ollama --model qwen2.5-coder:7b --rpm 0 --rpd 0

# Direct subset run (e.g., held-out 400)
python run_study.py run --detectors dyn_llm --set heldout400
```

---

## Tests & Multi-File Prototype

Unit tests for the cross-file static analyzer prototype pass locally (`13 passed`):

```bash
python -m pytest -q test_phase10_cross_file.py
```

Note that [`cross_file_analyzer.py`](cross_file_analyzer.py) is implemented and unit-tested, **but has not yet been benchmarked on a multi-file evaluation suite** because EvalPlus contains single-function Python tasks. *(Note: [`test_oracle_analysis.py`](test_oracle_analysis.py) is an analysis script matching pytest filename conventions rather than a unit test file; invoke individual unit test modules explicitly rather than bare `pytest`.)*

---

## Current Status & Known Limitations

- **Paper metadata:** Author name, affiliation, and email in lines 24–26 of [`paper/main.tex`](paper/main.tex) remain placeholders prior to submission.
- **Gold Annotator 2:** Blind Annotator 2 on the 150-item gold set was an LLM rather than a second human annotator; replacing `annotator2_label` in `data/audit_150_samples_double_annotated.xlsx` and re-running [`build_gold_labels.py`](build_gold_labels.py) swaps in a human rater cleanly.
- **Partial API runs due to free-tier limits:** `openai/gpt-oss-120b` on `heldout400` stopped at **151 / 400** items (`121` HumanEval+ and `30` MBPP+ in task order) under Groq's daily token cap, and `gemini-3.5-flash-lite` `sac3` stopped at **35 / 150** gold items (excluded from tables). Both are safely resumable from cached `.jsonl` outputs.
- **Held-out typing proxy:** Per-type evaluation on `heldout400` ([`typing_heldout.py`](typing_heldout.py)) compares against automatic `pool_labels_v2.json` labels, which also read runtime exceptions and are therefore not fully independent of `SDHD-T`.
