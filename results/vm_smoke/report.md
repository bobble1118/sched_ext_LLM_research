# Results: vm_smoke

- kernel `6.17.0-42-generic`, CPU `QEMU TCG CPU version 2.5+` x4
- model `synthetic-tiny-q4_k_m.gguf`, llama.cpp `version: 0.5.0-dev (build 1, commit cdc0642)`
- threads=4 parallel=4 prompt=64 gen=32 reps=1 bg=stress
- GPU: none

Values are mean ± 95% CI over repetitions. ITL = inter-token latency, E2E = end-to-end request latency.

## Scenario `single`

| metric | eevdf | eevdf_nice | scx_fifo | scx_prio | scx_llm |
|---|---|---|---|---|---|
| throughput tok/s | 9.03 | 9.01 | 8.63 | 8.68 | 8.82 |
| TTFT p50 ms | 1507.4 | 1504.2 | 1546.4 | 1514.0 | 1528.7 |
| TTFT p99 ms | 1559.1 | 1559.5 | 1666.1 | 1593.3 | 1564.7 |
| ITL p50 ms | 64.1 | 64.5 | 69.1 | 68.8 | 67.7 |
| ITL p95 ms | 74.8 | 73.3 | 81.4 | 85.2 | 77.4 |
| ITL p99 ms | 84.1 | 80.9 | 90.7 | 94.3 | 83.9 |
| E2E p50 ms | 3563.2 | 3536.9 | 3717.7 | 3678.8 | 3616.1 |
| E2E p99 ms | 3612.0 | 3645.0 | 3786.2 | 3791.6 | 3676.3 |
| LLM wait/slice us | 722.5 | 714.1 | 1410.8 | 1164.0 | 1282.8 |
| LLM migrations/s | 1.46 | 2.16 | 78.4 | 107.7 | 87.3 |
| LLM invol. cs/s | 83.0 | 78.9 | 103.2 | 125.2 | 111.2 |
| system cs/s | 172.7 | 172.2 | 229.8 | 246.5 | 231.8 |
| CPU util % | 100.0 | 100.0 | 100.0 | 100.0 | 99.9 |

sched_ext view (from scx_llm, bucket upper bounds):

| scheduler | LLM wait p99 us | BG wait p99 us | LLM CPU s | BG CPU s |
|---|---|---|---|---|
| scx_fifo | 8389 | 16777 | 127.4 | 0.6 |
| scx_prio | 8389 | 536871 | 123.2 | 0.2 |
| scx_llm | 16777 | 33554 | 121.2 | 0.3 |

Against `eevdf` (pooled requests; tokens of one request are not independent, so treat p-values as descriptive and rely on the per-repetition CIs above):

| scheduler | ITL p99 ratio [95% CI] | ITL MWU p | E2E p99 ratio [95% CI] | E2E MWU p |
|---|---|---|---|---|
| eevdf_nice | 0.96 [0.91, 1.21] | 0.8 | 1.01 [0.98, 1.02] | 0.7 |
| scx_fifo | 1.08 [1.02, 1.23] | 1.6e-08 | 1.05 [1.04, 1.06] | 0.0043 |
| scx_prio | 1.12 [1.05, 1.53] | 1.7e-08 | 1.05 [1.02, 1.06] | 0.0043 |
| scx_llm | 1.00 [0.96, 1.16] | 6.5e-05 | 1.02 [1.00, 1.03] | 0.015 |

![ITL CDF single](fig/itl_cdf_single.png)

## Scenario `multi`

