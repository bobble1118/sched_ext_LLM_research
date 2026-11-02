# 開發過程紀錄（procedure.md）

本文件依時間順序記錄：如何把 `prrposal.pdf`（*Workload-Aware CPU Scheduling for
Local LLM Inference Using sched_ext*）落實成可在 Linux 上實測的專案、每一步做了什麼、
為什麼這樣做、驗證了什麼，以及過程中發現並修正的不合理之處。
每一節都附上可以直接重跑的指令。

---

## 0. 提案 → 專案元件對照

| 提案內容 | 專案中的實作 |
|---|---|
| 以 sched_ext 實作 workload-aware scheduler（§2、§3） | `scheds/scx_llm.bpf.c`（BPF 政策）＋ `scheds/scx_llm.c`（載入器） |
| Task classification：PID / TID / thread group / cgroup | `scx_llm -p PID -t TID -c COMM -g CGROUP`，使用者空間每 200 ms 同步到 BPF hash map |
| Priority-aware scheduling | LLM 類別 deadline 較早＋對背景任務搶占（`SCX_ENQ_PREEMPT` / `SCX_KICK_PREEMPT`） |
| CPU locality via soft affinity | slice 用完時在 `ops.dispatch` 讓 LLM 任務留在原 CPU；喚醒時優先 prev CPU（`scx_bpf_select_cpu_dfl`）；prev CPU 在跑背景任務就直接搶回 |
| 等待時間補償（防 starvation） | 背景任務 deadline = 等待起點 + lag：等越久優先權越高；因補償而上 CPU 的背景任務保證跑滿一個 slice |
| Work-conserving | 有工作入列就 kick idle CPU；任一佇列不為空時 CPU 不會閒置 |
| 預設 Linux scheduler 為主要 baseline | `eevdf`（不載入 sched_ext） |
| Priority/FIFO scheduler 為對照組 | `scx_fifo`（sched_ext 但無政策）、`scx_prio`（近乎嚴格的優先權：lag 1 s，沒有 20 ms 的補償，也不搶回 prev CPU） |
| llama.cpp＋量化本地 LLM | llama.cpp（釘選 tag `b11172`）＋ Qwen2.5-0.5B-Instruct Q4_K_M |
| 三種情境：single / multi / background interference | `bench/run_matrix.py --scenarios single multi interference [interference_multi]` |
| TTFT、ITL、throughput、P50/P95/P99 | `bench/llm_client.py`（逐 token 時間戳） |
| context switches、migrations、CPU/GPU utilization | `bench/procstat.py`（/proc 每執行緒計數器、/proc/stat、nvidia-smi）＋ scx_llm 自己的 per-class 等待時間直方圖 |
| 統計分析與 profiling | `bench/analyze.py`（重複次數為單位的 95% CI、Mann-Whitney U、P99 比值 bootstrap CI、ITL CDF、執行緒層級特徵化） |

---

## 1. 環境盤點與限制（開發用沙盒）

開發是在一台雲端沙盒上進行（4 vCPU Xeon、15 GB RAM、無 GPU），先確認能做什麼：

```bash
uname -r                                   # 6.18.44
zcat /proc/config.gz | grep SCHED_CLASS_EXT  # "# CONFIG_SCHED_CLASS_EXT is not set"
ls /dev/kvm                                # 不存在
curl -sI https://huggingface.co            # 被網路政策擋下 (403)
```

遇到三個限制，以及對應的解法：

1. **核心沒有 sched_ext** → 下載 Ubuntu 24.04 HWE 核心 `6.17.0-42-generic`
   （確認 `CONFIG_SCHED_CLASS_EXT=y`、`CONFIG_EXT_GROUP_SCHED=y`），
   用 virtme-ng + QEMU 開機，共用 host 的 root filesystem。這就是 `vm/run_in_vm.sh`。
2. **沒有 KVM** → QEMU 只能用 TCG 軟體模擬，比原生慢 10–50 倍：
   在 VM 裡的數字只能用來做**功能驗證**與**定性**比較，不能當論文數據。
