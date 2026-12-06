# SDHD replication study — results

Recomputed from `results/study/raw/*.jsonl` by `python run_study.py report`. Binary task = flag a sample as hallucinated (any of the 8 types) vs clean.

LLM rows (Alg. 3, SelfCheck, SAC3) come from model `gemini-3.5-flash-lite`.

### T1. Binary detection on the adjudicated gold set (N = 150)

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 150 | 0.889 | 0.099 | **0.178** [0.071, 0.292] | 8 | 1 | 73 | 68 |
| Dynamic-only [visible] | 150 | 0.960 | 0.593 | **0.733** [0.636, 0.812] | 48 | 2 | 33 | 67 |
| Dynamic-only [visible+mutants] | 150 | 0.925 | 0.605 | **0.731** [0.639, 0.809] | 49 | 4 | 32 | 65 |
| Dynamic-only [visible+mutants+boundary] | 150 | 0.810 | 0.630 | **0.708** [0.622, 0.789] | 51 | 12 | 30 | 57 |
| Dynamic-only [LLM tests (Alg. 3)] | 150 | 0.592 | 0.914 | **0.718** [0.646, 0.785] | 74 | 51 | 7 | 18 |
| Dynamic-only [LLM tests (Alg. 3, valid inputs)] | 150 | 0.755 | 0.877 | **0.811** [0.744, 0.873] | 71 | 23 | 10 | 46 |
| SDHD [visible] | 150 | 0.944 | 0.630 | **0.756** [0.667, 0.835] | 51 | 3 | 30 | 66 |
| SDHD [visible+mutants] | 150 | 0.912 | 0.642 | **0.754** [0.667, 0.829] | 52 | 5 | 29 | 64 |
| SDHD [visible+mutants+boundary] | 150 | 0.806 | 0.667 | **0.730** [0.645, 0.808] | 54 | 13 | 27 | 56 |
| SDHD [LLM tests (Alg. 3)] | 150 | 0.592 | 0.914 | **0.718** [0.646, 0.785] | 74 | 51 | 7 | 18 |
| SDHD [LLM tests (Alg. 3, valid inputs)] | 150 | 0.755 | 0.877 | **0.811** [0.744, 0.873] | 71 | 23 | 10 | 46 |
| SDHD-T [visible] | 150 | 0.944 | 0.630 | **0.756** [0.667, 0.835] | 51 | 3 | 30 | 66 |
| SDHD-T [visible+mutants] | 150 | 0.912 | 0.642 | **0.754** [0.667, 0.829] | 52 | 5 | 29 | 64 |
| SDHD-T [visible+mutants+boundary] | 150 | 0.806 | 0.667 | **0.730** [0.645, 0.808] | 54 | 13 | 27 | 56 |
| SDHD-T [LLM tests (Alg. 3)] | 150 | 0.592 | 0.914 | **0.718** [0.646, 0.785] | 74 | 51 | 7 | 18 |
| SDHD-T [LLM tests (Alg. 3, valid inputs)] | 150 | 0.755 | 0.877 | **0.811** [0.744, 0.873] | 71 | 23 | 10 | 46 |
| SDHD-EV [visible] | 150 | 0.962 | 0.617 | **0.752** [0.656, 0.830] | 50 | 2 | 31 | 67 |
| SDHD-EV [visible+mutants] | 150 | 0.927 | 0.630 | **0.750** [0.661, 0.826] | 51 | 4 | 30 | 65 |
| SDHD-EV [visible+mutants+boundary] | 150 | 0.815 | 0.654 | **0.726** [0.638, 0.805] | 53 | 12 | 28 | 57 |
| SDHD-EV [LLM tests (Alg. 3)] | 150 | 0.592 | 0.914 | **0.718** [0.646, 0.785] | 74 | 51 | 7 | 18 |
| SDHD-EV [LLM tests (Alg. 3, valid inputs)] | 150 | 0.755 | 0.877 | **0.811** [0.744, 0.873] | 71 | 23 | 10 | 46 |
| SDHD-C [visible + LLM inputs, crash oracle] | 150 | 0.884 | 0.753 | **0.813** [0.742, 0.881] | 61 | 8 | 20 | 61 |
| SelfCheck | 150 | 0.778 | 0.605 | **0.681** [0.588, 0.761] | 49 | 14 | 32 | 55 |

