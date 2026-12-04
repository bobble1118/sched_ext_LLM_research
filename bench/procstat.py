"""Scheduler-side metrics from /proc, identical for EEVDF and sched_ext.

Per thread of the LLM process:
  /proc/<pid>/task/<tid>/schedstat  run time, run-queue wait time, timeslices
  /proc/<pid>/task/<tid>/status     voluntary / involuntary context switches
  /proc/<pid>/task/<tid>/sched      se.nr_migrations
System-wide:
  /proc/stat                        CPU time split, total context switches
GPU (optional): nvidia-smi utilisation samples.

All counters are maintained by the scheduler core, not by the scheduling
class, so they are comparable across the default scheduler and scx_llm.
"""
import os
import shutil
import subprocess
import threading
import time


def _read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return None


def _thread_stats(pid, tid):
    base = f"/proc/{pid}/task/{tid}"
    schedstat = _read(f"{base}/schedstat")
    status = _read(f"{base}/status")
    if schedstat is None or status is None:
        return None
    run_ns, wait_ns, slices = (int(x) for x in schedstat.split()[:3])
    st = {"run_ns": run_ns, "wait_ns": wait_ns, "timeslices": slices,
          "vol_cs": 0, "invol_cs": 0, "migrations": 0}
    for line in status.splitlines():
        if line.startswith("voluntary_ctxt_switches"):
            st["vol_cs"] = int(line.split()[1])
        elif line.startswith("nonvoluntary_ctxt_switches"):
            st["invol_cs"] = int(line.split()[1])
    sched = _read(f"{base}/sched")
    if sched:
        for line in sched.splitlines():
            if line.startswith("se.nr_migrations"):
                st["migrations"] = int(line.split(":")[1])
    comm = _read(f"{base}/comm")
    st["comm"] = comm.strip() if comm else "?"
    return st


def snapshot_process(pid):
    """Per-thread counters of process @pid: {tid: {...}}."""
    threads = {}
    try:
        tids = os.listdir(f"/proc/{pid}/task")
    except OSError:
        return threads
    for tid in tids:
        st = _thread_stats(pid, tid)
        if st:
            threads[int(tid)] = st
    return threads


COUNTERS = ("run_ns", "wait_ns", "timeslices", "vol_cs", "invol_cs", "migrations")


def diff_process(before, after):
    """Per-thread and total deltas. Threads that appear only in @after count
    from zero; threads that exited during the window are lost."""
    per_thread = {}
    total = dict.fromkeys(COUNTERS, 0)
    for tid, a in after.items():
        b = before.get(tid, dict.fromkeys(COUNTERS, 0))
        d = {k: a[k] - b[k] for k in COUNTERS}
        d["comm"] = a["comm"]
        per_thread[tid] = d
        for k in COUNTERS:
            total[k] += d[k]
    total["avg_wait_per_slice_ns"] = (total["wait_ns"] / total["timeslices"]
                                      if total["timeslices"] else 0.0)
    return {"total": total, "threads": per_thread}


def snapshot_system():
    cpu, ctxt = None, None
    for line in (_read("/proc/stat") or "").splitlines():
        if line.startswith("cpu "):
            cpu = [int(x) for x in line.split()[1:]]
        elif line.startswith("ctxt"):
            ctxt = int(line.split()[1])
    return {"cpu": cpu, "ctxt": ctxt, "t": time.monotonic()}


def diff_system(before, after):
    d = [a - b for a, b in zip(after["cpu"], before["cpu"])]
    total = sum(d) or 1
    # user nice system idle iowait irq softirq steal ...
    idle = d[3] + d[4]
    return {
        "cpu_util_pct": 100.0 * (total - idle) / total,
        "cpu_user_pct": 100.0 * (d[0] + d[1]) / total,
        "cpu_system_pct": 100.0 * (d[2] + d[5] + d[6]) / total,
        "ctx_switches": after["ctxt"] - before["ctxt"],
        "ctx_switches_per_s": (after["ctxt"] - before["ctxt"])
        / max(after["t"] - before["t"], 1e-9),
    }


class PlacementSampler:
    """How often two runnable threads of @pid share one CPU or one core.

    Every @interval_ms, the CPU of each runnable (state R: running or queued)
    thread is mapped to its core; stacked = runnable threads - distinct cores,
    which mixes two things: cpu_stacked = threads - distinct CPUs (queued
    behind each other on one CPU) and smt_shared = distinct CPUs - distinct
    cores (on SMT siblings of one core).
    """

    def __init__(self, pid, interval_ms=20):
        self.pid, self.interval = pid, interval_ms / 1000
        self.samples = []
        self.stop_ev = threading.Event()
        self.core = {}
        for d in os.listdir("/sys/devices/system/cpu"):
            topo = f"/sys/devices/system/cpu/{d}/topology/"
            if d[3:].isdigit() and os.path.exists(topo):
                self.core[int(d[3:])] = (_read(topo + "physical_package_id").strip(),
                                         _read(topo + "core_id").strip())
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()
        return self

    def _run(self):
        while not self.stop_ev.wait(self.interval):
            cpus = []
            for tid in os.listdir(f"/proc/{self.pid}/task"):
                st = _read(f"/proc/{self.pid}/task/{tid}/stat")
                if st:
                    f = st[st.rindex(")") + 2:].split()
                    if f[0] == "R":
                        cpus.append(int(f[36]))      # field 39: processor
            self.samples.append((len(cpus), len(set(cpus)), len({self.core.get(c) for c in cpus})))

    def stop(self):
        self.stop_ev.set()
        self.thread.join(timeout=2)
        if not self.samples:
            return None
        n = len(self.samples)
        return {"running_mean": sum(r for r, _, _ in self.samples) / n,
                "stacked_mean": sum(r - c for r, _, c in self.samples) / n,
                "cpu_stacked_mean": sum(r - u for r, u, _ in self.samples) / n,
                "smt_shared_mean": sum(u - c for _, u, c in self.samples) / n,
                "samples": n}


class GpuSampler:
    """Samples GPU utilisation with nvidia-smi if it is available."""

    def __init__(self, interval_ms=200):
        self.interval_ms = interval_ms
        self.samples = []
        self.proc = None
        self.thread = None

    def start(self):
        if not shutil.which("nvidia-smi"):
            return self
        self.proc = subprocess.Popen(
            ["nvidia-smi", "--query-gpu=utilization.gpu",
             "--format=csv,noheader,nounits", f"-lms={self.interval_ms}"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()
        return self

    def _reader(self):
        for line in self.proc.stdout:
            try:
                self.samples.append(float(line.split(",")[0]))
            except ValueError:
                pass

    def stop(self):
        if self.proc:
            self.proc.terminate()
            self.proc.wait()
            self.thread.join(timeout=2)
        if not self.samples:
            return None
        return {"gpu_util_mean_pct": sum(self.samples) / len(self.samples),
                "gpu_util_samples": len(self.samples)}
