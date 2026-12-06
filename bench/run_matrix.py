#!/usr/bin/env python3
"""Run the scheduler x scenario x repetition experiment matrix.

For every cell the script
  1. loads the scheduler under test (nothing for the EEVDF baselines),
  2. starts a fresh llama-server and waits for it to become healthy,
  3. sends warm-up requests,
  4. starts the background load (interference scenarios),
  5. snapshots /proc counters, runs the measured workload, snapshots again,
  6. tears everything down and writes one JSON file per cell.

Scheduler order is shuffled per repetition so that slow drifts (thermal,
page cache, ...) do not bias one scheduler. Must run as root for sched_ext.

Example:
  sudo python3 bench/run_matrix.py --model models/qwen2.5-0.5b-instruct-q4_k_m.gguf \
      --reps 5 --out results/run1
"""
import argparse
import json
import os
import platform
import random
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import llm_client  # noqa: E402
import procstat  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCX_SYSFS = Path("/sys/kernel/sched_ext")

# name -> (kind, args). kind "eevdf" = kernel default scheduler, "scx" = scx_llm.
SCHEDULERS = {
    "eevdf":             ("eevdf", []),
    "eevdf_nice":        ("eevdf", ["nice=-10"]),
    # stronger EEVDF baselines: nice with autogroup off, SCHED_RR, cgroup cpu.weight
    "eevdf_nice_noag":   ("eevdf", ["nice=-10", "autogroup=0"]),
    "eevdf_rt":          ("eevdf", ["rt=50"]),
    "eevdf_cgw":         ("eevdf", ["cgw=10000"]),
    "scx_fifo":          ("scx", ["-m", "fifo"]),
    "scx_prio":          ("scx", ["-m", "prio"]),
    "scx_llm":           ("scx", ["-m", "llm"]),
    "scx_llm_noloc":     ("scx", ["-m", "llm", "-L"]),
    "scx_llm_nopreempt": ("scx", ["-m", "llm", "-P"]),
    "scx_llm_core":      ("scx", ["-m", "llm", "-C"]),
    "scx_llm_sticky":    ("scx", ["-m", "llm", "-S"]),
    "scx_llm_spread":    ("scx", ["-m", "llm", "-R"]),
    # aging trade-off: per-task bg lag vs. gang time-division (-G bg%)
    "scx_llm_lag5":      ("scx", ["-m", "llm", "-l", "5000"]),
    "scx_llm_lag80":     ("scx", ["-m", "llm", "-l", "80000"]),
    "scx_llm_gang10":    ("scx", ["-m", "llm", "-G", "10"]),
    "scx_llm_gang18":    ("scx", ["-m", "llm", "-G", "18"]),
    "scx_llm_gang18_spread": ("scx", ["-m", "llm", "-G", "18", "-R"]),
}

# name -> (concurrency, background load?)
SCENARIOS = {
    "single":             (1, False),
    "multi":              (None, False),   # concurrency from --concurrency
    "interference":       (1, True),
    "interference_multi": (None, True),
}


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def sysfs(name):
    try:
        return (SCX_SYSFS / name).read_text().strip()
    except OSError:
        return None


def wait_for(cond, timeout, what):
    t_end = time.monotonic() + timeout
    while time.monotonic() < t_end:
        if cond():
            return
        time.sleep(0.1)
    raise RuntimeError(f"timeout waiting for {what}")


def stop(proc, sig=signal.SIGTERM, timeout=15, group=False):
    if proc is None or proc.poll() is not None:
        return
    try:
        if group:
            os.killpg(proc.pid, sig)
        else:
            proc.send_signal(sig)
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        if group:
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
        proc.wait()
    except ProcessLookupError:
        pass


def session_cpu_seconds(sid):
    """CPU time (incl. reaped children) of all processes in session @sid."""
    tck = os.sysconf("SC_CLK_TCK")
    total = 0
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            stat = Path(f"/proc/{d}/stat").read_text()
        except OSError:
            continue
        fields = stat[stat.rindex(")") + 2:].split()
        # fields[3] = session, [11..14] = utime stime cutime cstime
        if int(fields[3]) == sid:
            total += sum(int(x) for x in fields[11:15])
    return total / tck