Paper, MBPP column: SDHD P/R/F1 = 0.775/0.778/0.776; Static-only 0.473/0.487/0.48; Dynamic-only 0.75/0.7/0.724; CodeHalu F1 0.496, SelfCheck 0.201, SAC3 0.324.

### T1b. Same 150 items, labels = re-verified EvalPlus oracle (base+plus; 88 positive)

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 150 | 0.889 | 0.091 | **0.165** [0.065, 0.274] | 8 | 1 | 80 | 61 |
| Dynamic-only [visible] | 150 | 0.960 | 0.545 | **0.696** [0.601, 0.777] | 48 | 2 | 40 | 60 |
| Dynamic-only [visible+mutants] | 150 | 0.925 | 0.557 | **0.695** [0.603, 0.772] | 49 | 4 | 39 | 58 |
| Dynamic-only [visible+mutants+boundary] | 150 | 0.857 | 0.614 | **0.715** [0.629, 0.791] | 54 | 9 | 34 | 53 |
| Dynamic-only [LLM tests (Alg. 3)] | 150 | 0.640 | 0.909 | **0.751** [0.683, 0.813] | 80 | 45 | 8 | 17 |
| Dynamic-only [LLM tests (Alg. 3, valid inputs)] | 150 | 0.787 | 0.841 | **0.813** [0.749, 0.874] | 74 | 20 | 14 | 42 |
| SDHD [visible] | 150 | 0.944 | 0.580 | **0.718** [0.628, 0.797] | 51 | 3 | 37 | 59 |
| SDHD [visible+mutants] | 150 | 0.912 | 0.591 | **0.717** [0.629, 0.795] | 52 | 5 | 36 | 57 |
| SDHD [visible+mutants+boundary] | 150 | 0.851 | 0.648 | **0.735** [0.653, 0.809] | 57 | 10 | 31 | 52 |
| SDHD [LLM tests (Alg. 3)] | 150 | 0.640 | 0.909 | **0.751** [0.683, 0.813] | 80 | 45 | 8 | 17 |
| SDHD [LLM tests (Alg. 3, valid inputs)] | 150 | 0.787 | 0.841 | **0.813** [0.749, 0.874] | 74 | 20 | 14 | 42 |
| SDHD-T [visible] | 150 | 0.944 | 0.580 | **0.718** [0.628, 0.797] | 51 | 3 | 37 | 59 |
| SDHD-T [visible+mutants] | 150 | 0.912 | 0.591 | **0.717** [0.629, 0.795] | 52 | 5 | 36 | 57 |
| SDHD-T [visible+mutants+boundary] | 150 | 0.851 | 0.648 | **0.735** [0.653, 0.809] | 57 | 10 | 31 | 52 |
| SDHD-T [LLM tests (Alg. 3)] | 150 | 0.640 | 0.909 | **0.751** [0.683, 0.813] | 80 | 45 | 8 | 17 |
| SDHD-T [LLM tests (Alg. 3, valid inputs)] | 150 | 0.787 | 0.841 | **0.813** [0.749, 0.874] | 74 | 20 | 14 | 42 |
| SDHD-EV [visible] | 150 | 0.962 | 0.568 | **0.714** [0.619, 0.794] | 50 | 2 | 38 | 60 |
| SDHD-EV [visible+mutants] | 150 | 0.927 | 0.580 | **0.713** [0.623, 0.789] | 51 | 4 | 37 | 58 |
| SDHD-EV [visible+mutants+boundary] | 150 | 0.862 | 0.636 | **0.732** [0.649, 0.805] | 56 | 9 | 32 | 53 |
| SDHD-EV [LLM tests (Alg. 3)] | 150 | 0.640 | 0.909 | **0.751** [0.683, 0.813] | 80 | 45 | 8 | 17 |
| SDHD-EV [LLM tests (Alg. 3, valid inputs)] | 150 | 0.787 | 0.841 | **0.813** [0.749, 0.874] | 74 | 20 | 14 | 42 |
| SDHD-C [visible + LLM inputs, crash oracle] | 150 | 0.913 | 0.716 | **0.803** [0.727, 0.868] | 63 | 6 | 25 | 56 |
| SelfCheck | 150 | 0.810 | 0.580 | **0.675** [0.583, 0.753] | 51 | 12 | 37 | 50 |

