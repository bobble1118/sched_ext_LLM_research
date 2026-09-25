# Workload-Aware CPU Scheduling for Local LLM Inference Using sched_ext

這個專案把 `prrposal.pdf` 的研究提案實作成可以在 Linux 上實際量測的實驗平台：

- **`scheds/`**：`scx_llm`，一個以 BPF 撰寫、用 sched_ext 在執行期載入的 CPU 排程器
  （任務分類 + 優先權 + 等待時間補償 + soft affinity + work-conserving），
  內含兩個對照組模式（`fifo`、`prio`）。
- **`bench/`**：LLM 工作負載產生器（TTFT / ITL / 吞吐量 / P50-P95-P99）、
  排程器端指標（context switch、migration、run-queue 等待時間、CPU/GPU 使用率）、
  背景干擾負載、實驗矩陣執行器與統計分析。
- **`scripts/`**：相依套件安裝、環境檢查、模型下載（或離線產生同形狀的合成模型）。
- **`vm/`**：在核心沒有 sched_ext 的機器上，用 QEMU 開一個有 sched_ext 的核心來跑實驗。

完整的開發過程、設計決策、驗證結果與修正紀錄請看 **[procedure.md](procedure.md)**。

## 需求

- Linux **6.12 以上**且 `CONFIG_SCHED_CLASS_EXT=y`（Ubuntu 24.04 HWE 6.14+/6.17、
  Ubuntu 25.04+、Fedora 41+、Arch、CachyOS 等）。**WSL2 的預設核心沒有 sched_ext。**
- root 權限（載入排程器）。
- clang、libelf、zlib、cmake、python3、stress-ng（`scripts/setup_deps.sh` 會安裝）。
- GPU 可有可無；有 NVIDIA GPU 時可用 `--ngl 99` 把模型放到 GPU 上。

## 快速開始

```bash
scripts/setup_deps.sh            # 套件、bpftool/libbpf、llama.cpp、.venv、scx_llm
scripts/check_env.sh             # 確認 sched_ext / BTF / 工具
scripts/download_model.sh        # Qwen2.5-0.5B-Instruct Q4_K_M
#   無法連到 Hugging Face 時：scripts/download_model.sh --synthetic

# 排程器自我測試（約 1 分鐘）：驗證 fifo/prio/llm 三種模式的 CPU 分配性質
sudo scripts/selftest.sh

# 手動試用排程器
sudo scheds/build/scx_llm -m llm -c llama-server     # Ctrl-C 卸載
cat /sys/kernel/sched_ext/state /sys/kernel/sched_ext/root/ops

# 完整實驗矩陣（預設 eevdf / scx_fifo / scx_prio / scx_llm × single / multi / interference × 5 次）
sudo .venv/bin/python bench/run_matrix.py \
     --model models/qwen2.5-0.5b-instruct-q4_k_m.gguf --out results/run1
.venv/bin/python bench/analyze.py results/run1       # -> results/run1/report.md
```

核心沒有 sched_ext 時（功能測試用，模擬器下數字不具代表性）：

```bash
scripts/setup_deps.sh --portable
sudo vm/run_in_vm.sh 'python3 bench/run_matrix.py --model models/synthetic-tiny-q4_k_m.gguf --out results/vm'
```

## scx_llm 選項

```
-m llm|prio|fifo  政策（llm = 完整政策；prio、fifo = 對照組）
-p PID / -t TID / -c COMM / -g CGROUP   指定 LLM 任務（可重複）
-s US  time slice（預設 5000）   -l US  背景任務等待補償 lag（預設 20000）
-L 不搶回 prev CPU   -P 不搶占背景任務   -o FILE 結束時輸出 JSON 統計
```

## 目錄

```
scheds/      scx_llm.bpf.c  scx_llm.c  scx_llm.h  Makefile
bench/       llm_client.py  procstat.py  run_matrix.py  analyze.py  bg_compile.sh
scripts/     setup_deps.sh  check_env.sh  download_model.sh  make_synthetic_model.py  selftest.sh
vm/          run_in_vm.sh
third_party/scx/include   來自 Linux v6.17 tools/sched_ext/include（GPL-2.0）
results/     實驗結果（raw/ 與 logs/ 不進 git）
```
