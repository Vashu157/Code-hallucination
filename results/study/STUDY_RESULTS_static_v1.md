# SDHD replication study — results

Recomputed from `results/study/raw/*.jsonl` by `python run_study.py report`. Binary task = flag a sample as hallucinated (any of the 8 types) vs clean.

### T1. Binary detection on the adjudicated gold set (N = 150)

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 150 | 0.600 | 0.111 | **0.188** [0.084, 0.298] | 9 | 6 | 72 | 63 |
| Dynamic-only [visible] | 150 | 0.960 | 0.593 | **0.733** [0.636, 0.812] | 48 | 2 | 33 | 67 |
| Dynamic-only [visible+mutants] | 150 | 0.925 | 0.605 | **0.731** [0.639, 0.809] | 49 | 4 | 32 | 65 |
| Dynamic-only [visible+mutants+boundary] | 150 | 0.810 | 0.630 | **0.708** [0.622, 0.789] | 51 | 12 | 30 | 57 |
| SDHD [visible] | 150 | 0.867 | 0.642 | **0.738** [0.647, 0.812] | 52 | 8 | 29 | 61 |
| SDHD [visible+mutants] | 150 | 0.841 | 0.654 | **0.736** [0.648, 0.810] | 53 | 10 | 28 | 59 |
| SDHD [visible+mutants+boundary] | 150 | 0.753 | 0.679 | **0.714** [0.629, 0.789] | 55 | 18 | 26 | 51 |
| SDHD-T [visible] | 150 | 0.867 | 0.642 | **0.738** [0.647, 0.812] | 52 | 8 | 29 | 61 |
| SDHD-T [visible+mutants] | 150 | 0.841 | 0.654 | **0.736** [0.648, 0.810] | 53 | 10 | 28 | 59 |
| SDHD-T [visible+mutants+boundary] | 150 | 0.753 | 0.679 | **0.714** [0.629, 0.789] | 55 | 18 | 26 | 51 |
| SDHD-EV [visible] | 150 | 0.943 | 0.617 | **0.746** [0.655, 0.825] | 50 | 3 | 31 | 66 |
| SDHD-EV [visible+mutants] | 150 | 0.911 | 0.630 | **0.745** [0.655, 0.821] | 51 | 5 | 30 | 64 |
| SDHD-EV [visible+mutants+boundary] | 150 | 0.803 | 0.654 | **0.721** [0.634, 0.797] | 53 | 13 | 28 | 56 |

Paper, MBPP column: SDHD P/R/F1 = 0.775/0.778/0.776; Static-only 0.473/0.487/0.48; Dynamic-only 0.75/0.7/0.724; CodeHalu F1 0.496, SelfCheck 0.201, SAC3 0.324.

### T1b. Same 150 items, labels = re-verified EvalPlus oracle (base+plus; 88 positive)

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 150 | 0.600 | 0.102 | **0.175** [0.078, 0.278] | 9 | 6 | 79 | 56 |
| Dynamic-only [visible] | 150 | 0.960 | 0.545 | **0.696** [0.601, 0.777] | 48 | 2 | 40 | 60 |
| Dynamic-only [visible+mutants] | 150 | 0.925 | 0.557 | **0.695** [0.603, 0.772] | 49 | 4 | 39 | 58 |
| Dynamic-only [visible+mutants+boundary] | 150 | 0.857 | 0.614 | **0.715** [0.629, 0.791] | 54 | 9 | 34 | 53 |
| SDHD [visible] | 150 | 0.867 | 0.591 | **0.703** [0.613, 0.779] | 52 | 8 | 36 | 54 |
| SDHD [visible+mutants] | 150 | 0.841 | 0.602 | **0.702** [0.613, 0.776] | 53 | 10 | 35 | 52 |
| SDHD [visible+mutants+boundary] | 150 | 0.795 | 0.659 | **0.720** [0.639, 0.791] | 58 | 15 | 30 | 47 |
| SDHD-T [visible] | 150 | 0.867 | 0.591 | **0.703** [0.613, 0.779] | 52 | 8 | 36 | 54 |
| SDHD-T [visible+mutants] | 150 | 0.841 | 0.602 | **0.702** [0.613, 0.776] | 53 | 10 | 35 | 52 |
| SDHD-T [visible+mutants+boundary] | 150 | 0.795 | 0.659 | **0.720** [0.639, 0.791] | 58 | 15 | 30 | 47 |
| SDHD-EV [visible] | 150 | 0.943 | 0.568 | **0.709** [0.614, 0.786] | 50 | 3 | 38 | 59 |
| SDHD-EV [visible+mutants] | 150 | 0.911 | 0.580 | **0.708** [0.615, 0.784] | 51 | 5 | 37 | 57 |
| SDHD-EV [visible+mutants+boundary] | 150 | 0.848 | 0.636 | **0.727** [0.644, 0.802] | 56 | 10 | 32 | 52 |