### T1c. Same 150 items, labels = base tests only (paper-style few-assert oracle; 63 positive). Caveat: the prompt's visible examples are largely a subset of the base tests, so the [visible] rows are partly scored on their own tests here; the LLM-test and baseline rows are not.

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 150 | 0.778 | 0.111 | **0.194** [0.070, 0.319] | 7 | 2 | 56 | 85 |
| Dynamic-only [visible] | 150 | 0.940 | 0.746 | **0.832** [0.750, 0.901] | 47 | 3 | 16 | 84 |
| Dynamic-only [visible+mutants] | 150 | 0.887 | 0.746 | **0.810** [0.724, 0.881] | 47 | 6 | 16 | 81 |
| Dynamic-only [visible+mutants+boundary] | 150 | 0.778 | 0.778 | **0.778** [0.694, 0.853] | 49 | 14 | 14 | 73 |
| Dynamic-only [LLM tests (Alg. 3)] | 150 | 0.488 | 0.968 | **0.649** [0.566, 0.724] | 61 | 64 | 2 | 23 |
| Dynamic-only [LLM tests (Alg. 3, valid inputs)] | 150 | 0.617 | 0.921 | **0.739** [0.662, 0.812] | 58 | 36 | 5 | 51 |
| SDHD [visible] | 150 | 0.907 | 0.778 | **0.838** [0.755, 0.903] | 49 | 5 | 14 | 82 |
| SDHD [visible+mutants] | 150 | 0.860 | 0.778 | **0.817** [0.732, 0.884] | 49 | 8 | 14 | 79 |
| SDHD [visible+mutants+boundary] | 150 | 0.761 | 0.810 | **0.785** [0.697, 0.857] | 51 | 16 | 12 | 71 |
| SDHD [LLM tests (Alg. 3)] | 150 | 0.488 | 0.968 | **0.649** [0.566, 0.724] | 61 | 64 | 2 | 23 |
| SDHD [LLM tests (Alg. 3, valid inputs)] | 150 | 0.617 | 0.921 | **0.739** [0.662, 0.812] | 58 | 36 | 5 | 51 |
| SDHD-T [visible] | 150 | 0.907 | 0.778 | **0.838** [0.755, 0.903] | 49 | 5 | 14 | 82 |
| SDHD-T [visible+mutants] | 150 | 0.860 | 0.778 | **0.817** [0.732, 0.884] | 49 | 8 | 14 | 79 |
| SDHD-T [visible+mutants+boundary] | 150 | 0.761 | 0.810 | **0.785** [0.697, 0.857] | 51 | 16 | 12 | 71 |
| SDHD-T [LLM tests (Alg. 3)] | 150 | 0.488 | 0.968 | **0.649** [0.566, 0.724] | 61 | 64 | 2 | 23 |
| SDHD-T [LLM tests (Alg. 3, valid inputs)] | 150 | 0.617 | 0.921 | **0.739** [0.662, 0.812] | 58 | 36 | 5 | 51 |
| SDHD-EV [visible] | 150 | 0.942 | 0.778 | **0.852** [0.771, 0.917] | 49 | 3 | 14 | 84 |
| SDHD-EV [visible+mutants] | 150 | 0.891 | 0.778 | **0.831** [0.747, 0.898] | 49 | 6 | 14 | 81 |
| SDHD-EV [visible+mutants+boundary] | 150 | 0.785 | 0.810 | **0.797** [0.713, 0.870] | 51 | 14 | 12 | 73 |
| SDHD-EV [LLM tests (Alg. 3)] | 150 | 0.488 | 0.968 | **0.649** [0.566, 0.724] | 61 | 64 | 2 | 23 |
| SDHD-EV [LLM tests (Alg. 3, valid inputs)] | 150 | 0.617 | 0.921 | **0.739** [0.662, 0.812] | 58 | 36 | 5 | 51 |
| SDHD-C [visible + LLM inputs, crash oracle] | 150 | 0.826 | 0.905 | **0.864** [0.795, 0.924] | 57 | 12 | 6 | 75 |
| SelfCheck | 150 | 0.651 | 0.651 | **0.651** [0.550, 0.740] | 41 | 22 | 22 | 65 |

