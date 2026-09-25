# Results: vm_smoke_v1_before_fix

- kernel `6.17.0-42-generic`, CPU `QEMU TCG CPU version 2.5+` x4
- model `synthetic-tiny-q4_k_m.gguf`, llama.cpp `version: 0.5.0-dev (build 1, commit cdc0642)`
- threads=4 parallel=4 prompt=64 gen=32 reps=1 bg=stress
- GPU: none

Values are mean ± 95% CI over repetitions. ITL = inter-token latency, E2E = end-to-end request latency.

## Scenario `single`

| metric | eevdf | eevdf_nice | scx_fifo | scx_prio | scx_llm |
|---|---|---|---|---|---|
| throughput tok/s | 8.70 | 8.70 | 8.45 | 8.47 | 8.33 |
| TTFT p50 ms | 1525.6 | 1590.4 | 1555.6 | 1542.4 | 1577.2 |
| TTFT p99 ms | 1555.6 | 1608.5 | 1638.5 | 1612.8 | 1631.0 |
| ITL p50 ms | 66.4 | 65.6 | 70.2 | 70.0 | 72.1 |
| ITL p95 ms | 82.5 | 79.0 | 90.3 | 85.9 | 89.3 |
| ITL p99 ms | 94.7 | 90.0 | 98.9 | 105.3 | 98.0 |
| E2E p50 ms | 3648.1 | 3703.8 | 3756.8 | 3789.1 | 3838.9 |
| E2E p99 ms | 3820.0 | 3748.1 | 3963.8 | 3830.1 | 3921.7 |
| LLM wait/slice us | 746.4 | 712.1 | 1404.1 | 1133.8 | 1189.1 |
| LLM migrations/s | 1.54 | 1.86 | 79.2 | 112.3 | 104.1 |
| LLM invol. cs/s | 80.9 | 73.6 | 104.9 | 143.1 | 134.9 |
| system cs/s | 171.7 | 164.0 | 231.9 | 274.9 | 262.2 |
| CPU util % | 100.0 | 100.0 | 100.0 | 99.9 | 99.9 |

sched_ext view (from scx_llm, bucket upper bounds):

| scheduler | LLM wait p99 us | BG wait p99 us | LLM CPU s | BG CPU s |
|---|---|---|---|---|
| scx_fifo | 8389 | 16777 | 128.1 | 2.7 |
| scx_prio | 8389 | 33554 | 124.5 | 2.4 |
| scx_llm | 8389 | 33554 | 126.2 | 2.3 |

Against `eevdf` (pooled requests; tokens of one request are not independent, so treat p-values as descriptive and rely on the per-repetition CIs above):

| scheduler | ITL p99 ratio [95% CI] | ITL MWU p | E2E p99 ratio [95% CI] | E2E MWU p |
|---|---|---|---|---|
| eevdf_nice | 0.95 [0.88, 1.16] | 0.1 | 0.98 [0.97, 1.03] | 0.59 |
| scx_fifo | 1.04 [1.00, 1.17] | 0.00067 | 1.04 [0.99, 1.09] | 0.026 |
| scx_prio | 1.11 [0.94, 1.36] | 0.0011 | 1.00 [0.99, 1.05] | 0.041 |
| scx_llm | 1.03 [0.96, 1.16] | 1.1e-08 | 1.03 [1.01, 1.07] | 0.015 |

![ITL CDF single](fig/itl_cdf_single.png)

## Scenario `multi`