| metric | eevdf | eevdf_nice | scx_fifo | scx_prio | scx_llm |
|---|---|---|---|---|---|
| throughput tok/s | 10.7 | 10.7 | 11.3 | 10.5 | 10.4 |
| TTFT p50 ms | 4583.3 | 4524.1 | 3094.2 | 4552.3 | 4776.6 |
| TTFT p99 ms | 4661.5 | 4648.9 | 3936.3 | 4862.8 | 4854.4 |
| ITL p50 ms | 234.2 | 233.4 | 242.0 | 240.0 | 240.4 |
| ITL p95 ms | 254.5 | 296.2 | 274.1 | 275.2 | 274.9 |
| ITL p99 ms | 275.5 | 323.4 | 1742.6 | 300.3 | 299.0 |
| E2E p50 ms | 11941.6 | 11957.8 | 11311.9 | 12134.9 | 12328.0 |
| E2E p99 ms | 11985.8 | 12039.7 | 11518.4 | 12332.1 | 12420.3 |
| LLM wait/slice us | 818.1 | 692.3 | 1692.0 | 1405.0 | 1649.4 |
| LLM migrations/s | 3.66 | 3.39 | 83.3 | 104.5 | 84.9 |
| LLM invol. cs/s | 91.4 | 102.4 | 107.6 | 124.7 | 111.0 |
| system cs/s | 220.7 | 245.0 | 238.1 | 248.9 | 231.3 |
| CPU util % | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |

sched_ext view (from scx_llm, bucket upper bounds):

| scheduler | LLM wait p99 us | BG wait p99 us | LLM CPU s | BG CPU s |
|---|---|---|---|---|
| scx_fifo | 16777 | 33554 | 171.0 | 0.3 |
| scx_prio | 8389 | 536871 | 180.8 | 0.3 |
| scx_llm | 16777 | 33554 | 183.1 | 0.5 |

Against `eevdf` (pooled requests; tokens of one request are not independent, so treat p-values as descriptive and rely on the per-repetition CIs above):

| scheduler | ITL p99 ratio [95% CI] | ITL MWU p | E2E p99 ratio [95% CI] | E2E MWU p |
|---|---|---|---|---|
| eevdf_nice | 1.17 [0.10, 11.53] | 0.33 | 1.00 [1.00, 1.01] | 0.26 |
| scx_fifo | 6.32 [0.10, 6.58] | 1.7e-13 | 0.96 [0.96, 0.96] | 3.7e-05 |
| scx_prio | 1.09 [0.10, 11.49] | 4.6e-07 | 1.03 [1.03, 1.03] | 0.00031 |
| scx_llm | 1.09 [0.09, 12.19] | 1.9e-10 | 1.04 [1.03, 1.04] | 3.7e-05 |

![ITL CDF multi](fig/itl_cdf_multi.png)

## Scenario `interference`

| metric | eevdf | eevdf_nice | scx_fifo | scx_prio | scx_llm |
|---|---|---|---|---|---|
| throughput tok/s | 1.92 | 8.48 | 1.29 | 8.72 | 5.78 |
| TTFT p50 ms | 3364.3 | 1559.1 | 3611.8 | 1533.8 | 2011.7 |
| TTFT p99 ms | 3431.5 | 1647.1 | 3713.4 | 1562.1 | 2107.3 |
| ITL p50 ms | 503.4 | 66.1 | 747.5 | 67.9 | 112.3 |
| ITL p95 ms | 561.1 | 86.2 | 859.6 | 81.2 | 140.2 |
| ITL p99 ms | 624.3 | 200.5 | 867.7 | 91.7 | 151.5 |
| E2E p50 ms | 19434.6 | 3768.2 | 24968.7 | 3681.0 | 5545.1 |
| E2E p99 ms | 19868.0 | 3898.7 | 26205.6 | 3784.0 | 5657.2 |
| LLM wait/slice us | 3514.8 | 768.9 | 6430.7 | 1057.1 | 2438.9 |
| LLM migrations/s | 0.49 | 1.63 | 167.6 | 131.7 | 325.8 |
| LLM invol. cs/s | 549.8 | 152.4 | 315.1 | 145.5 | 348.2 |
| system cs/s | 1113.3 | 277.7 | 689.5 | 274.4 | 602.1 |
| CPU util % | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| BG CPUs used | 1.95 | 0.10 | 1.98 | 0.04 | 0.79 |

sched_ext view (from scx_llm, bucket upper bounds):

| scheduler | LLM wait p99 us | BG wait p99 us | LLM CPU s | BG CPU s |
|---|---|---|---|---|
| scx_fifo | 16777 | 16777 | 336.6 | 301.1 |
| scx_prio | 8389 | 1073742 | 124.1 | 8.1 |
| scx_llm | 8389 | 33554 | 142.1 | 33.3 |