### T2. Binary detection on the EvalPlus pool (N = 1626, re-verified labels)

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 1626 | 0.774 | 0.058 | **0.108** [0.078, 0.138] | 41 | 12 | 667 | 906 |
| Dynamic-only [visible] | 1626 | 0.980 | 0.565 | **0.717** [0.686, 0.746] | 400 | 8 | 308 | 910 |
| Dynamic-only [visible+mutants] | 1626 | 0.887 | 0.588 | **0.707** [0.675, 0.735] | 416 | 53 | 292 | 865 |
| Dynamic-only [visible+mutants+boundary] | 1626 | 0.779 | 0.626 | **0.694** [0.665, 0.722] | 443 | 126 | 265 | 792 |
| SDHD [visible] | 1626 | 0.954 | 0.583 | **0.724** [0.694, 0.752] | 413 | 20 | 295 | 898 |
| SDHD [visible+mutants] | 1626 | 0.868 | 0.606 | **0.714** [0.684, 0.742] | 429 | 65 | 279 | 853 |
| SDHD [visible+mutants+boundary] | 1626 | 0.767 | 0.641 | **0.698** [0.669, 0.725] | 454 | 138 | 254 | 780 |
| SDHD-T [visible] | 1626 | 0.954 | 0.583 | **0.724** [0.694, 0.752] | 413 | 20 | 295 | 898 |
| SDHD-T [visible+mutants] | 1626 | 0.868 | 0.606 | **0.714** [0.684, 0.742] | 429 | 65 | 279 | 853 |
| SDHD-T [visible+mutants+boundary] | 1626 | 0.767 | 0.641 | **0.698** [0.669, 0.725] | 454 | 138 | 254 | 780 |
| SDHD-EV [visible] | 1626 | 0.978 | 0.576 | **0.725** [0.694, 0.754] | 408 | 9 | 300 | 909 |
| SDHD-EV [visible+mutants] | 1626 | 0.887 | 0.599 | **0.715** [0.685, 0.743] | 424 | 54 | 284 | 864 |
| SDHD-EV [visible+mutants+boundary] | 1626 | 0.780 | 0.637 | **0.701** [0.671, 0.728] | 451 | 127 | 257 | 791 |

### T3. Same systems scored against the ORIGINAL pool labels (86 of 1626 labels differ)

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 1626 | 0.792 | 0.053 | **0.099** [0.071, 0.127] | 42 | 11 | 752 | 821 |
| Dynamic-only [visible] | 1626 | 0.980 | 0.504 | **0.666** [0.635, 0.695] | 400 | 8 | 394 | 824 |
| Dynamic-only [visible+mutants] | 1626 | 0.898 | 0.530 | **0.667** [0.636, 0.695] | 421 | 48 | 373 | 784 |
| Dynamic-only [visible+mutants+boundary] | 1626 | 0.803 | 0.576 | **0.671** [0.641, 0.698] | 457 | 112 | 337 | 720 |
| SDHD [visible] | 1626 | 0.956 | 0.521 | **0.675** [0.644, 0.703] | 414 | 19 | 380 | 813 |
| SDHD [visible+mutants] | 1626 | 0.881 | 0.548 | **0.675** [0.646, 0.704] | 435 | 59 | 359 | 773 |
| SDHD [visible+mutants+boundary] | 1626 | 0.792 | 0.591 | **0.677** [0.648, 0.704] | 469 | 123 | 325 | 709 |
| SDHD-T [visible] | 1626 | 0.956 | 0.521 | **0.675** [0.644, 0.703] | 414 | 19 | 380 | 813 |
| SDHD-T [visible+mutants] | 1626 | 0.881 | 0.548 | **0.675** [0.646, 0.704] | 435 | 59 | 359 | 773 |
| SDHD-T [visible+mutants+boundary] | 1626 | 0.792 | 0.591 | **0.677** [0.648, 0.704] | 469 | 123 | 325 | 709 |
| SDHD-EV [visible] | 1626 | 0.978 | 0.514 | **0.674** [0.643, 0.703] | 408 | 9 | 386 | 823 |
| SDHD-EV [visible+mutants] | 1626 | 0.897 | 0.540 | **0.675** [0.644, 0.703] | 429 | 49 | 365 | 783 |
| SDHD-EV [visible+mutants+boundary] | 1626 | 0.804 | 0.586 | **0.678** [0.648, 0.706] | 465 | 113 | 329 | 719 |

