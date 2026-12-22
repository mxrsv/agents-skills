#!/usr/bin/python3
"""Keep agents' test runs from exhausting this Mac's memory (Linear MXR-228; owner rule, 2026-12-22).

  load-guard.py admit <pid> <tool> <args...>   called by load-gate.cjs before a test run begins. Returns at once
                                               when the run fits; else waits; exit 75 = refused, machine busy
  load-guard.py watch                          background job: learns what each run really uses, lowers its CPU
                                               priority, and stops the newest run when the gate was not enough
  load-guard.py status                         what is running, what is waiting, memory left

A run fits when, with every run of the last two minutes at its full expected size, RESERVE_MB stays free for the owner's apps
and all runs together stay under BUDGET_MB. A run with nothing else running always starts. High CPU never makes
a run wait; it is only logged. Expected size = the largest of its last five runs, or a default the first time.
LOAD_GATE_WAIT=<seconds> waits longer than the default 90. Not covered: bun test, cargo, swift, ffmpeg.
"""
import ctypes, fcntl, json, os, re, signal, subprocess, sys, time

E = os.environ.get
HOME = E("LOAD_GUARD_HOME", os.path.expanduser("~/.load-guard"))
LOG = E("LOAD_GUARD_LOG", os.path.expanduser("~/scripts/logs/load-guard.log"))
ONLY = E("LOAD_GUARD_ONLY", "")  # tests of this script: see only commands containing this
RESERVE_MB = 3072
BUDGET_MB = int(E("LOAD_GUARD_BUDGET_MB", 12288))
STOP_MB = int(E("LOAD_GUARD_STOP_MB", 14336))  # above the budget, so the gate and the stop never fight
DEFAULT_MB = {"browser": 7000, "node": 3000}  # largest seen 2026-12-22: 6.8 GB browser, 3.2 GB one unit file
RAMP_S = float(E("LOAD_GUARD_RAMP_S", 120))  # the browser runs of 2026-12-22 were at full size within 100 s
INTERVAL = float(E("LOAD_GUARD_INTERVAL", 3))
RUN = re.compile(r"^(?:\S*/)?node (?:-\S+ )*\S*/(?:vitest(?:\.mjs)?(?: \S+)*? (?:--)?run"
                 r"|playwright(?:/cli\.js)? test|jest(?:\.js)?)(?: |$)")
libproc = ctypes.CDLL("/usr/lib/libproc.dylib")


def out(*cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30).stdout.decode("utf-8", "replace")


def log(text):
    if os.path.exists(LOG) and os.path.getsize(LOG) > 2000000:
        os.replace(LOG, LOG + ".old")
    with open(LOG, "a") as f:
        f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + text + "\n")


def footprint(pid):
    """Memory in MB as Activity Monitor counts it, so also what is compressed or swapped out (RSS is not)."""
    buf = ctypes.create_string_buffer(512)
    return int.from_bytes(buf.raw[72:80], "little") / 1048576 if libproc.proc_pid_rusage(pid, 0, buf) == 0 else 0


def available():
    if E("LOAD_GUARD_AVAILABLE_MB"):
        return int(E("LOAD_GUARD_AVAILABLE_MB"))
    text = out("/usr/bin/vm_stat")
    page = int(re.search(r"page size of (\d+)", text)[1]) / 1048576
    n = lambda name: int(re.search(re.escape(name) + r":\s+(\d+)", text)[1]) * page
    total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1048576
    return total - (n("Anonymous pages") - n("Pages purgeable") + n("Pages wired down") + n("Pages occupied by compressor"))


def processes():
    found = {}
    for line in out("/bin/ps", "-Awwxo", "pid=,ppid=,uid=,nice=,lstart=,command=").splitlines():
        p = line.split(None, 9)
        if len(p) == 10 and int(p[2]) == os.getuid():
            found[int(p[0])] = {"ppid": int(p[1]), "nice": int(p[3]), "start": " ".join(p[4:9]), "cmd": p[9]}
    return found


def tree(procs, root):
    ids = [root]
    for pid in ids:
        ids += [c for c, v in procs.items() if v["ppid"] == pid and c not in ids]
    return ids