3. **Hugging Face 被擋** → 寫了 `scripts/make_synthetic_model.py`，
   用 llama.cpp 內附的 gguf-py 產生**與 Qwen2.5-0.5B 完全同形狀**的隨機權重模型
   （24 層、hidden 896、14/2 heads、FFN 4864、vocab 151936、tied embedding）。
   量化後 494.03M 參數、374 MiB，與官方 Q4_K_M 檔相符。排程研究只取決於計算型態
   （矩陣形狀、執行緒數、同步方式），不取決於輸出文字品質，所以可作為替身；
   基準測試一律 `ignore_eos` 固定輸出長度。**在你自己的機器上請用真模型**
   （`scripts/download_model.sh`）。

---

## 2. LLM 選擇

選 **Qwen2.5-0.5B-Instruct（GGUF Q4_K_M，約 400 MB）**，理由：

- 主流、官方有 GGUF 發佈，可重現；
- 最輕量的一級（載入約 1 秒、任何 CPU 都能跑），符合「最簡單 workload」的要求；
- 仍然走完整的 llama.cpp 管線：tokenizer、KV cache、多 slot continuous batching、
  多執行緒 matmul 與 barrier 同步，這些正是 CPU 排程會影響的部分。

在沙盒的 4 核上：prefill 約 340 tok/s、decode 約 43 tok/s（`llama-bench -t 4`）。
另有 `--tiny`（約 1,100 萬參數）用於模擬器裡的功能測試。

---

## 3. 建置相依（第三方原始碼釘選版本）

| 元件 | 版本 | 來源 / 理由 |
|---|---|---|
| sched_ext BPF 標頭 | Linux **v6.17** `tools/sched_ext/include` | 直接 vendor 到 `third_party/scx/include`；含 6.12 以後各版本的 compat 巨集（如 `scx_bpf_dispatch` → `scx_bpf_dsq_insert` 改名），同一份二進位可在 6.12+ 核心上執行 |
| libbpf / bpftool | bpftool **v7.6.0**（內含 libbpf 1.6） | `scripts/setup_deps.sh` clone；Makefile 靜態連結 libbpf，並用 bootstrap bpftool 產生 skeleton。發行版的 libbpf（Ubuntu 24.04 為 1.3）太舊 |
| llama.cpp | tag **b11172** | CPU 版；偵測到 `nvcc` 時自動開 CUDA |
| vmlinux.h | 建置時由 `bpftool btf dump file /sys/kernel/btf/vmlinux` 產生 | Makefile 會檢查裡面有沒有 `struct sched_ext_ops`，沒有就明確報錯 |

```bash
scripts/setup_deps.sh              # 一次完成；--no-pkgs 跳過 apt/dnf/pacman
make -C scheds                     # 只重建排程器
make -C scheds VMLINUX_BTF=/path/to/vmlinux   # 對另一個核心的 BTF 編譯
```

---

## 4. scx_llm 設計與實作

### 4.1 任務分類

- BPF 端兩個 hash map：`llm_tgids`（整個行程）與 `llm_tids`（單一執行緒）。
- 使用者空間（`scx_llm.c`）每 200 ms 掃描 `/proc/*/comm`（`-c`）、
  cgroup v2 的 `cgroup.procs`（`-g`）與存活的 `-p` PID，把差異同步進 map。
  分類放在使用者空間，BPF 熱路徑只剩一次 hash lookup。
- map 有變動時，使用者空間把 `cls_gen` 加一；BPF 在 `ops.enqueue`
  （每個 slice 至少一次）與 `ops.runnable` 發現任務快取的 generation 過期就重新分類。
  **只在喚醒時重新分類是不夠的**：從不睡眠的 CPU hog 會永遠停留在舊類別
  （self-test 抓到的 bug，見 7.1 #12）。
- map 在 attach **之前**就先填好；載入器自己的 PID 也放進 LLM 類別
  （控制面不能被 LLM 餓死，否則連重新掃描都做不了）。

### 4.2 排序：deadline＝優先權＋等待時間補償

兩個以 deadline（vtime）排序的 DSQ：`LLM_DSQ` 與 `BG_DSQ`：

```
deadline = wait_start + class_lag + slice * 100 / weight
class_lag = 0（LLM）/ bg_lag（背景，預設 20 ms；prio 模式 1 s）
```