def parse_cpus(spec):
    """CPU set for the whole experiment: "all", "pcores" (one hardware
    thread per performance core; every core on non-hybrid CPUs) or a list
    such as "0-7,16"."""
    if spec == "all":
        return sorted(os.sched_getaffinity(0))
    if spec == "pcores":
        core = Path("/sys/devices/cpu_core/cpus")    # Intel hybrid only
        cpus = parse_cpus(core.read_text().strip() if core.exists() else "all")
        topo = "/sys/devices/system/cpu/cpu{}/topology/thread_siblings_list"
        return [c for c in cpus
                if parse_cpus(Path(topo.format(c)).read_text().strip())[0] == c]
    cpus = set()
    for part in spec.split(","):
        lo, _, hi = part.partition("-")
        cpus.update(range(int(lo), int(hi or lo) + 1))
    return sorted(cpus)


def set_autogroup_nice(pid, nice):
    try:
        Path(f"/proc/{pid}/autogroup").write_text(str(nice))
    except OSError as e:
        if nice:
            log(f"warning: autogroup nice {nice} for pid {pid} failed: {e}")


def sched_opt(sched, key):
    """Value of a "key=N" option of a kernel-scheduler baseline, or None."""
    return next((int(x.split("=")[1]) for x in SCHEDULERS[sched][1]
                 if x.startswith(key + "=")), None)


AUTOGROUP = Path("/proc/sys/kernel/sched_autogroup_enabled")
CGROUP = Path("/sys/fs/cgroup")   # cgroup v2 with the cpu controller enabled


def cg_setup(weight):
    """cpu.weight cgroups for the cgw baseline: LLM side vs background side."""
    for name, w in (("exp_llm", weight), ("exp_bg", 100)):
        (CGROUP / name).mkdir(exist_ok=True)
        (CGROUP / name / "cpu.weight").write_text(str(w))


def cg_join(name, pid=None):
    """Move @pid (default: this process) into cgroup @name ("" = root)."""
    (CGROUP / name / "cgroup.procs").write_text(str(pid or os.getpid()))


def cg_teardown():
    for name in ("exp_llm", "exp_bg"):
        try:
            (CGROUP / name).rmdir()
        except OSError:
            pass