### T3b. Same systems scored against BASE-TESTS-ONLY labels (the paper-style oracle: 569 hallucinated vs 708 with base+plus; 139 hallucinations are only exposed by EvalPlus' extra inputs)

| System | N | P | R | F1 [95% CI] | TP | FP | FN | TN |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Static-only | 1626 | 0.717 | 0.067 | **0.122** [0.087, 0.157] | 38 | 15 | 531 | 1042 |
| Dynamic-only [visible] | 1626 | 0.975 | 0.699 | **0.815** [0.788, 0.840] | 398 | 10 | 171 | 1047 |
| Dynamic-only [visible+mutants] | 1626 | 0.855 | 0.705 | **0.773** [0.745, 0.798] | 401 | 68 | 168 | 989 |
| Dynamic-only [visible+mutants+boundary] | 1626 | 0.724 | 0.724 | **0.724** [0.695, 0.752] | 412 | 157 | 157 | 900 |
| SDHD [visible] | 1626 | 0.942 | 0.717 | **0.814** [0.788, 0.840] | 408 | 25 | 161 | 1032 |
| SDHD [visible+mutants] | 1626 | 0.832 | 0.722 | **0.773** [0.746, 0.800] | 411 | 83 | 158 | 974 |
| SDHD [visible+mutants+boundary] | 1626 | 0.711 | 0.740 | **0.725** [0.696, 0.753] | 421 | 171 | 148 | 886 |
| SDHD-T [visible] | 1626 | 0.942 | 0.717 | **0.814** [0.788, 0.840] | 408 | 25 | 161 | 1032 |
| SDHD-T [visible+mutants] | 1626 | 0.832 | 0.722 | **0.773** [0.746, 0.800] | 411 | 83 | 158 | 974 |
| SDHD-T [visible+mutants+boundary] | 1626 | 0.711 | 0.740 | **0.725** [0.696, 0.753] | 421 | 171 | 148 | 886 |
| SDHD-EV [visible] | 1626 | 0.974 | 0.714 | **0.824** [0.797, 0.849] | 406 | 11 | 163 | 1046 |
| SDHD-EV [visible+mutants] | 1626 | 0.856 | 0.719 | **0.781** [0.753, 0.807] | 409 | 69 | 160 | 988 |
| SDHD-EV [visible+mutants+boundary] | 1626 | 0.727 | 0.738 | **0.732** [0.703, 0.759] | 420 | 158 | 149 | 899 |

### T4. Per-type F1 on the gold set (Table VII analogue; one-vs-rest at sample level)