`ops.dispatch()` 取兩個佇列頭中 deadline 較早的那個（用 DSQ iterator 偷看佇列頭）：

- 同一時刻變成 runnable 的 LLM 任務，一定排在背景任務前面（優先權）。
- 背景任務一旦等了超過 `bg_lag`，它的 deadline 就比任何新來的 LLM 任務早：
  **等待越久、有效優先權越高**，starvation 上限約為 `bg_lag + slice`（等待時間補償）。
- 因為補償而上 CPU 的背景任務，在 `cpu_ctx.protect_until` 期間不會被搶占，
  保證它真的拿到一個完整 slice，否則補償會被立刻搶占抵銷。
- 理論上，當 LLM 占滿所有 CPU 時，背景可得的 CPU 比例約為
  `slice / (bg_lag + slice)` = 5 / 25 = 20%；self-test 實測 19.6%（第 8 節）。
- `slice * 100 / weight` 讓 `nice` 值在同一類別內仍然有效。

### 4.3 Soft affinity 與搶占

llama.cpp 的 worker 執行緒以 barrier 同步：只要一條被遷移或延遲，全部都要等。

1. **slice 用完時留在原 CPU**：sched_ext 在 `ops.dispatch()` 被呼叫時，
   前一個任務（`prev`）**還在 CPU 上、尚未重新入列**。若 `prev` 是 LLM 任務、
   沒有其他 LLM 任務在等、也沒有背景任務逾期，就直接補滿它的 slice 讓它繼續跑：
   不遷移、不需要一次搶占來回（`keep_local` 計數）。
2. **喚醒時**：`scx_bpf_select_cpu_dfl` 優先 prev CPU，其次同 LLC 的閒置 core；
   有 idle CPU 就直接過去（work-conserving 優先於嚴格 locality，因此稱 *soft* affinity）。
3. **競爭時**：若 LLM 任務的 prev CPU 正在跑背景任務，直接插入該 CPU 的 local DSQ
   並加 `SCX_ENQ_PREEMPT`（cache 仍是熱的）；否則進 `LLM_DSQ`，並對一顆正在跑
   背景任務的 CPU 送 `SCX_KICK_PREEMPT`。

### 4.4 其他

- 綁定單一 CPU 的 kthread 直接放進 local DSQ，永不延遲（避免拖慢 I/O 完成、RCU 等）。
- `prio` 模式的 lag 設為 1 秒而不是無限大：對任何實際的 LLM 突發負載都等同嚴格優先權，
  但背景任務（包括啟動實驗的 shell）至少每秒還能跑一次，sched_ext 30 秒的 watchdog
  也永遠不會觸發（最初設 5 秒，結果 I/O 型背景任務每次喚醒都要等 5 秒，見 7.1 #14）。
- 統計（per-CPU map）：各類別的 runnable→running 等待時間 log2 直方圖、
  CPU 使用時間、migration 次數、搶占次數、starvation guard 次數；
  每秒印出一次，`-o` 在結束時寫成 JSON，由 `run_matrix.py` 收進結果檔。

### 4.5 模式（消融／對照）

| 名稱 | 參數 | 用途 |
|---|---|---|
| `scx_fifo` | `-m fifo` | 只「換成 sched_ext」而沒有任何政策：分離框架本身的影響 |
| `scx_prio` | `-m prio` | 近乎嚴格的類別優先權＋搶占（lag 1 s）；slice 到期同樣留在原 CPU，但不搶回 prev CPU |
| `scx_llm` | `-m llm` | 完整政策 |
| `scx_llm_noloc` / `scx_llm_nopreempt` | `-L` / `-P` | 個別機制的消融（`-L` 關閉「搶回 prev CPU」，`-P` 關閉所有對背景任務的搶占） |
| `scx_llm_core` / `scx_llm_sticky` | `-C` / `-S` | 喚醒時的 CPU 選擇：`-C` 踢閒置 CPU 時偏好整顆閒置的核；`-S` prev CPU 閒置就留在原地（`scx_bpf_select_cpu_dfl` 會因 SMT 兄弟忙碌而換核） |
| `scx_llm_lag5` / `scx_llm_lag80` | `-l 5000` / `-l 80000` | 逐任務 aging 的 `bg_lag` 掃描（預設 20 ms） |
| `scx_llm_gang10` / `scx_llm_gang18` | `-G 10` / `-G 18` | gang aging：每 50 ms 的前 10% / 18% 讓所有 CPU 同時跑背景任務，其餘時間嚴格 LLM 優先；避免 aging 一次只停一條 worker 而卡住整個 barrier |