### T1c. Same 150 items, labels = base tests only (paper-style few-assert oracle; 63 positive). Caveat: the prompt's visible examples are largely a subset of the base tests, so the [visible] rows are partly scored on their own tests here; the LLM-test and baseline rows are not.

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 150 | 0.467 | 0.111 | **0.179** [0.062, 0.295] | 7 | 8 | 56 | 79 |
| Dynamic-only [visible] | 150 | 0.940 | 0.746 | **0.832** [0.750, 0.901] | 47 | 3 | 16 | 84 |
| Dynamic-only [visible+mutants] | 150 | 0.887 | 0.746 | **0.810** [0.724, 0.881] | 47 | 6 | 16 | 81 |
| Dynamic-only [visible+mutants+boundary] | 150 | 0.778 | 0.778 | **0.778** [0.694, 0.853] | 49 | 14 | 14 | 73 |
| SDHD [visible] | 150 | 0.817 | 0.778 | **0.797** [0.709, 0.868] | 49 | 11 | 14 | 76 |
| SDHD [visible+mutants] | 150 | 0.778 | 0.778 | **0.778** [0.685, 0.850] | 49 | 14 | 14 | 73 |
| SDHD [visible+mutants+boundary] | 150 | 0.699 | 0.810 | **0.750** [0.662, 0.825] | 51 | 22 | 12 | 65 |
| SDHD-T [visible] | 150 | 0.817 | 0.778 | **0.797** [0.709, 0.868] | 49 | 11 | 14 | 76 |
| SDHD-T [visible+mutants] | 150 | 0.778 | 0.778 | **0.778** [0.685, 0.850] | 49 | 14 | 14 | 73 |
| SDHD-T [visible+mutants+boundary] | 150 | 0.699 | 0.810 | **0.750** [0.662, 0.825] | 51 | 22 | 12 | 65 |
| SDHD-EV [visible] | 150 | 0.925 | 0.778 | **0.845** [0.763, 0.912] | 49 | 4 | 14 | 83 |
| SDHD-EV [visible+mutants] | 150 | 0.875 | 0.778 | **0.824** [0.740, 0.892] | 49 | 7 | 14 | 80 |
| SDHD-EV [visible+mutants+boundary] | 150 | 0.773 | 0.810 | **0.791** [0.706, 0.864] | 51 | 15 | 12 | 72 |

### T2. Binary detection on the EvalPlus pool (N = 1626, re-verified labels)

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 1626 | 0.637 | 0.092 | **0.160** [0.127, 0.196] | 65 | 37 | 643 | 881 |
| Dynamic-only [visible] | 1626 | 0.980 | 0.565 | **0.717** [0.686, 0.746] | 400 | 8 | 308 | 910 |
| Dynamic-only [visible+mutants] | 1626 | 0.887 | 0.588 | **0.707** [0.675, 0.735] | 416 | 53 | 292 | 865 |
| Dynamic-only [visible+mutants+boundary] | 1626 | 0.779 | 0.626 | **0.694** [0.665, 0.722] | 443 | 126 | 265 | 792 |
| SDHD [visible] | 1626 | 0.908 | 0.610 | **0.730** [0.701, 0.758] | 432 | 44 | 276 | 874 |
| SDHD [visible+mutants] | 1626 | 0.834 | 0.633 | **0.720** [0.691, 0.748] | 448 | 89 | 260 | 829 |
| SDHD [visible+mutants+boundary] | 1626 | 0.744 | 0.667 | **0.703** [0.675, 0.730] | 472 | 162 | 236 | 756 |
| SDHD-T [visible] | 1626 | 0.908 | 0.610 | **0.730** [0.701, 0.758] | 432 | 44 | 276 | 874 |
| SDHD-T [visible+mutants] | 1626 | 0.834 | 0.633 | **0.720** [0.691, 0.748] | 448 | 89 | 260 | 829 |
| SDHD-T [visible+mutants+boundary] | 1626 | 0.744 | 0.667 | **0.703** [0.675, 0.730] | 472 | 162 | 236 | 756 |
| SDHD-EV [visible] | 1626 | 0.972 | 0.579 | **0.726** [0.695, 0.755] | 410 | 12 | 298 | 906 |
| SDHD-EV [visible+mutants] | 1626 | 0.882 | 0.602 | **0.715** [0.685, 0.744] | 426 | 57 | 282 | 861 |
| SDHD-EV [visible+mutants+boundary] | 1626 | 0.777 | 0.640 | **0.702** [0.672, 0.729] | 453 | 130 | 255 | 788 |

