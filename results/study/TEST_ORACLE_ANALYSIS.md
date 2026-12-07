# Why LLM-generated tests flag correct code

## qwen2.5-coder-7b (held-out)

400 samples, 229 clean; 4433 judged tests, accuracy q = 0.640. False-alarm rate on clean code: observed 70.7%, predicted by 1 - q^n: 95.4%. 162 of 162 flagged clean samples have >= 1 test that the reference also fails.

| n (tests) | clean samples | mean n | observed false alarms | >= 1 wrong test | 1 - q^n |
|---|---:|---:|---:|---:|---:|
| 1-6 | 12 | 2.8 | 0.75 | 0.75 | 0.71 |
| 7-9 | 6 | 7.8 | 0.83 | 0.83 | 0.97 |
| 10-12 | 190 | 11.5 | 0.70 | 0.70 | 0.99 |
| 13-15 | 3 | 13.7 | 1.00 | 1.00 | 1.00 |
| 16-+ | 13 | 18.5 | 0.92 | 0.92 | 1.00 |

| Wrong-test category | count | share | BVA | ECP | other |
|---|---:|---:|---:|---:|---:|
| wrong-value | 865 | 54% | 255 | 610 | 0 |
| spurious-exception | 230 | 14% | 98 | 132 | 0 |
| wrong-type | 169 | 11% | 57 | 112 | 0 |
| invalid-input | 138 | 9% | 66 | 71 | 1 |
| wrong-value-near | 111 | 7% | 44 | 67 | 0 |
| wrong-bool | 79 | 5% | 24 | 55 | 0 |
| timeout | 3 | 0% | 0 | 3 | 0 |

## gpt-oss-120b (held-out)

151 samples, 65 clean; 1596 judged tests, accuracy q = 0.829. False-alarm rate on clean code: observed 67.7%, predicted by 1 - q^n: 84.6%. 44 of 44 flagged clean samples have >= 1 test that the reference also fails.

| n (tests) | clean samples | mean n | observed false alarms | >= 1 wrong test | 1 - q^n |
|---|---:|---:|---:|---:|---:|
| 1-6 | 7 | 3.4 | 0.86 | 0.86 | 0.47 |
| 7-9 | 1 | 8.0 | 1.00 | 1.00 | 0.78 |
| 10-12 | 57 | 12.0 | 0.65 | 0.65 | 0.89 |

| Wrong-test category | count | share | BVA | ECP |
|---|---:|---:|---:|---:|
| spurious-exception | 146 | 53% | 33 | 113 |
| wrong-value | 46 | 17% | 23 | 23 |
| invalid-input | 41 | 15% | 8 | 33 |
| wrong-type | 26 | 10% | 11 | 15 |
| wrong-value-near | 10 | 4% | 4 | 6 |
| timeout | 4 | 1% | 2 | 2 |

## qwen2.5-coder-7b (gold)

150 samples, 69 clean; 1635 judged tests, accuracy q = 0.599. False-alarm rate on clean code: observed 79.7%, predicted by 1 - q^n: 97.3%. 55 of 55 flagged clean samples have >= 1 test that the reference also fails.

| n (tests) | clean samples | mean n | observed false alarms | >= 1 wrong test | 1 - q^n |
|---|---:|---:|---:|---:|---:|
| 1-6 | 4 | 3.8 | 0.75 | 0.75 | 0.85 |
| 7-9 | 2 | 9.0 | 1.00 | 1.00 | 0.99 |
| 10-12 | 58 | 11.5 | 0.81 | 0.81 | 1.00 |
| 13-15 | 2 | 13.5 | 0.50 | 1.00 | 1.00 |
| 16-+ | 2 | 19.0 | 1.00 | 1.00 | 1.00 |

| Wrong-test category | count | share | BVA | ECP |
|---|---:|---:|---:|---:|
| wrong-value | 342 | 52% | 102 | 240 |
| wrong-type | 85 | 13% | 30 | 55 |
| invalid-input | 64 | 10% | 25 | 39 |
| spurious-exception | 61 | 9% | 37 | 24 |
| wrong-value-near | 60 | 9% | 22 | 38 |
| wrong-bool | 41 | 6% | 19 | 22 |
| timeout | 2 | 0% | 1 | 1 |

## gemini-3.5-flash-lite (gold)

150 samples, 69 clean; 1660 judged tests, accuracy q = 0.760. False-alarm rate on clean code: observed 73.9%, predicted by 1 - q^n: 91.6%. 49 of 51 flagged clean samples have >= 1 test that the reference also fails.

| n (tests) | clean samples | mean n | observed false alarms | >= 1 wrong test | 1 - q^n |
|---|---:|---:|---:|---:|---:|
| 1-6 | 6 | 3.3 | 1.00 | 0.83 | 0.60 |
| 10-12 | 61 | 12.0 | 0.72 | 0.70 | 0.96 |
| 16-+ | 1 | 16.0 | 1.00 | 1.00 | 0.99 |

| Wrong-test category | count | share | BVA | ECP |
|---|---:|---:|---:|---:|
| spurious-exception | 138 | 35% | 62 | 76 |
| wrong-value | 115 | 29% | 51 | 64 |
| invalid-input | 87 | 22% | 29 | 58 |
| wrong-value-near | 30 | 8% | 7 | 23 |
| wrong-type | 18 | 5% | 8 | 10 |
| wrong-bool | 11 | 3% | 5 | 6 |