---

## 5. 量測工具

- `bench/llm_client.py`：以 SSE 串流呼叫 llama-server `/completion`，記錄每個 token 的到達時間。
  prompt 是固定長度、固定 seed 的隨機 token id（prefill 工作量完全一致），
  `cache_prompt=false`、`ignore_eos=true`。支援 closed loop（`-c` 個 client）
  與 open loop（`--rate`，Poisson 到達；延遲從「預定到達時間」起算，避免 coordinated omission）。
- `bench/procstat.py`：`/proc/<pid>/task/*/{schedstat,status,sched}`：每執行緒的 CPU 時間、
  run-queue 等待時間、timeslice 數、自願／非自願 context switch、migration；
  `/proc/stat`：系統 CPU 使用率與 context switch；有 `nvidia-smi` 時取樣 GPU 使用率。
  這些計數器由排程核心維護，EEVDF 與 sched_ext 下可以直接比較。
- 背景負載：`stress-ng --cpu N --cpu-method matrixprod`，或 `bench/bg_compile.sh`
  （無限迴圈重新編譯 llama.cpp，最接近「一邊編譯一邊用 LLM」）。
  另外量測背景負載在同一時間窗內實際用掉的 CPU 秒數（`bg_cpu_s`），
  以量化「為了 LLM 犧牲了多少背景工作」。
- `bench/run_matrix.py`：每個 cell 都重新啟動 排程器 → llama-server → warm-up →
  背景負載 → 快照 → 量測 → 快照 → 全部關閉；每個重複次數把排程器順序打亂，避免漂移偏差。
- `bench/analyze.py`：`report.md`、`summary.csv`、`fig/*.png`。

---

## 6. 驗證過程與結果

逐項紀錄與數據見第 8 節；每一步都在「發現問題 → 修正 → 重跑」的循環中完成，
修正內容整理在第 7 節。

---

## 7. 發現並修正的不合理之處

### 7.1 實作過程中發現的問題