### T3. Same systems scored against the ORIGINAL pool labels (86 of 1626 labels differ)

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 1626 | 0.667 | 0.086 | **0.152** [0.120, 0.184] | 68 | 34 | 726 | 798 |
| Dynamic-only [visible] | 1626 | 0.980 | 0.504 | **0.666** [0.635, 0.695] | 400 | 8 | 394 | 824 |
| Dynamic-only [visible+mutants] | 1626 | 0.898 | 0.530 | **0.667** [0.636, 0.695] | 421 | 48 | 373 | 784 |
| Dynamic-only [visible+mutants+boundary] | 1626 | 0.803 | 0.576 | **0.671** [0.641, 0.698] | 457 | 112 | 337 | 720 |
| SDHD [visible] | 1626 | 0.914 | 0.548 | **0.685** [0.656, 0.714] | 435 | 41 | 359 | 791 |
| SDHD [visible+mutants] | 1626 | 0.849 | 0.574 | **0.685** [0.656, 0.713] | 456 | 81 | 338 | 751 |
| SDHD [visible+mutants+boundary] | 1626 | 0.771 | 0.616 | **0.685** [0.658, 0.712] | 489 | 145 | 305 | 687 |
| SDHD-T [visible] | 1626 | 0.914 | 0.548 | **0.685** [0.656, 0.714] | 435 | 41 | 359 | 791 |
| SDHD-T [visible+mutants] | 1626 | 0.849 | 0.574 | **0.685** [0.656, 0.713] | 456 | 81 | 338 | 751 |
| SDHD-T [visible+mutants+boundary] | 1626 | 0.771 | 0.616 | **0.685** [0.658, 0.712] | 489 | 145 | 305 | 687 |
| SDHD-EV [visible] | 1626 | 0.972 | 0.516 | **0.674** [0.644, 0.703] | 410 | 12 | 384 | 820 |
| SDHD-EV [visible+mutants] | 1626 | 0.892 | 0.543 | **0.675** [0.645, 0.704] | 431 | 52 | 363 | 780 |
| SDHD-EV [visible+mutants+boundary] | 1626 | 0.801 | 0.588 | **0.678** [0.649, 0.706] | 467 | 116 | 327 | 716 |

### T3b. Same systems scored against BASE-TESTS-ONLY labels (the paper-style oracle: 569 hallucinated vs 708 with base+plus; 139 hallucinations are only exposed by EvalPlus' extra inputs)

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 1626 | 0.510 | 0.091 | **0.155** [0.118, 0.192] | 52 | 50 | 517 | 1007 |
| Dynamic-only [visible] | 1626 | 0.975 | 0.699 | **0.815** [0.788, 0.840] | 398 | 10 | 171 | 1047 |
| Dynamic-only [visible+mutants] | 1626 | 0.855 | 0.705 | **0.773** [0.745, 0.798] | 401 | 68 | 168 | 989 |
| Dynamic-only [visible+mutants+boundary] | 1626 | 0.724 | 0.724 | **0.724** [0.695, 0.752] | 412 | 157 | 157 | 900 |
| SDHD [visible] | 1626 | 0.876 | 0.733 | **0.798** [0.772, 0.824] | 417 | 59 | 152 | 998 |
| SDHD [visible+mutants] | 1626 | 0.782 | 0.738 | **0.759** [0.731, 0.786] | 420 | 117 | 149 | 940 |
| SDHD [visible+mutants+boundary] | 1626 | 0.677 | 0.754 | **0.713** [0.684, 0.740] | 429 | 205 | 140 | 852 |
| SDHD-T [visible] | 1626 | 0.876 | 0.733 | **0.798** [0.772, 0.824] | 417 | 59 | 152 | 998 |
| SDHD-T [visible+mutants] | 1626 | 0.782 | 0.738 | **0.759** [0.731, 0.786] | 420 | 117 | 149 | 940 |
| SDHD-T [visible+mutants+boundary] | 1626 | 0.677 | 0.754 | **0.713** [0.684, 0.740] | 429 | 205 | 140 | 852 |
| SDHD-EV [visible] | 1626 | 0.967 | 0.717 | **0.823** [0.797, 0.848] | 408 | 14 | 161 | 1043 |
| SDHD-EV [visible+mutants] | 1626 | 0.851 | 0.722 | **0.781** [0.753, 0.807] | 411 | 72 | 158 | 985 |
| SDHD-EV [visible+mutants+boundary] | 1626 | 0.724 | 0.742 | **0.733** [0.703, 0.760] | 422 | 161 | 147 | 896 |

### T4. Per-type F1 on the gold set (Table VII analogue; one-vs-rest at sample level)

