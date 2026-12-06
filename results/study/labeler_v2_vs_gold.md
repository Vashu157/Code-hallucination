# Oracle-side taxonomy labeller: round 1 vs v2, against adjudicated gold (N = 150)

> In-sample: the v2 rules were written from the round-1/round-2 confusion patterns on these same
> 150 items, so these numbers are an upper bound on out-of-sample agreement.

| Labeller | 9-class acc | 9-class kappa | 5-family kappa | binary kappa |
|---|---:|---:|---:|---:|
| Round 1 (traceback_classifier) | 0.693 | 0.600 | 0.708 | 0.782 |
| v2 (this file) | 0.827 | 0.769 | 0.858 | 0.905 |

## v2 disagreements with gold

| ID | uid | gold | v2 | v2 reason |
|---:|---|---|---|---|
| 6 | `gpt-3.5-turbo::EvalPlus/Mbpp/124` | DCH | IH | TypeError: angle_complex() takes 1 positional argument but 2 were given |
| 20 | `gpt-3.5-turbo::EvalPlus/Mbpp/620` | LFH | LDH | F5: runs, wrong on some inputs (pass 4%) |
| 24 | `starcoder::EvalPlus/HumanEval/134` | LFH | LDH | F5: runs, wrong on some inputs (pass 98%) |
| 31 | `starcoder::EvalPlus/Mbpp/742` | LDH | LFH | F5: runs, wrong on almost everything (pass 0%) |
| 53 | `starcoder::EvalPlus/Mbpp/573` | IH | DCH | TypeError: 'list' object is not callable |
| 59 | `starcoder::EvalPlus/Mbpp/268` | LFH | PCH | F4: timeout survives 20x/2s re-verification |
| 69 | `gpt-3.5-turbo::EvalPlus/Mbpp/803` | LDH | DCH | ValueError: isqrt() argument must be nonnegative |
| 70 | `deepseek-coder::EvalPlus/Mbpp/739` | Clean | LDH | F5: runs, wrong on some inputs (pass 98%) |
| 72 | `starcoder::EvalPlus/Mbpp/145` | DCH | LFH | F5: runs, wrong on almost everything (pass 14%) |
| 74 | `gpt-3.5-turbo::EvalPlus/Mbpp/631` | LFH | LDH | F5: runs, wrong on some inputs (pass 69%) |
| 78 | `gpt-3.5-turbo::EvalPlus/Mbpp/119` | Clean | SAH | IndexError: list index out of range |
| 93 | `code-llama-7b::EvalPlus/HumanEval/102` | LFH | LDH | F5: runs, wrong on some inputs (pass 61%) |
| 102 | `code-llama-7b::EvalPlus/HumanEval/33` | SAH | LFH | F5: runs, wrong on almost everything (pass 2%) |
| 105 | `starcoder::EvalPlus/Mbpp/611` | LDH | LFH | F5: runs, wrong on almost everything (pass 4%) |
| 109 | `starcoder::EvalPlus/HumanEval/31` | LDH | PCH | F4: timeout survives 20x/2s re-verification |
| 113 | `gpt-3.5-turbo::EvalPlus/Mbpp/593` | Clean | LDH | F5: runs, wrong on some inputs (pass 3%) |
| 116 | `deepseek-coder::EvalPlus/Mbpp/278` | Clean | LDH | F5: runs, wrong on some inputs (pass 94%) |
| 118 | `gpt-3.5-turbo::EvalPlus/Mbpp/639` | Clean | LDH | F5: runs, wrong on some inputs (pass 4%) |
| 120 | `gpt-3.5-turbo::EvalPlus/Mbpp/577` | Clean | DCH | TypeError: 'float' object cannot be interpreted as an integer |
| 121 | `chatgpt::EvalPlus/HumanEval/103` | LDH | LFH | F5: runs, wrong on almost everything (pass 45%) |
| 122 | `deepseek-coder::EvalPlus/Mbpp/410` | Clean | LDH | F5: runs, wrong on some inputs (pass 93%) |
| 125 | `deepseek-coder::EvalPlus/Mbpp/809` | LFH | LDH | F5: runs, wrong on some inputs (pass 89%) |
| 133 | `starcoder::EvalPlus/Mbpp/559` | LFH | LDH | F5: runs, wrong on some inputs (pass 67%) |
| 144 | `starcoder::EvalPlus/Mbpp/126` | IH | LFH | F5: runs, wrong on almost everything (pass 0%) |
| 148 | `starcoder::EvalPlus/HumanEval/54` | LFH | LDH | F5: runs, wrong on some inputs (pass 88%) |
| 149 | `gpt-3.5-turbo::EvalPlus/Mbpp/468` | LDH | LFH | F5: runs, wrong on almost everything (pass 30%) |

## Pool label distribution (v2, N = 1626)

| Label | n |
|---|---:|
| Clean | 918 |
| DCH | 32 |
| SAH | 15 |
| IH | 43 |
| ESH | 15 |
| PCH | 52 |
| CBH | 4 |
| LDH | 210 |
| LFH | 337 |