| # | 問題 | 發現方式 | 修正 |
|---|---|---|---|
| 1 | 自訂 enum `NR_STATS` 與 `vmlinux.h` 裡的核心 enum 同名，編譯失敗 | 第一次編譯 | 專案的所有 enum 加上 `LLM_` 前綴 |
| 2 | 量測用的 client 與 llama-server 在同一台機器上：在 `prio/llm` 模式下它會被當成背景任務而延遲讀取 token，量到的延遲會被**排程器本身**扭曲 | 設計檢查 | client 被視為 LLM 應用的前端：以 `-p <client pid>` 納入 LLM 類別；`eevdf_nice` 時 client 也同樣 renice |
| 3 | 「`nice -10` llama-server」這個直覺 baseline 完全無效（背景剛好用滿 2.0 顆 CPU） | host 上 EEVDF 實測 | 原因是 **autogroup**：EEVDF 先在 session 之間平分 CPU，nice 只在 session 內部有效。`eevdf_nice` 改為同時設定 `/proc/<pid>/autogroup`，並把 autogroup 狀態記錄在 `meta.json` |
| 4 | 背景負載由 orchestrator 產生，會繼承 orchestrator 的 nice 值 | code review | 產生背景負載時用 `preexec_fn` 把 nice 重設為 0，並使用獨立 session |
| 5 | 以 `-march=native` 編譯的 llama.cpp 在 VM 內 `Illegal instruction`（host 有 AVX-512/AMX，TCG 模擬的 CPU 只有 AVX2） | VM 內 llama-server 無訊息結束 | `setup_deps.sh --portable`：`GGML_BACKEND_DL` + `GGML_CPU_ALL_VARIANTS`，執行期挑選最佳 CPU 後端 |
| 6 | virtme-ng 在沒有 TTY 的環境會吞掉 guest 的輸出 | VM 測試 | `vm/run_in_vm.sh` 把命令與輸出都經由 `results/` 下的檔案傳遞，並回傳 guest 內的 exit code |
| 7 | guest 內 loopback 沒起來（缺 `ip`），llama-server 無法 listen 127.0.0.1 | VM 開機訊息 | 安裝 iproute2，腳本在 guest 內先 `ip link set lo up` |
| 8 | 背景任務若只靠 deadline 補償上了 CPU，隨即又被下一個 LLM 喚醒搶走，補償形同虛設 | 設計檢查＋stress 測試統計 | `protect_until`：因補償而上 CPU 的背景任務保證一個 slice（`starve_guard` 計數） |
| 9 | 以每個 token 為樣本的 Mann-Whitney 檢定屬於 pseudo-replication（同一請求的 token 不獨立） | 統計檢查 | 報告以「重複次數」為單位給 95% CI；pooled 檢定標註為描述性 |
| 10 | `n=1` 時 CI 顯示成 `± 0.00`，看起來像零變異 | 看報告 | 改為不顯示 CI |
| 11 | **設計缺陷**：第一版只有一個全域共享 DSQ，LLM 執行緒每次 slice 用完就回到全域佇列，被任意一顆 CPU 撿走。在 VM 中 LLM 每秒遷移約 **530 次**（EEVDF < 1 次），背景負載反而拿到 0.6 顆 CPU | VM 實驗矩陣中 `LLM migrations/s` 欄位 | 拆成 `LLM_DSQ` / `BG_DSQ` 兩個佇列，並在 `ops.dispatch` 讓 slice 用完的 LLM 任務留在原 CPU（4.3 節）|
| 12 | 類別只在喚醒時（`ops.runnable`）重新評估：排程器載入後才被登記的 CPU hog 永遠不睡眠，所以永遠被當成背景任務 | `scripts/selftest.sh`：`llm` 模式下 LLM 分到 0% CPU | 加入 `cls_gen` generation 計數器，在 `ops.enqueue` 也檢查並重新分類 |
| 13 | 誤解 sched_ext 的語意：以為 slice 用完時任務會先重新入列再呼叫 `ops.dispatch`；實際上 `dispatch` 在 `prev` 仍佔有 CPU 時就被呼叫，因此寫在 `ops.enqueue` 的「留在原 CPU」邏輯從未生效（`keep=0`），且每次 slice 到期背景任務都能插隊 | 排程器每秒統計：`prio` 模式背景仍拿到約 20% CPU | 改在 `ops.dispatch` 檢查 `prev`（`prev->scx.flags & SCX_TASK_QUEUED`）並補滿 slice |
| 14 | 修正 #13 時一度讓 `prio` 模式完全跳過逾期檢查 → 背景任務被餓死；連 self-test 的 shell 都無法執行，VM 卡住。即使加回檢查，5 秒的 lag 仍讓 I/O 型背景任務（每讀一個檔都要等 5 秒）幾乎停擺 | self-test 卡死 | 兩種模式都做逾期檢查；`STRICT_LAG` 由 5 s 降為 1 s；載入器把自己放進 LLM 類別 |
| 15 | self-test 本身的量測偏差：(a) stress-ng 會把 worker 改名，所以複製成 `llmhog` 無效；(b) 被餓死的 stress-ng 自己的 `-t` 計時器會延後，在 LLM 結束後單獨跑好幾秒，稀釋比例；(c) 用排程器自己的統計量自己，不夠獨立；(d) stress-ng 在模擬器中啟動很慢，造成 FIFO 看似偏袒 | 逐步除錯 | 改用兩個相同的 bash busy loop（`llmhog`/`bghog`）、同時開始同時結束、從 `/proc/<pid>/stat` 在穩態視窗內獨立量測、測試 shell 只用 builtin |

### 7.2 對提案內容的修正與建議