Against `eevdf` (pooled requests; tokens of one request are not independent, so treat p-values as descriptive and rely on the per-repetition CIs above):

| scheduler | ITL p99 ratio [95% CI] | ITL MWU p | E2E p99 ratio [95% CI] | E2E MWU p |
|---|---|---|---|---|
| eevdf_nice | 0.32 [0.15, 0.37] | 6.9e-62 | 0.20 [0.19, 0.20] | 0.0022 |
| scx_fifo | 1.39 [1.06, 1.52] | 1.4e-34 | 1.32 [1.26, 1.35] | 0.0022 |
| scx_prio | 0.15 [0.11, 0.16] | 1.8e-62 | 0.19 [0.19, 0.19] | 0.0022 |
| scx_llm | 0.24 [0.18, 0.28] | 4.2e-61 | 0.28 [0.28, 0.29] | 0.0022 |

![ITL CDF interference](fig/itl_cdf_interference.png)

## Overview

![summary](fig/summary.png)

## Thread-level characterisation (baseline)

Top threads of llama-server by CPU time, summed over repetitions.

`single`:

| rank | comm | CPU s | wait s | wait/slice us | migrations | vol cs | invol cs |
|---|---|---|---|---|---|---|---|
| 0 | llama-server | 21.2 | 0.1 | 432 | 1 | 0 | 307 |
| 1 | llama-server | 21.1 | 0.2 | 1125 | 4 | 0 | 219 |
| 2 | llama-server | 21.0 | 0.3 | 1738 | 2 | 0 | 192 |
| 3 | llama-server | 20.5 | 0.6 | 721 | 2 | 33 | 797 |
| 4 | llama-server | 0.1 | 0.1 | 256 | 4 | 552 | 20 |
| 5 | llama-server | 0.1 | 0.2 | 2585 | 3 | 44 | 29 |
| 6 | llama-server | 0.1 | 0.1 | 895 | 1 | 39 | 17 |
| 7 | llama-server | 0.1 | 0.1 | 864 | 3 | 47 | 24 |

`multi`:

| rank | comm | CPU s | wait s | wait/slice us | migrations | vol cs | invol cs |
|---|---|---|---|---|---|---|---|
| 0 | llama-server | 35.4 | 0.5 | 765 | 6 | 0 | 602 |
| 1 | llama-server | 35.3 | 0.5 | 1200 | 5 | 0 | 451 |
| 2 | llama-server | 35.3 | 0.6 | 736 | 4 | 0 | 770 |
| 3 | llama-server | 34.8 | 0.9 | 812 | 9 | 74 | 1015 |
| 4 | llama-server | 0.2 | 0.3 | 909 | 12 | 287 | 30 |
| 5 | llama-server | 0.2 | 0.5 | 1487 | 15 | 323 | 42 |
| 6 | llama-server | 0.2 | 0.3 | 762 | 21 | 294 | 36 |
| 7 | llama-server | 0.2 | 0.2 | 342 | 0 | 471 | 224 |

`interference`:

| rank | comm | CPU s | wait s | wait/slice us | migrations | vol cs | invol cs |
|---|---|---|---|---|---|---|---|
| 0 | llama-server | 51.7 | 48.2 | 3591 | 0 | 0 | 13429 |
| 1 | llama-server | 51.5 | 48.4 | 3544 | 0 | 2 | 13649 |
| 2 | llama-server | 51.1 | 48.3 | 3477 | 0 | 112 | 13779 |
| 3 | llama-server | 50.5 | 49.5 | 3608 | 1 | 1 | 13711 |
| 4 | llama-server | 0.1 | 0.3 | 615 | 6 | 510 | 22 |
| 5 | llama-server | 0.1 | 0.2 | 697 | 7 | 250 | 78 |
| 6 | llama-server | 0.1 | 0.2 | 1525 | 2 | 55 | 66 |
| 7 | llama-server | 0.1 | 0.7 | 9653 | 10 | 42 | 33 |