| Type | support | paper MBPP | Static-only | SDHD [visible] | SDHD [visible+mutants] | SDHD [visible+mutants+boundary] | SDHD-T [visible] | SDHD-T [visible+mutants] | SDHD-T [visible+mutants+boundary] | SDHD-EV [visible] | SDHD-EV [visible+mutants] | SDHD-EV [visible+mutants+boundary] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DCH | 14 | 0.798 | 0.000 | 0.000 | 0.000 | 0.000 | 0.786 | 0.759 | 0.647 | 0.815 | 0.786 | 0.667 |
| SAH | 4 | 0.479 | 0.000 | 0.000 | 0.000 | 0.000 | 0.333 | 0.182 | 0.400 | 0.400 | 0.200 | 0.429 |
| IH | 14 | 0.416 | 0.000 | 0.000 | 0.000 | 0.000 | 0.833 | 0.833 | 0.833 | 0.833 | 0.833 | 0.833 |
| ESH | 4 | 0.771 | 0.375 | 0.375 | 0.375 | 0.375 | 0.500 | 0.500 | 0.500 | 0.727 | 0.727 | 0.727 |
| PCH | 6 | 0.608 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| CBH | 0 | 0.421 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| LDH | 20 | 0.820 | 0.000 | 0.244 | 0.244 | 0.244 | 0.270 | 0.235 | 0.235 | 0.270 | 0.235 | 0.235 |
| LFH | 19 | 0.366 | 0.000 | 0.082 | 0.145 | 0.123 | 0.417 | 0.417 | 0.417 | 0.417 | 0.417 | 0.417 |
| **macro-F1 (7 types present)** | | 0.608 | **0.054** | **0.100** | **0.109** | **0.106** | **0.448** | **0.418** | **0.433** | **0.495** | **0.457** | **0.473** |

### T5. Paired significance (exact McNemar on per-sample binary correctness)

| Set | A | B | only A right | only B right | p |
|---|---|---|---:|---:|---:|
| gold | SDHD [visible] | SDHD-EV [visible] | 2 | 5 | 0.453 |
| gold | SDHD [visible+mutants] | SDHD-EV [visible+mutants] | 2 | 5 | 0.453 |
| gold | Dynamic-only [visible] | SDHD [visible] | 6 | 4 | 0.754 |
| gold | SDHD [visible] | SDHD [visible+mutants] | 2 | 1 | 1 |
| gold | SDHD [visible+mutants] | SDHD [visible+mutants+boundary] | 8 | 2 | 0.109 |
| pool | SDHD [visible] | SDHD-EV [visible] | 22 | 32 | 0.22 |
| pool | SDHD [visible+mutants] | SDHD-EV [visible+mutants] | 22 | 32 | 0.22 |
| pool | Dynamic-only [visible] | SDHD [visible] | 36 | 32 | 0.716 |
| pool | SDHD [visible] | SDHD [visible+mutants] | 45 | 16 | 0.000264 |
| pool | SDHD [visible+mutants] | SDHD [visible+mutants+boundary] | 73 | 24 | 6.4e-07 |

### T6. F1 by benchmark and source model (pool)

| Slice | N | % halluc. | Static-only | Dynamic-only [visible] | SDHD [visible] | SDHD-EV [visible] |
|---|---:|---:|---:|---:|---:|---:|
| EvalPlus-HumanEval | 492 | 57% | 0.190 | 0.653 | 0.680 | 0.674 |
| EvalPlus-HumanEval / chatgpt | 164 | 35% | 0.234 | 0.565 | 0.566 | 0.556 |
| EvalPlus-HumanEval / code-llama-7b | 164 | 66% | 0.103 | 0.667 | 0.690 | 0.683 |
| EvalPlus-HumanEval / starcoder | 164 | 71% | 0.239 | 0.682 | 0.730 | 0.724 |
| EvalPlus-MBPP | 1134 | 38% | 0.141 | 0.757 | 0.761 | 0.759 |
| EvalPlus-MBPP / deepseek-coder | 378 | 34% | 0.150 | 0.750 | 0.775 | 0.750 |
| EvalPlus-MBPP / gpt-3.5-turbo | 378 | 26% | 0.133 | 0.597 | 0.609 | 0.597 |
| EvalPlus-MBPP / starcoder | 378 | 52% | 0.139 | 0.830 | 0.825 | 0.833 |

### T7. Static findings on the pool: is the claimed type right?

| Static type | samples flagged | actually hallucinated | type matches v2 label | all findings refuted by execution |
|---|---:|---:|---:|---:|
| DCH | 12 | 6 (50%) | 2 | 10 |
| SAH | 3 | 3 (100%) | 0 | 2 |
| IH | 16 | 16 (100%) | 2 | 0 |
| ESH | 74 | 49 (66%) | 13 | 43 |
| PCH | 0 | – | – | – |
| CBH | 10 | 4 (40%) | 0 | 7 |

Pool type distribution (v2 labeller): Clean 918, LFH 337, LDH 210, PCH 52, IH 43, DCH 32, ESH 15, SAH 15, CBH 4