1. **「GPU 負責大部分推論」的前提**：提案假設 GPU 做主要計算。但在 CPU-only（或 GPU 很小、
   只 offload 部分層）時，CPU 排程是**一階**因素；全部 offload 到 GPU（`-ngl 99`）時，
   CPU 端只剩 tokenization、HTTP、kernel launch，效果預期會小很多。
   → 建議把「CPU-only」與「GPU offload」列為兩個獨立的實驗設定（`--ngl 0` / `--ngl 99`），
   而不是只測 GPU 版本；這也直接回答提案 §5 的「若差異很小，是否因為 GPU bottleneck」。
2. **主要作用機制比提案寫的更具體**：沙盒實測顯示，瓶頸不只是「等待時間與 locality」，
   而是 llama.cpp（ggml）的 **barrier 同步**：每個 token 的計算圖（每層多個運算）之間都要 barrier，
   只要一條執行緒被背景任務搶走，其他執行緒全部空轉等待。因此 EEVDF 在 CPU
   被公平分一半的情況下，吞吐量掉了約 **20 倍**而不是 2 倍（第 8.4 節）。
   → 分析章節應以「straggler / barrier amplification」作為主要假說，並用每執行緒的
   run-queue wait（`wait/slice`）與非自願 context switch 佐證。
3. **baseline 應包含「最簡單的非 sched_ext 解法」**：若只跟預設 EEVDF 比，評審會問
   「直接 nice 不就好了？」→ 新增 `eevdf_nice`（含 autogroup）。還可以再加
   「減少 llama.cpp 執行緒數（`--threads nproc-1`）」作為另一個 baseline。
4. **對照組拆成兩個**：提案中的「Priority/FIFO 對照組」同時混了兩件事。拆成 `scx_fifo`
   （只換框架）與 `scx_prio`（只有優先權）後，才能分別歸因「用 sched_ext」與「政策」的效果；
   `scx_llm` 相對 `scx_prio` 的差異則是補償與 locality 的貢獻。
5. **公平性要一起報告**：優先權排程一定會犧牲背景工作，因此每個 interference cell 都記錄
   `bg_cpu_s`（背景實際拿到的 CPU），結論應同時呈現 LLM 延遲與背景吞吐量的取捨。
6. **統計**：P99 需要足夠樣本。每個 cell 至少 5 次重複、每次 ≥ 20 個請求（single）
   或 ≥ 48 個（multi），ITL 的 P99 才有數千個樣本；以重複次數為單位做 CI。
7. **執行環境**：sched_ext 需要 **原生 Linux 6.12+**。你在 Windows 上開發，**WSL2 的預設核心
   沒有 sched_ext**（需自行編譯 WSL 核心），建議用雙系統或實體 Linux 機器跑正式數據；
   VM 只適合功能測試（虛擬化會改變排程行為，TCG 更是完全不具代表性）。
8. **引用**：§1 提到的 Meta 在 LPC 2025 的數據（約 9% GPU 使用率提升），請在正式報告中
   附上原始演講連結並再次確認數字，本專案沒有獨立驗證這個來源。

---

## 8. 驗證紀錄（依時間順序）

### 8.1 建置

| 項目 | 結果 |
|---|---|
| `make -C scheds VMLINUX_BTF=<6.17 vmlinux>`（bpftool v7.6.0 / libbpf 1.6） | 無警告通過 |
| `scripts/setup_deps.sh --no-pkgs --portable` 以釘選版本從零建置 | 通過（llama.cpp `b11172`） |
| 合成模型 `--tiny` / `--synthetic` → `llama-quantize` → `llama-bench` | 通過；0.5B 版 494.03M 參數、374 MiB |
| `scripts/check_env.sh` 在無 sched_ext 的 host 上 | 正確回報 `[FAIL] no /sys/kernel/sched_ext`（exit 1） |
| `scripts/download_model.sh` 在 HF 被擋時 | 正確失敗並提示 `--synthetic` |

### 8.2 排程器載入與 BPF verifier（VM，Ubuntu 6.17.0-42-generic）

- `scx_llm` 三種模式都能通過 verifier、attach（`/sys/kernel/sched_ext/state = enabled`，
  `root/ops = llm`）並在 SIGINT 後乾淨卸載（`state = disabled`、`EXIT: unregistered from user space`）。
- 先啟動排程器、後啟動的行程能在 200 ms 內被 `-c` 抓到並分類（log：`+ tgid 125 (llama-server)`）。

