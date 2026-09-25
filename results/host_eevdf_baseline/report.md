# Results: host_eevdf_baseline

- kernel `6.18.44-fc-v37`, CPU `Intel(R) Xeon(R) Processor @ 2.10GHz` x4
- model `synthetic-qwen2.5-0.5b-q4_k_m.gguf`, llama.cpp `version: 0.5.0-dev (build 1, commit cdc0642)`
- threads=4 parallel=4 prompt=128 gen=32 reps=3 bg=stress
- GPU: none

Values are mean ± 95% CI over repetitions. ITL = inter-token latency, E2E = end-to-end request latency.

## Scenario `single`

| metric | eevdf | eevdf_nice |
|---|---|---|
| throughput tok/s | 29.1 ± 2.24 | 28.8 ± 2.44 |
| TTFT p50 ms | 337.3 ± 4.15 | 352.8 ± 28.6 |
| TTFT p99 ms | 415.4 ± 132.1 | 447.4 ± 198.5 |
| ITL p50 ms | 23.5 ± 1.09 | 23.7 ± 1.08 |
| ITL p95 ms | 29.2 ± 5.68 | 29.1 ± 2.45 |
| ITL p99 ms | 34.5 ± 18.3 | 35.5 ± 6.90 |
| E2E p50 ms | 1080.8 ± 44.7 | 1096.4 ± 63.7 |
| E2E p99 ms | 1182.4 ± 211.5 | 1191.8 ± 212.1 |
| LLM wait/slice us | 149.2 ± 177.8 | 128.4 ± 149.5 |
| LLM migrations/s | 2.29 ± 3.90 | 1.68 ± 2.37 |
| LLM invol. cs/s | 224.0 ± 65.0 | 197.0 ± 53.5 |
| system cs/s | 565.7 ± 225.6 | 503.5 ± 158.1 |
| CPU util % | 99.8 ± 0.55 | 99.7 ± 0.33 |

Against `eevdf` (pooled requests; tokens of one request are not independent, so treat p-values as descriptive and rely on the per-repetition CIs above):

| scheduler | ITL p99 ratio [95% CI] | ITL MWU p | E2E p99 ratio [95% CI] | E2E MWU p |
|---|---|---|---|---|
| eevdf_nice | 1.07 [0.85, 1.19] | 0.73 | 1.00 [0.90, 1.13] | 0.37 |

![ITL CDF single](fig/itl_cdf_single.png)

## Scenario `multi`

| metric | eevdf | eevdf_nice |
|---|---|---|
| throughput tok/s | 51.5 ± 1.62 | 48.2 ± 16.3 |
| TTFT p50 ms | 1234.2 ± 406.7 | 1372.2 ± 238.4 |
| TTFT p99 ms | 1378.8 ± 63.3 | 1937.7 ± 2426.9 |
| ITL p50 ms | 34.7 ± 2.50 | 35.8 ± 1.31 |
| ITL p95 ms | 45.9 ± 6.53 | 47.9 ± 3.92 |
| ITL p99 ms | 194.8 ± 577.4 | 62.3 ± 31.0 |
| E2E p50 ms | 2453.4 ± 67.6 | 2546.3 ± 354.3 |
| E2E p99 ms | 2843.0 ± 1247.7 | 3060.0 ± 2402.7 |
| LLM wait/slice us | 86.5 ± 80.4 | 214.3 ± 546.5 |
| LLM migrations/s | 11.0 ± 1.84 | 14.0 ± 4.07 |
| LLM invol. cs/s | 318.6 ± 102.4 | 310.3 ± 6.00 |
| system cs/s | 950.2 ± 147.3 | 958.9 ± 53.3 |
| CPU util % | 99.1 ± 1.11 | 98.4 ± 1.89 |

Against `eevdf` (pooled requests; tokens of one request are not independent, so treat p-values as descriptive and rely on the per-repetition CIs above):

| scheduler | ITL p99 ratio [95% CI] | ITL MWU p | E2E p99 ratio [95% CI] | E2E MWU p |
|---|---|---|---|---|
| eevdf_nice | 0.58 [0.15, 1.18] | 2.5e-07 | 1.30 [1.04, 1.58] | 0.035 |

![ITL CDF multi](fig/itl_cdf_multi.png)

## Scenario `interference`