| metric | eevdf | eevdf_nice | scx_fifo | scx_prio | scx_llm |
|---|---|---|---|---|---|
| throughput tok/s | 11.5 | 10.8 | 10.2 | 10.0 | 10.1 |
| TTFT p50 ms | 3386.3 | 3755.1 | 4813.9 | 4888.7 | 4898.8 |
| TTFT p99 ms | 3419.5 | 4620.9 | 4960.0 | 5098.7 | 4992.6 |
| ITL p50 ms | 247.8 | 238.6 | 248.5 | 251.2 | 248.6 |
| ITL p95 ms | 280.5 | 294.2 | 280.9 | 283.8 | 287.9 |
| ITL p99 ms | 301.0 | 1006.9 | 301.1 | 299.1 | 310.8 |
| E2E p50 ms | 10997.4 | 11908.7 | 12553.3 | 12715.9 | 12615.0 |
| E2E p99 ms | 11365.7 | 12144.0 | 12619.4 | 12945.8 | 12983.6 |
| LLM wait/slice us | 1041.6 | 666.3 | 1713.1 | 1427.6 | 1415.9 |
| LLM migrations/s | 4.83 | 4.09 | 77.3 | 101.7 | 97.9 |
| LLM invol. cs/s | 86.4 | 97.7 | 102.8 | 131.6 | 130.1 |
| system cs/s | 214.5 | 241.4 | 225.4 | 257.9 | 257.7 |
| CPU util % | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |

sched_ext view (from scx_llm, bucket upper bounds):

| scheduler | LLM wait p99 us | BG wait p99 us | LLM CPU s | BG CPU s |
|---|---|---|---|---|
| scx_fifo | 16777 | 16777 | 183.4 | 3.1 |
| scx_prio | 16777 | 33554 | 187.0 | 3.6 |
| scx_llm | 8389 | 33554 | 186.2 | 3.3 |

Against `eevdf` (pooled requests; tokens of one request are not independent, so treat p-values as descriptive and rely on the per-repetition CIs above):

| scheduler | ITL p99 ratio [95% CI] | ITL MWU p | E2E p99 ratio [95% CI] | E2E MWU p |
|---|---|---|---|---|
| eevdf_nice | 3.34 [1.13, 6.08] | 1.1e-07 | 1.07 [1.06, 1.07] | 0.00025 |
| scx_fifo | 1.00 [0.96, 11.04] | 0.52 | 1.11 [1.11, 1.12] | 3.7e-05 |
| scx_prio | 0.99 [0.97, 11.37] | 0.00011 | 1.14 [1.14, 1.14] | 3.7e-05 |
| scx_llm | 1.03 [0.99, 11.22] | 0.039 | 1.14 [1.12, 1.15] | 3.7e-05 |

![ITL CDF multi](fig/itl_cdf_multi.png)

## Scenario `interference`

| metric | eevdf | eevdf_nice | scx_fifo | scx_prio | scx_llm |
|---|---|---|---|---|---|
| throughput tok/s | 1.64 | 8.36 | 1.20 | 5.94 | 5.65 |
| TTFT p50 ms | 3364.4 | 1599.4 | 3564.2 | 1967.7 | 2017.7 |
| TTFT p99 ms | 3558.5 | 1629.4 | 3644.2 | 2067.0 | 2100.9 |
| ITL p50 ms | 518.8 | 67.7 | 818.8 | 108.2 | 117.1 |
| ITL p95 ms | 571.3 | 93.8 | 873.5 | 139.7 | 149.7 |
| ITL p99 ms | 605.5 | 128.6 | 898.7 | 154.3 | 167.7 |
| E2E p50 ms | 19577.6 | 3781.1 | 26913.4 | 5373.6 | 5660.1 |
| E2E p99 ms | 19718.2 | 3911.1 | 28014.3 | 5442.4 | 5752.6 |
| LLM wait/slice us | 3415.6 | 729.9 | 6391.8 | 1165.0 | 1297.6 |
| LLM migrations/s | 0.38 | 0.91 | 184.0 | 532.5 | 525.6 |
| LLM invol. cs/s | 565.2 | 134.5 | 317.4 | 586.5 | 574.5 |
| system cs/s | 1142.2 | 254.1 | 693.4 | 968.0 | 953.2 |
| CPU util % | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| BG CPUs used | 1.94 | 0.09 | 1.98 | 0.60 | 0.66 |

sched_ext view (from scx_llm, bucket upper bounds):

| scheduler | LLM wait p99 us | BG wait p99 us | LLM CPU s | BG CPU s |
|---|---|---|---|---|
| scx_fifo | 16777 | 16777 | 350.0 | 330.2 |
| scx_prio | 8389 | 33554 | 145.3 | 28.8 |
| scx_llm | 8389 | 33554 | 147.9 | 31.9 |