class State:
    """state.json under a lock: runs (admitted), waiting, sizes (last five peaks per kind of run)."""

    def __enter__(self):
        os.makedirs(HOME, exist_ok=True)
        self.lock = open(HOME + "/lock", "w")
        fcntl.flock(self.lock, fcntl.LOCK_EX)
        try:
            with open(HOME + "/state.json") as f:
                self.d = json.load(f)
        except (OSError, ValueError):
            self.d = {}
        for k in ("runs", "waiting", "sizes"):
            self.d.setdefault(k, {})
        self.procs = processes()
        live = lambda pid, v: self.procs.get(int(pid), {}).get("start") == v["start"]
        for pid, v in list(self.d["runs"].items()):
            if not live(pid, v):  # finished: remember its size for next time
                sizes, peak = self.d["sizes"].get(v["key"], []), round(v["peak"]) or 500
                if not (age(v) < 15 and sizes and peak < max(sizes)):  # broke early: says nothing about its full size
                    self.d["sizes"][v["key"]] = (sizes + [peak])[-5:]
                del self.d["runs"][pid]
        self.d["waiting"] = {p: v for p, v in self.d["waiting"].items() if live(p, v)}
        return self

    def __exit__(self, *_):
        with open(HOME + "/state.new", "w") as f:
            json.dump(self.d, f)
        os.replace(HOME + "/state.new", HOME + "/state.json")
        self.lock.close()

    def need(self, key, kind):
        sizes = self.d["sizes"].get(key)
        return max(300, round(max(sizes) * 1.1)) if sizes else DEFAULT_MB[kind]

    def active(self):
        """Every test run that has begun, also one started where the gate is not installed: pid -> size now, full size."""
        roots = {p for p, v in self.procs.items() if RUN.match(v["cmd"]) and ONLY in v["cmd"] and str(p) not in self.d["waiting"]}
        trees = {r: tree(self.procs, r) for r in roots | {int(p) for p in self.d["runs"]}}
        nested = {p for r, t in trees.items() for p in t[1:]}
        found = {}
        for r, t in trees.items():
            known = self.d["runs"].get(str(r))
            if r in nested or (not known and age(self.procs[r]) < 3):  # so young that it is still reaching the gate
                continue
            now = sum(footprint(p) for p in t)
            kind = "browser" if "browser" in self.procs[r]["cmd"] or "playwright" in self.procs[r]["cmd"] else "node"
            expected = known["need"] if known else DEFAULT_MB[kind]
            if age(self.procs[r]) > RAMP_S:  # has had time to grow: what it uses now, plus some room
                expected = now * 1.2
            found[r] = {"tree": t, "now": now, "full": max(now, expected)}
        return found


def age(proc):
    return time.time() - time.mktime(time.strptime(proc["start"]))


def fits(need, active, free):
    if not active:
        return True
    growth = sum(a["full"] - a["now"] for a in active.values())
    return free - growth - need >= RESERVE_MB and sum(a["full"] for a in active.values()) + need <= BUDGET_MB


def admit(pid, tool, args):
    kind = "browser" if "playwright" in tool or any("browser" in a for a in args) else "node"
    key = "|".join(["/".join(os.getcwd().split("/")[-2:]), tool, *args])[:600]
    limit, begun, told = float(E("LOAD_GATE_WAIT", 90)), time.time(), False
    say = lambda text: (sys.stderr.write(text + "\n"), sys.stderr.flush())
    while os.getppid() == pid:  # the test process was stopped while it waited: leave too
        with State() as s:
            me = s.procs.get(pid)
            if not me:
                return 0
            need, active, free = s.need(key, kind), s.active(), available()
            active.pop(pid, None)
            older = [w for p, w in s.d["waiting"].items() if int(p) != pid and w["since"] < begun]
            if fits(need, active, free) and not any(fits(w["need"], active, free) for w in older):
                s.d["waiting"].pop(str(pid), None)
                s.d["runs"][str(pid)] = {"start": me["start"], "key": key, "need": need, "peak": 0}
                if told:
                    log("GO pid %d after %ds, expects %d MB" % (pid, time.time() - begun, need))
                    say("[load-gate] memory is free again, starting.")
                return 0
            waited = time.time() - begun
            if waited >= limit:
                s.d["waiting"].pop(str(pid), None)
                log("REFUSED pid %d after %ds, expects %d MB, %d MB available: %s" % (pid, waited, need, free, key[:200]))
                say("× LOAD GATE: this test run did NOT start. The Mac has no memory left for it (waited %ds). This is not a test "
                    "failure and not a pass. Run it again later, one run at a time, or let it queue in the background: "
                    "LOAD_GATE_WAIT=1500 <the same command>" % waited)
                return 75
            s.d["waiting"][str(pid)] = {"start": me["start"], "since": begun, "need": need}
        if not told:
            told = True
            log("WAIT pid %d, expects %d MB, %d MB available, %d runs active: %s" % (pid, need, free, len(active), key[:200]))
            say("[load-gate] waiting: %d test run(s) are using the memory this one needs. It starts by itself." % len(active))
        time.sleep(0.5)
    return 0