| Type | support | paper MBPP | Static-only | SDHD [visible] | SDHD [visible+mutants] | SDHD [visible+mutants+boundary] | SDHD [LLM tests (Alg. 3)] | SDHD [LLM tests (Alg. 3, valid inputs)] | SDHD-T [visible] | SDHD-T [visible+mutants] | SDHD-T [visible+mutants+boundary] | SDHD-T [LLM tests (Alg. 3)] | SDHD-T [LLM tests (Alg. 3, valid inputs)] | SDHD-EV [visible] | SDHD-EV [visible+mutants] | SDHD-EV [visible+mutants+boundary] | SDHD-EV [LLM tests (Alg. 3)] | SDHD-EV [LLM tests (Alg. 3, valid inputs)] | SDHD-C [visible + LLM inputs, crash oracle] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DCH | 14 | 0.798 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.786 | 0.759 | 0.647 | 0.591 | 0.667 | 0.815 | 0.786 | 0.667 | 0.591 | 0.667 | 0.703 |
| SAH | 4 | 0.479 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.333 | 0.182 | 0.400 | 0.533 | 0.800 | 0.400 | 0.200 | 0.429 | 0.533 | 0.800 | 0.727 |
| IH | 14 | 0.416 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.833 | 0.833 | 0.833 | 0.923 | 0.923 | 0.833 | 0.833 | 0.833 | 0.923 | 0.923 | 0.923 |
| ESH | 4 | 0.771 | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | 0.800 | 0.800 | 0.800 | 1.000 | 1.000 | 0.800 | 0.800 | 0.800 | 1.000 | 1.000 | 1.000 |
| PCH | 6 | 0.608 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.667 | 0.286 | 0.000 | 0.000 | 0.000 | 0.667 | 0.286 | 0.286 |
| CBH | 0 | 0.421 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| LDH | 20 | 0.820 | 0.000 | 0.244 | 0.244 | 0.244 | 0.288 | 0.410 | 0.270 | 0.235 | 0.235 | 0.308 | 0.476 | 0.270 | 0.235 | 0.235 | 0.308 | 0.476 | 0.270 |
| LFH | 19 | 0.366 | 0.000 | 0.082 | 0.145 | 0.123 | 0.169 | 0.179 | 0.417 | 0.417 | 0.417 | 0.400 | 0.417 | 0.417 | 0.417 | 0.417 | 0.400 | 0.417 | 0.417 |
| **macro-F1 (7 types present)** | | 0.608 | **0.086** | **0.132** | **0.141** | **0.138** | **0.151** | **0.170** | **0.491** | **0.461** | **0.476** | **0.632** | **0.653** | **0.505** | **0.467** | **0.483** | **0.632** | **0.653** | **0.618** |

Paired bootstrap (2,000 resamples of the 150 items) of the macro-F1 difference:

| A | B | macro-F1 B - A | 95% CI |
|---|---|---:|---|
| SDHD [visible] | SDHD-T [visible] | +0.359 | [+0.253, +0.462] |
| SDHD [visible] | SDHD-EV [visible] | +0.373 | [+0.257, +0.480] |
| SDHD [visible+mutants] | SDHD-T [visible+mutants] | +0.319 | [+0.229, +0.414] |
| SDHD [visible+mutants] | SDHD-EV [visible+mutants] | +0.326 | [+0.231, +0.423] |
| SDHD [visible+mutants+boundary] | SDHD-T [visible+mutants+boundary] | +0.338 | [+0.240, +0.428] |
| SDHD [visible+mutants+boundary] | SDHD-EV [visible+mutants+boundary] | +0.345 | [+0.246, +0.434] |
| SDHD [LLM tests (Alg. 3)] | SDHD-T [LLM tests (Alg. 3)] | +0.481 | [+0.349, +0.581] |
| SDHD [LLM tests (Alg. 3)] | SDHD-EV [LLM tests (Alg. 3)] | +0.481 | [+0.349, +0.581] |
| SDHD [LLM tests (Alg. 3, valid inputs)] | SDHD-T [LLM tests (Alg. 3, valid inputs)] | +0.483 | [+0.355, +0.586] |
| SDHD [LLM tests (Alg. 3, valid inputs)] | SDHD-EV [LLM tests (Alg. 3, valid inputs)] | +0.483 | [+0.355, +0.586] |

### T5. Paired significance (exact McNemar on per-sample binary correctness)

| Set | A | B | only A right | only B right | p |
|---|---|---|---:|---:|---:|
| gold | SDHD [visible] | SDHD-EV [visible] | 1 | 1 | 1 |
| gold | SDHD [visible+mutants] | SDHD-EV [visible+mutants] | 1 | 1 | 1 |
| gold | SDHD [LLM tests (Alg. 3)] | SDHD-EV [LLM tests (Alg. 3)] | 0 | 0 | 1 |
| gold | SDHD [visible] | SDHD [LLM tests (Alg. 3)] | 52 | 27 | 0.00655 |
| gold | SDHD [LLM tests (Alg. 3)] | SDHD [LLM tests (Alg. 3, valid inputs)] | 3 | 28 | 4.65e-06 |
| gold | SDHD [LLM tests (Alg. 3)] | SDHD-EV [LLM tests (Alg. 3, valid inputs)] | 3 | 28 | 4.65e-06 |
| gold | SDHD [LLM tests (Alg. 3)] | SelfCheck | 25 | 37 | 0.162 |
| gold | Dynamic-only [visible] | SDHD [visible] | 1 | 3 | 0.625 |
| gold | SDHD [visible] | SDHD [visible+mutants] | 2 | 1 | 1 |
| gold | SDHD [visible+mutants] | SDHD [visible+mutants+boundary] | 8 | 2 | 0.109 |
| pool | SDHD [visible] | SDHD-EV [visible] | 5 | 11 | 0.21 |
| pool | SDHD [visible+mutants] | SDHD-EV [visible+mutants] | 5 | 11 | 0.21 |
| pool | Dynamic-only [visible] | SDHD [visible] | 12 | 13 | 1 |
| pool | SDHD [visible] | SDHD [visible+mutants] | 45 | 16 | 0.000264 |
| pool | SDHD [visible+mutants] | SDHD [visible+mutants+boundary] | 73 | 25 | 1.28e-06 |