class Experiment:
    def __init__(self, args):
        self.a = args
        self.out = Path(args.out)
        (self.out / "raw").mkdir(parents=True, exist_ok=True)
        (self.out / "logs").mkdir(parents=True, exist_ok=True)
        self.url = f"http://127.0.0.1:{args.port}"
        self.cgw = None         # cpu.weight of the LLM cgroup in the current cell

    # -- scheduler -------------------------------------------------------
    def start_scheduler(self, name, tag):
        kind, sargs = SCHEDULERS[name]
        if kind == "eevdf":
            if SCX_SYSFS.exists() and sysfs("state") != "disabled":
                raise RuntimeError("a sched_ext scheduler is already loaded")
            return None, None
        if sysfs("state") != "disabled":
            raise RuntimeError(f"sched_ext unavailable or busy (state={sysfs('state')})")
        stats = self.out / "logs" / f"{tag}.scx.json"
        # the load generator (this process) is the LLM's "frontend": its
        # token timestamps must not be delayed as background work
        cmd = [self.a.scx_bin, *sargs, "-c", "llama-server", "-p", str(os.getpid()),
               "-o", str(stats), *self.a.scx_args.split()]
        logf = open(self.out / "logs" / f"{tag}.scx.log", "w")
        proc = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT)
        try:
            wait_for(lambda: sysfs("state") == "enabled" and
                     sysfs("root/ops") == "llm", 15, "scx_llm to attach")
        except RuntimeError:
            stop(proc, signal.SIGINT)
            raise
        return proc, stats

    def stop_scheduler(self, proc, stats):
        if proc is None:
            return None
        stop(proc, signal.SIGINT)
        wait_for(lambda: sysfs("state") == "disabled", 15, "scx_llm to detach")
        try:
            return json.loads(stats.read_text())
        except (OSError, ValueError):
            return None

    # -- llama-server ----------------------------------------------------
    def start_server(self, name, tag):
        _, sargs = SCHEDULERS[name]
        cmd = [self.a.llama_server, "-m", self.a.model, "-t", str(self.a.threads),
               "-c", str(self.a.ctx), "-np", str(self.a.parallel),
               "--port", str(self.a.port), "-ngl", str(self.a.ngl)]
        if self.a.poll is not None:
            cmd += ["--poll", str(self.a.poll)]
        for s in sargs:
            if s.startswith("nice="):
                cmd = ["nice", "-n", s.split("=")[1], *cmd]
            if s.startswith("rt="):
                cmd = ["chrt", "-r", s.split("=")[1], *cmd]
        logf = open(self.out / "logs" / f"{tag}.server.log", "w")
        proc = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT)
        for s in sargs:
            if s.startswith("nice="):
                # With autogroup, CPU is first split between sessions and
                # nice only acts inside a session; renice the group as well.
                set_autogroup_nice(proc.pid, int(s.split("=")[1]))

        def healthy():
            if proc.poll() is not None:
                raise RuntimeError(f"llama-server exited, see {logf.name}")
            try:
                with urllib.request.urlopen(self.url + "/health", timeout=1) as r:
                    return r.status == 200
            except OSError:
                return False
        wait_for(healthy, 300, "llama-server")
        return proc

    # -- background load -------------------------------------------------
    def start_bg(self):
        n = self.a.bg_jobs or len(self.a.cpus)
        if self.a.bg == "stress":
            cmd = ["stress-ng", "--cpu", str(n), "--cpu-method", "matrixprod",
                   "--quiet"]
        else:
            cmd = ["bash", str(ROOT / "bench" / "bg_compile.sh"),
                   self.a.llama_src, str(n)]
        def preexec():
            # plain priority whatever the harness runs as; cgw: background cgroup
            os.setpriority(os.PRIO_PROCESS, 0, 0)
            os.sched_setscheduler(0, os.SCHED_OTHER, os.sched_param(0))
            if self.cgw:
                cg_join("exp_bg")
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True,
                                preexec_fn=preexec)
        time.sleep(self.a.bg_warmup)
        return proc

    # -- one cell --------------------------------------------------------
    def run_cell(self, sched, scenario, rep):
        tag = f"{scenario}__{sched}__r{rep}"
        conc, with_bg = SCENARIOS[scenario]
        conc = conc or self.a.concurrency
        n_req = self.a.requests if conc == 1 else self.a.requests_multi
        log(f"cell {tag}: concurrency={conc} requests={n_req} bg={with_bg}")

        scx = stats_file = server = bg = None
        res = {"scheduler": sched, "scenario": scenario, "rep": rep,
               "concurrency": conc, "background": self.a.bg if with_bg else None}
        nice = next((int(x.split("=")[1]) for x in SCHEDULERS[sched][1]
                     if x.startswith("nice=")), 0)
        rt, cgw, ag = (sched_opt(sched, k) for k in ("rt", "cgw", "autogroup"))
        ag_prev = None
        try:
            # same priority for the client as for the server it measures
            os.setpriority(os.PRIO_PROCESS, 0, nice)
            if rt:    # one level above the server: spinning workers must not delay it
                os.sched_setscheduler(0, os.SCHED_RR, os.sched_param(rt + 1))
            self.cgw = cgw
            if cgw:
                cg_setup(cgw)
                cg_join("exp_llm")      # client and, by inheritance, llama-server
            if ag is not None:
                ag_prev = AUTOGROUP.read_text()
                AUTOGROUP.write_text(str(ag))
            scx, stats_file = self.start_scheduler(sched, tag)
            server = self.start_server(sched, tag)
            llm_client.run_load(self.url, self.a.warmup, 1, None,
                                self.a.prompt_tokens, self.a.max_tokens, seed=999)
            if with_bg:
                bg = self.start_bg()
                bg_cpu0 = session_cpu_seconds(bg.pid)
            p0, s0 = procstat.snapshot_process(server.pid), procstat.snapshot_system()
            gpu = procstat.GpuSampler().start()
            place = procstat.PlacementSampler(server.pid).start()
            load = llm_client.run_load(self.url, n_req, conc, self.a.rate,
                                       self.a.prompt_tokens, self.a.max_tokens,
                                       seed=rep)
            p1, s1 = procstat.snapshot_process(server.pid), procstat.snapshot_system()
            res["gpu"] = gpu.stop()
            res["placement"] = place.stop()
            if with_bg:
                res["bg_cpu_s"] = session_cpu_seconds(bg.pid) - bg_cpu0
            res["client"] = load
            res["llm_proc"] = procstat.diff_process(p0, p1)
            res["system"] = procstat.diff_system(s0, s1)
        finally:
            stop(bg, group=True)
            stop(server)
            res["scx"] = self.stop_scheduler(scx, stats_file)
            os.setpriority(os.PRIO_PROCESS, 0, 0)
            set_autogroup_nice(os.getpid(), 0)
            os.sched_setscheduler(0, os.SCHED_OTHER, os.sched_param(0))
            if cgw:
                cg_join("")
            if ag_prev is not None:
                AUTOGROUP.write_text(ag_prev)
        if res["scx"] is None and scx is not None:
            log(f"warning: no scx stats for {tag}")
        (self.out / "raw" / f"{tag}.json").write_text(json.dumps(res))
        s = res["client"]["summary"]
        log(f"  ok={s['ok']}/{s['requests']} tput={s['throughput_tok_s']:.1f} tok/s "
            f"ttft_p99={s['ttft_s']['p99'] * 1e3:.0f}ms "
            f"itl_p99={s['itl_s']['p99'] * 1e3:.1f}ms "
            f"e2e_p99={s['e2e_s']['p99'] * 1e3:.0f}ms"
            + (f" bg_cpu={res['bg_cpu_s']:.1f}s" if "bg_cpu_s" in res else ""))

    def meta(self):
        def cmd_out(cmd, env=None):
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=30,
                                   env=env and {**os.environ, **env})
                return (r.stdout + r.stderr).strip()
            except (OSError, subprocess.TimeoutExpired):
                return None
        cpu_model = next((l.split(":", 1)[1].strip() for l in
                          open("/proc/cpuinfo") if l.startswith("model name")), None)
        return {
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "kernel": platform.release(), "cpu_model": cpu_model,
            "nproc": os.cpu_count(),
            "repo_commit": cmd_out(["git", "-C", str(ROOT), "rev-parse", "HEAD"]),
            "llama_server_version": cmd_out([self.a.llama_server, "--version"]),
            "gpu": cmd_out(["nvidia-smi", "-L"]),
            "sched_autogroup": cmd_out(["cat", "/proc/sys/kernel/sched_autogroup_enabled"]),
            # libgomp picks its barrier spin count per CPU model (1 on hybrid x86),
            # which decides whether llama.cpp workers sleep or spin: record the
            # effective values as llama-server sees them
            "libgomp": cmd_out(["dpkg-query", "-W", "-f=${Version}", "libgomp1"]),
            "omp_env": [l.strip() for l in (cmd_out([self.a.llama_server, "--version"],
                                                    {"OMP_DISPLAY_ENV": "verbose"}) or "").splitlines()
                        if "SPINCOUNT" in l or "WAIT_POLICY" in l],
            "args": vars(self.a),
        }

    def run(self):
        (self.out / "meta.json").write_text(json.dumps(self.meta(), indent=1))
        for rep in range(self.a.reps):
            order = list(self.a.schedulers)
            random.Random(self.a.seed + rep).shuffle(order)
            for sched in order:
                for scenario in self.a.scenarios:
                    self.run_cell(sched, scenario, rep)
                    time.sleep(self.a.cooldown)
        cg_teardown()
        log(f"done; analyse with: python3 bench/analyze.py {self.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", default=f"results/{time.strftime('%Y%m%d-%H%M%S')}")
    ap.add_argument("--schedulers", nargs="+", choices=SCHEDULERS,
                    default=["eevdf", "scx_fifo", "scx_prio", "scx_llm"])
    ap.add_argument("--scenarios", nargs="+", choices=SCENARIOS,
                    default=["single", "multi", "interference"])
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--seed", type=int, default=1)
    # workload
    ap.add_argument("--requests", type=int, default=20,
                    help="measured requests in single-client scenarios")
    ap.add_argument("--requests-multi", type=int, default=48,
                    help="measured requests in multi-client scenarios")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--rate", type=float, default=None,
                    help="use open-loop Poisson arrivals at this rate (req/s)")
    ap.add_argument("--prompt-tokens", type=int, default=128)
    ap.add_argument("--max-tokens", type=int, default=64)
    ap.add_argument("--warmup", type=int, default=2)
    # llama-server
    ap.add_argument("--llama-server",
                    default=str(ROOT / "third_party/llama.cpp/build/bin/llama-server"))
    ap.add_argument("--llama-src", default=str(ROOT / "third_party/llama.cpp"),
                    help="llama.cpp sources, used by the compile background load")
    ap.add_argument("--cpus", default="all",
                    help='CPUs for llama-server, client and background load: '
                         '"all", "pcores" (one thread per P-core) or e.g. "0-7"')
    ap.add_argument("--threads", type=int, default=None, help="default: number of --cpus")
    ap.add_argument("--ctx", type=int, default=4096)
    ap.add_argument("--parallel", type=int, default=4, help="llama-server -np")
    ap.add_argument("--ngl", type=int, default=0, help="layers offloaded to GPU")
    ap.add_argument("--poll", type=int, default=None,
                    help="llama-server --poll 0..100 (default: llama.cpp's 50)")
    ap.add_argument("--omp-spin", type=int, default=None,
                    help="GOMP_SPINCOUNT for llama-server: 1 = workers sleep at "
                         "barriers, 300000 = spin (default: libgomp's choice)")
    ap.add_argument("--port", type=int, default=8080)
    # background load
    ap.add_argument("--bg", choices=["stress", "compile"], default="stress")
    ap.add_argument("--bg-jobs", type=int, default=None, help="default: number of --cpus")
    ap.add_argument("--bg-warmup", type=float, default=2.0)
    # scheduler
    ap.add_argument("--scx-bin", default=str(ROOT / "scheds/build/scx_llm"))
    ap.add_argument("--scx-args", default="", help="extra args for scx_llm")
    ap.add_argument("--cooldown", type=float, default=2.0)
    args = ap.parse_args()
    args.cpus = parse_cpus(args.cpus)
    args.threads = args.threads or len(args.cpus)
    # inherited by llama-server, the background load and the scheduler loader;
    # recorded in meta.json through args
    os.sched_setaffinity(0, args.cpus)
    if args.omp_spin is not None:
        os.environ["GOMP_SPINCOUNT"] = str(args.omp_spin)

    uses_scx = any(SCHEDULERS[s][0] == "scx" for s in args.schedulers)
    if uses_scx and os.geteuid() != 0:
        sys.exit("sched_ext schedulers need root; re-run with sudo")
    if uses_scx and not SCX_SYSFS.exists():
        sys.exit("this kernel has no sched_ext (CONFIG_SCHED_CLASS_EXT); "
                 "see scripts/check_env.sh or vm/run_in_vm.sh")
    Experiment(args).run()


if __name__ == "__main__":
    main()