### 8.3 性質驗證：`scripts/selftest.sh`（VM，4 vCPU，4 LLM hog 對 4 背景 hog）

CPU 分配由 `/proc/<pid>/stat` 在 8 秒穩態視窗中獨立量測：

| 模式 | LLM CPU 比例 | 背景 CPU 比例 | 預期 | 結果 |
|---|---|---|---|---|
| fifo | 49.8% | 50.2% | 不分類別 → 約 50% | PASS |
| prio | 98.7% | 1.3% | 近乎嚴格優先權 | PASS |
| llm | 80.4% | 19.6% | 背景 ≈ slice/(lag+slice) = 20% | PASS |

`llm` 模式的背景比例與 4.2 節推導的理論值（20%）一致，證明等待時間補償的上限是可預測、可調的
（`-l`、`-s`）。這個測試在修正 7.1 #11–#15 之前**全部失敗**過，是抓到排程器真正 bug 的關鍵工具。

### 8.4 host 上的 EEVDF baseline（原生執行、無模擬）

模型：合成 Qwen2.5-0.5B（Q4_K_M），`-t 4 -np 4`，prompt 128 tokens、生成 32 tokens，
背景負載 `stress-ng --cpu 4`（matrixprod）。

`results/host_eevdf_baseline/report.md`（3 次重複，平均 ± 95% CI）：

| | single / eevdf | interference / eevdf | interference / eevdf_nice |
|---|---|---|---|
| 吞吐量 tok/s | 29.1 ± 2.2 | **1.45 ± 1.38** | 21.9 ± 3.4 |
| TTFT p50 ms | 337 ± 4 | 2168 ± 463 | 464 ± 82 |
| ITL p50 ms | 23.5 ± 1.1 | 371 ± 201 | 30.9 ± 3.1 |
| ITL p99 ms | 34.5 ± 18.3 | 2487 ± 1617 | 45.7 ± 12.4 |
| E2E p50 ms | 1081 ± 45 | 16107 ± 2039 | 1444 ± 112 |
| LLM wait/slice µs | 149 | 3867 ± 137 | 882 ± 279 |
| LLM 非自願 cs/s | 224 | 437 | 233 |
| 背景用掉的 CPU 數 | – | 1.99 | 0.31 |

每執行緒（interference / eevdf，3 次加總）：4 條 compute worker 各跑約 215 s、
在 run queue 等約 215 s，**剛好各拿到 50% 的 CPU**，其餘執行緒（HTTP 等）幾乎不用 CPU。

**觀察**：

1. 沒有干擾時：TTFT 約 0.4 s、ITL p50 約 24 ms（≈ 40 tok/s 的單請求 decode）。
2. **背景干擾時，預設 EEVDF 的吞吐量掉了約 20 倍**（29.1 → 1.45 tok/s），ITL p99 到 2.5 秒。
   但 LLM 的 compute worker 仍各拿到 50% 的 CPU：CPU 份額減半，卻換來 20 倍的變慢，
   這就是 **barrier 放大效應**。ggml 每個 token 要經過大量 barrier，任何一條 worker
   被搶走，其他 worker 全部空轉等它。`wait/slice` 從約 0.15 ms 升到約 3.9 ms（≈ EEVDF 的 slice 長度）。
3. 修正 autogroup 前，`nice -10` 幾乎沒有效果；修正後（同時設定 autogroup nice），
   `eevdf_nice` 保住了 75% 的吞吐量，背景仍拿到 0.31 顆 CPU。**這是本研究必須打敗的強 baseline**。
   值得注意的是：只讓出 7.75% 的 CPU（0.31/4），就損失了 25% 的吞吐量，是同一個放大效應
   （VM 中 `scx_llm` 的 20% → 34% 也吻合）。

### 8.5 完整實驗矩陣（VM，TCG 模擬；tiny 模型；1 次重複，只做功能與定性驗證）

`results/vm_smoke/report.md`（修正後）與 `results/vm_smoke_v1_before_fix/report.md`（修正前）。

interference 情境（其餘情境各排程器間差異在雜訊內，即 **sched_ext 本身沒有可見的額外開銷**）：