### T6. F1 by benchmark and source model (pool)

| Slice | N | % halluc. | Static-only | Dynamic-only [visible] | SDHD [visible] | SDHD-EV [visible] |
|---|---:|---:|---:|---:|---:|---:|
| EvalPlus-HumanEval | 492 | 57% | 0.138 | 0.653 | 0.674 | 0.673 |
| EvalPlus-HumanEval / chatgpt | 164 | 35% | 0.154 | 0.565 | 0.568 | 0.575 |
| EvalPlus-HumanEval / code-llama-7b | 164 | 66% | 0.054 | 0.667 | 0.675 | 0.675 |
| EvalPlus-HumanEval / starcoder | 164 | 71% | 0.202 | 0.682 | 0.724 | 0.717 |
| EvalPlus-MBPP | 1134 | 38% | 0.088 | 0.757 | 0.755 | 0.759 |
| EvalPlus-MBPP / deepseek-coder | 378 | 34% | 0.072 | 0.750 | 0.757 | 0.750 |
| EvalPlus-MBPP / gpt-3.5-turbo | 378 | 26% | 0.037 | 0.597 | 0.587 | 0.597 |
| EvalPlus-MBPP / starcoder | 378 | 52% | 0.123 | 0.830 | 0.828 | 0.833 |

### T7. Static findings on the pool: is the claimed type right?

| Static type | samples flagged | actually hallucinated | type matches v2 label | all findings refuted by execution |
|---|---:|---:|---:|---:|
| DCH | 12 | 6 (50%) | 2 | 10 |
| SAH | 3 | 3 (100%) | 0 | 2 |
| IH | 16 | 16 (100%) | 2 | 0 |
| ESH | 24 | 24 (100%) | 13 | 0 |
| PCH | 0 | – | – | – |
| CBH | 10 | 4 (40%) | 0 | 7 |

Pool type distribution (v2 labeller): Clean 918, LFH 337, LDH 210, PCH 52, IH 43, DCH 32, ESH 15, SAH 15, CBH 4

### T7b. Static-only recall by true hallucination type, and the static ceiling

Rows are the TRUE type (gold: human labels; pool: v2 labeller). The static stage is designed for the first six types; LDH/LFH (wrong-but-runnable logic) are invisible to any static rule.

| True type | gold: flagged / items | pool: flagged / items |
|---|---:|---:|
| DCH | 0 / 14 | 2 / 32 |
| SAH | 0 / 4 | 1 / 15 |
| IH | 4 / 14 | 13 / 43 |
| ESH | 3 / 4 | 14 / 15 |
| PCH | 0 / 6 | 0 / 52 |
| CBH | 0 / 0 | 0 / 4 |
| LDH | 0 / 20 | 2 / 210 |
| LFH | 1 / 19 | 9 / 337 |
| Clean | 1 / 69 | 12 / 918 |

**gold:** 42 of 81 hallucinations (52%) are of a static-detectable type, so a perfect static analyser (all of them, no false alarms) would reach recall 0.52 and F1 at most **0.68** (paper, MBPP: 0.48). Ours catches 7 of 42 (17%) of its own target types.

**pool:** 161 of 708 hallucinations (23%) are of a static-detectable type, so a perfect static analyser (all of them, no false alarms) would reach recall 0.23 and F1 at most **0.37** (paper, MBPP: 0.48). Ours catches 30 of 161 (19%) of its own target types.