Against `eevdf` (pooled requests; tokens of one request are not independent, so treat p-values as descriptive and rely on the per-repetition CIs above):

| scheduler | ITL p99 ratio [95% CI] | ITL MWU p | E2E p99 ratio [95% CI] | E2E MWU p |
|---|---|---|---|---|
| eevdf_nice | 0.21 [0.16, 0.34] | 1.8e-62 | 0.20 [0.19, 0.20] | 0.0022 |
| scx_fifo | 1.48 [1.38, 1.57] | 6.3e-36 | 1.42 [1.37, 1.43] | 0.0022 |
| scx_prio | 0.25 [0.23, 0.28] | 1.8e-62 | 0.28 [0.27, 0.28] | 0.0022 |
| scx_llm | 0.28 [0.25, 0.32] | 1.8e-62 | 0.29 [0.29, 0.29] | 0.0022 |

![ITL CDF interference](fig/itl_cdf_interference.png)

## Overview

![summary](fig/summary.png)

## Thread-level characterisation (baseline)

Top threads of llama-server by CPU time, summed over repetitions.

`single`:

| rank | comm | CPU s | wait s | wait/slice us | migrations | vol cs | invol cs |
|---|---|---|---|---|---|---|---|
| 0 | llama-server | 22.0 | 0.1 | 1450 | 1 | 0 | 82 |
| 1 | llama-server | 21.9 | 0.2 | 793 | 4 | 0 | 256 |
| 2 | llama-server | 21.9 | 0.2 | 735 | 3 | 0 | 289 |
| 3 | llama-server | 21.0 | 0.8 | 867 | 3 | 25 | 936 |
| 4 | llama-server | 0.1 | 0.2 | 422 | 7 | 560 | 17 |
| 5 | llama-server | 0.1 | 0.1 | 317 | 3 | 267 | 83 |
| 6 | llama-server | 0.1 | 0.1 | 1393 | 2 | 53 | 20 |
| 7 | llama-server | 0.1 | 0.1 | 1268 | 1 | 49 | 26 |

`multi`:

| rank | comm | CPU s | wait s | wait/slice us | migrations | vol cs | invol cs |
|---|---|---|---|---|---|---|---|
| 0 | llama-server | 33.2 | 0.3 | 627 | 4 | 0 | 481 |
| 1 | llama-server | 33.1 | 0.4 | 794 | 10 | 0 | 536 |
| 2 | llama-server | 32.8 | 0.6 | 1012 | 11 | 0 | 625 |
| 3 | llama-server | 32.2 | 0.9 | 1022 | 10 | 63 | 863 |
| 4 | llama-server | 0.2 | 0.3 | 1120 | 18 | 281 | 26 |
| 5 | llama-server | 0.2 | 0.3 | 948 | 23 | 290 | 32 |
| 6 | llama-server | 0.2 | 0.2 | 323 | 0 | 388 | 199 |
| 7 | llama-server | 0.2 | 1.3 | 4663 | 20 | 256 | 28 |

`interference`:

| rank | comm | CPU s | wait s | wait/slice us | migrations | vol cs | invol cs |
|---|---|---|---|---|---|---|---|
| 0 | llama-server | 64.8 | 51.9 | 3328 | 0 | 47 | 15561 |
| 1 | llama-server | 59.2 | 58.0 | 3470 | 1 | 0 | 16721 |
| 2 | llama-server | 58.8 | 58.4 | 3496 | 1 | 0 | 16707 |
| 3 | llama-server | 58.5 | 58.7 | 3505 | 1 | 2 | 16751 |
| 4 | llama-server | 0.1 | 0.1 | 409 | 1 | 258 | 71 |
| 5 | llama-server | 0.1 | 0.5 | 819 | 14 | 556 | 39 |
| 6 | llama-server | 0.1 | 1.2 | 10256 | 3 | 58 | 58 |
| 7 | llama-server | 0.1 | 0.2 | 1381 | 3 | 60 | 69 |