| | eevdf | eevdf_nice | scx_fifo | scx_prio | scx_llm |
|---|---|---|---|---|---|
| 吞吐量 tok/s | 1.92 | 8.48 | 1.29 | **8.72** | 5.78 |
| ITL p99 ms | 624 | 200 | 868 | **92** | 152 |
| E2E p99 ms | 19868 | 3899 | 26206 | **3784** | 5657 |
| LLM migrations/s | 0.5 | 1.6 | 168 | 132 | 326 |
| 背景用掉的 CPU 數 | 1.95 | 0.10 | 1.98 | 0.04 | 0.79 |
| （無干擾 single 的吞吐量） | 9.0 | 9.0 | 8.6 | 8.7 | 8.8 |

修正 7.1 #11/#13 之前，`scx_prio` 在同一情境只有 5.9 tok/s，LLM 每秒遷移 532 次；
修正後回到與無干擾相同的 8.7 tok/s。

**解讀（定性；正式數據需在原生 6.12+ 機器上重跑）**：

- `scx_fifo`（只換框架、沒有政策）跟 EEVDF 一樣糟，所以改善來自**政策**而不是 sched_ext 本身。
- 類別優先權（`scx_prio`）足以完全隔離干擾，與 `eevdf_nice` 同級、ITL p99 更低。
- `scx_llm` 刻意保證背景約 20% 的 CPU（實測 0.79 / 4 顆）。代價是 LLM 吞吐量掉了 34%，
  比 20% 大，同樣是 barrier 放大效應：背景每在任何一顆 CPU 上跑一個 slice，就同時卡住
  所有 LLM worker。
- **對研究問題的初步回答**：本地 LLM（CPU 推論）對 CPU 排程**高度敏感**，而且主要機制是
  barrier 同步造成的 straggler 放大，而不只是等待時間本身。「公平地」分一點 CPU 給背景
  的代價，遠高於分出去的比例。這直接導出下一步的政策假說（第 10 節的 gang aging）。

---

## 9. 在你的機器上重現

```bash
git clone <this repo> && cd <repo>
scripts/setup_deps.sh                      # 有 NVIDIA GPU 會自動加 CUDA
scripts/check_env.sh                       # 必須全部 [ok]（尤其 sched_ext）
scripts/download_model.sh                  # 或 --synthetic
sudo cpupower frequency-set -g performance # 降低變異（選用）

# 1) 排程器自我測試（約 1 分鐘；三種模式的 CPU 分配性質，應顯示 selftest PASSED）
sudo scripts/selftest.sh

# 2) 正式實驗
sudo .venv/bin/python bench/run_matrix.py \
    --model models/qwen2.5-0.5b-instruct-q4_k_m.gguf \
    --schedulers eevdf eevdf_nice scx_fifo scx_prio scx_llm \
    --scenarios single multi interference interference_multi \
    --reps 5 --out results/cpu_run
# GPU 版本：再加 --ngl 99 --out results/gpu_run
# 編譯型干擾：--bg compile

.venv/bin/python bench/analyze.py results/cpu_run
```

---

## 10. 後續工作

- **Gang aging（最重要的假說）**：目前的補償是「空間分割」，背景偷走個別 CPU 的 slice，
  而每一次都卡住全部 barrier 同步的 LLM worker。改成「時間分割」，讓背景在同一個短時間窗內
  於所有 CPU 上一起執行，LLM 只暫停一次；理論上相同背景份額下，LLM 的損失會從目前的
  約 34% 降到接近背景份額本身（約 20%）。

- 在原生 6.12+ 機器（最好有 GPU）上跑完整矩陣：CPU-only 與 `--ngl 99` 各一組。
- 以 `perf sched timehist` 或 bpftrace 追蹤 ggml worker 在 barrier 的等待時間，直接量化 straggler 效應。
- 調參：`-l`（lag）與 `-s`（slice）的敏感度分析；`--threads` 小於核心數的 baseline。
- 以 `interference_multi` 與 `--rate`（open loop）評估接近實際服務的尾延遲。
- 進階政策：依請求階段（prefill / decode）動態調整、或把 LLM 執行緒 gang-schedule 在同一組 CPU 上。