def look_at_disk():
    """Agents fill the disk while they work, and unlike a launchd job they may read ~/Documents: check it from here."""
    stamp = HOME + "/disk-checked"
    if ONLY or (os.path.exists(stamp) and time.time() - os.path.getmtime(stamp) < 3600):
        return
    open(stamp, "w").close()
    subprocess.Popen(["/usr/bin/nice", "-n", "15", "/usr/bin/python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "disk-guard.py"), "check"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def output_file(pid):
    fields = out("/usr/sbin/lsof", "-a", "-p", str(pid), "-d", "1", "-Ftn").splitlines()
    return next((f[1:] for f in fields if f[0] == "n"), None) if "tREG" in fields else None


def stop(root, run, procs, total):
    path = output_file(root)
    for sig in (signal.SIGTERM, signal.SIGKILL):
        now = processes()
        for pid in run["tree"]:
            if pid in procs and now.get(pid, {}).get("start") == procs[pid]["start"]:
                try:
                    os.kill(pid, sig)
                except ProcessLookupError:
                    pass
        time.sleep(2)
    log("STOPPED pid %d (%d MB; all test runs %d MB, limit %d MB): %s" % (root, run["now"], total, STOP_MB, procs[root]["cmd"][:300]))
    if path:  # tell the agent that reads this output
        with open(path, "a") as f:
            f.write("\n× LOAD GUARD stopped this test run: the Mac was running out of memory. This is NOT a test failure. "
                    "Do not start runs in parallel; rerun one at a time. Log: %s\n" % LOG)
    if not ONLY:
        subprocess.run(["/usr/bin/osascript", "-e", 'display notification "Da tat 1 luot test vi may sap het RAM" with title "Load Guard"'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)


def check(said):
    with State() as s:
        active, procs = s.active(), s.procs
        for r, a in active.items():
            if str(r) in s.d["runs"]:
                s.d["runs"][str(r)]["peak"] = max(s.d["runs"][str(r)]["peak"], a["now"])
    video = [p for p, v in procs.items() if not ONLY and re.match(r"(?:\S*/)?ffmpeg ", v["cmd"])]
    for pid in [p for a in active.values() for p in a["tree"]] + video:
        if pid in procs and procs[pid]["nice"] < 10:
            try:
                os.setpriority(os.PRIO_PROCESS, pid, 10)
            except OSError:
                pass
    load = os.getloadavg()[0]
    if active and load > 2 * os.cpu_count() and time.time() - said.get("cpu", 0) > 300:
        said["cpu"] = time.time()
        log("CPU load %.0f on %d cores with %d test runs, %d MB available" % (load, os.cpu_count(), len(active), available()))
    total = left = sum(a["now"] for a in active.values())
    for root in sorted(active, key=lambda r: (age(procs[r]), -r))[:-1]:  # newest first, never the oldest
        if left <= STOP_MB:
            break
        stop(root, active[root], procs, total)
        left -= active[root]["now"]


def watch():
    log("started: budget %d MB, stop at %d MB, every %gs" % (BUDGET_MB, STOP_MB, INTERVAL))
    said = {}
    while True:
        try:
            check(said)
        except Exception as e:
            log("ERROR %s: %s" % (type(e).__name__, e))
        time.sleep(INTERVAL)


def status():
    with State() as s:
        print("available %d MB, kept for apps %d MB, budget %d MB" % (available(), RESERVE_MB, BUDGET_MB))
        for r, a in s.active().items():
            print("running %d: %d MB now, %d MB expected: %s" % (r, a["now"], a["full"], s.procs[r]["cmd"][:140]))
        for p, w in s.d["waiting"].items():
            print("waiting %s: %ds, %d MB expected" % (p, time.time() - w["since"], w["need"]))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "admit":
        code = admit(int(sys.argv[2]), sys.argv[3], sys.argv[4:])
        try:
            look_at_disk()
        except OSError:
            pass
        sys.exit(code)
    if what not in ("watch", "status"):
        sys.exit(__doc__)
    {"watch": watch, "status": status}[what]()