| metric | eevdf | eevdf_nice |
|---|---|---|
| throughput tok/s | 1.45 ± 1.38 | 21.9 ± 3.38 |
| TTFT p50 ms | 2167.9 ± 462.6 | 464.2 ± 81.7 |
| TTFT p99 ms | 2996.1 ± 1227.1 | 490.9 ± 86.1 |
| ITL p50 ms | 371.2 ± 200.5 | 30.9 ± 3.10 |
| ITL p95 ms | 2268.3 ± 2301.4 | 39.8 ± 4.15 |
| ITL p99 ms | 2486.8 ± 1616.9 | 45.7 ± 12.4 |
| E2E p50 ms | 16107.0 ± 2038.5 | 1443.9 ± 112.2 |
| E2E p99 ms | 51764.5 ± 85740.7 | 1664.9 ± 701.2 |
| LLM wait/slice us | 3867.0 ± 137.1 | 882.1 ± 279.3 |
| LLM migrations/s | 0.48 ± 0.27 | 1.21 ± 0.63 |
| LLM invol. cs/s | 437.3 ± 38.5 | 233.2 ± 16.5 |
| system cs/s | 1122.2 ± 7.50 | 610.9 ± 7.05 |
| CPU util % | 100.0 ± 0.02 | 100.0 ± 0.08 |
| BG CPUs used | 1.99 ± 0.00 | 0.31 ± 0.08 |

Against `eevdf` (pooled requests; tokens of one request are not independent, so treat p-values as descriptive and rely on the per-repetition CIs above):

| scheduler | ITL p99 ratio [95% CI] | ITL MWU p | E2E p99 ratio [95% CI] | E2E MWU p |
|---|---|---|---|---|
| eevdf_nice | 0.02 [0.01, 0.02] | 1.9e-182 | 0.02 [0.02, 0.05] | 3.2e-07 |

![ITL CDF interference](fig/itl_cdf_interference.png)

## Overview

![summary](fig/summary.png)

## Thread-level characterisation (baseline)

Top threads of llama-server by CPU time, summed over repetitions.

`single`:

| rank | comm | CPU s | wait s | wait/slice us | migrations | vol cs | invol cs |
|---|---|---|---|---|---|---|---|
| 0 | llama-server | 19.6 | 0.2 | 377 | 8 | 21 | 383 |
| 1 | llama-server | 19.5 | 0.1 | 286 | 1 | 20 | 484 |
| 2 | llama-server | 19.5 | 0.2 | 274 | 4 | 22 | 561 |
| 3 | llama-server | 19.3 | 0.3 | 122 | 3 | 31 | 2755 |
| 4 | llama-server | 0.0 | 0.1 | 223 | 8 | 412 | 135 |
| 5 | llama-server | 0.0 | 0.1 | 192 | 7 | 248 | 56 |
| 6 | llama-server | 0.0 | 0.1 | 329 | 5 | 143 | 27 |
| 7 | llama-server | 0.0 | 0.0 | 34 | 5 | 1185 | 22 |

`multi`:

| rank | comm | CPU s | wait s | wait/slice us | migrations | vol cs | invol cs |
|---|---|---|---|---|---|---|---|
| 0 | llama-server | 22.0 | 0.1 | 60 | 3 | 91 | 2176 |
| 1 | llama-server | 21.9 | 0.1 | 99 | 3 | 74 | 1121 |
| 2 | llama-server | 21.8 | 0.2 | 108 | 6 | 96 | 2136 |
| 3 | llama-server | 21.7 | 0.3 | 183 | 2 | 73 | 1366 |
| 4 | llama-server | 0.1 | 0.1 | 68 | 30 | 1247 | 57 |
| 5 | llama-server | 0.0 | 0.1 | 68 | 42 | 1254 | 41 |
| 6 | llama-server | 0.0 | 0.1 | 90 | 43 | 1228 | 62 |
| 7 | llama-server | 0.0 | 0.1 | 86 | 37 | 1262 | 69 |

`interference`:

| rank | comm | CPU s | wait s | wait/slice us | migrations | vol cs | invol cs |
|---|---|---|---|---|---|---|---|
| 0 | llama-server | 218.4 | 212.8 | 3754 | 42 | 7362 | 49322 |
| 1 | llama-server | 215.0 | 217.1 | 4006 | 19 | 6300 | 47894 |
| 2 | llama-server | 214.9 | 217.1 | 3983 | 26 | 6450 | 48048 |
| 3 | llama-server | 214.4 | 217.0 | 3957 | 23 | 7947 | 46891 |
| 4 | llama-server | 0.0 | 0.6 | 1467 | 10 | 355 | 82 |
| 5 | llama-server | 0.0 | 0.4 | 1115 | 14 | 333 | 37 |
| 6 | llama-server | 0.0 | 0.1 | 491 | 14 | 257 | 40 |
| 7 | llama-server | 0.0 | 0.2 | 600 | 8 | 211 | 44 |
