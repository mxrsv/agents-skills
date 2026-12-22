#!/usr/bin/python3
"""Keep agents' test runs from exhausting this Mac's memory (Linear MXR-228; owner rule, 2026-12-22).

  load-guard.py admit <pid> <tool> <args...>   called by load-gate.cjs before a test run begins. Returns at once
                                               when the run fits; else waits; exit 75 = refused, machine busy
  load-guard.py watch                          background job: learns what each run really uses, lowers its CPU
                                               priority, and stops the newest run when the gate was not enough
  load-guard.py status                         what is running, what is waiting, memory left

A run fits when, with every run of the last two minutes at its full expected size, RESERVE_MB stays free for the owner's apps
and all runs together stay under BUDGET_MB. A run with nothing else running always starts. High CPU never makes
a run wait; it is only logged. Expected size = the largest of its last five runs. A new command is judged by the same
test files run before; else by the other file selections of that repo, tool and config (what three quarters of them
stay under), never by its whole suite, which is far larger; else by a default.
LOAD_GATE_WAIT=<seconds> waits longer than the default 90. Not covered: bun test, cargo, swift, ffmpeg.
"""
import calendar, ctypes, fcntl, json, os, re, signal, subprocess, sys, time

E = os.environ.get
HOME = E("LOAD_GUARD_HOME", os.path.expanduser("~/.load-guard"))
LOG = E("LOAD_GUARD_LOG", os.path.expanduser("~/scripts/logs/load-guard.log"))
ONLY = E("LOAD_GUARD_ONLY", "")  # tests of this script: see only commands containing this
RESERVE_MB = 3072
BUDGET_MB = int(E("LOAD_GUARD_BUDGET_MB", 12288))
STOP_MB = int(E("LOAD_GUARD_STOP_MB", 14336))  # above the budget, so the gate and the stop never fight
DEFAULT_MB = {"browser": 9000, "playwright": 2500, "node": 3000, "node files": 1500}
# Seen 2026-12-22: browser up to 9.1 GB, playwright 2.4, a whole unit suite 6.2; 10 of 11 unit file selections under 1.1
RAMP_S = float(E("LOAD_GUARD_RAMP_S", 120))  # the browser runs of 2026-12-22 were at full size within 100 s
INTERVAL = float(E("LOAD_GUARD_INTERVAL", 3))
# Finds runs that began where the gate is not installed; load-gate.cjs decides about the rest.
RUN = re.compile(r"^(?:\S*/)?node (?:-\S+ )*\S*/(?:vitest(?:\.mjs)?(?: \S+)*? (?:--)?run"
                 r"|(?:playwright|playwright\S*/cli\.js) test|jest(?:\.js)?)(?: |$)(?!.*--(?:help|version|list|listTests|showConfig|init|ui)\b)")
STUB = 'try { require(%s) } catch {}\n' % json.dumps(os.path.join(os.path.dirname(os.path.abspath(__file__)), "load-gate.cjs"))
LOCK_S = float(E("LOAD_GUARD_LOCK_S", 10))
SMALL_MB = 300  # stopping a smaller run frees nothing worth a stopped test
libproc = ctypes.CDLL("/usr/lib/libproc.dylib")


def out(*cmd, timeout=30):
    env = dict(os.environ, TZ="UTC", LC_ALL="C")  # ps prints start times in the caller's zone and language otherwise
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout, env=env).stdout.decode("utf-8", "replace")


def log(text):
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 2000000:
            os.replace(LOG, LOG + ".old")
        with open(LOG, "a") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + text + "\n")
    except OSError:
        pass  # another process rotated it, or the disk is full: never a reason to fail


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
    for line in out("/bin/ps", "-Awwxo", "pid=,ppid=,uid=,nice=,stat=,lstart=,command=").splitlines():
        p = line.split(None, 10)
        if len(p) == 11 and int(p[2]) == os.getuid() and "Z" not in p[4]:  # Z: finished, its parent has not looked yet
            found[int(p[0])] = {"ppid": int(p[1]), "nice": int(p[3]), "start": " ".join(p[5:10]), "cmd": p[10]}
    return found


def tree(procs, root):
    ids = [root]
    for pid in ids:
        ids += [c for c, v in procs.items() if v["ppid"] == pid and c not in ids]
    return ids


class State:
    """state.json under a lock: runs (admitted), waiting, sizes (last five peaks per kind of run), used (folder: when).

    must=False goes on without the lock when its holder hangs, and then saves nothing."""

    def __init__(self, must=True):
        self.must = must

    def __enter__(self):
        os.makedirs(HOME + "/passed", exist_ok=True)
        self.lock, until, self.held = open(HOME + "/lock", "w"), time.time() + LOCK_S, False
        while not self.held:
            try:
                fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.held = True
            except BlockingIOError:
                if time.time() > until:
                    if self.must:
                        raise TimeoutError("another process holds the lock")
                    break
                time.sleep(0.05)
        try:
            with open(HOME + "/state.json") as f:
                self.d = json.load(f)
            assert all(isinstance(self.d.get(k, {}), dict) for k in ("runs", "waiting", "sizes", "used"))
        except FileNotFoundError:
            self.d = {}
        except (OSError, ValueError, AssertionError, AttributeError):
            self.d = {}
            if self.held:
                os.replace(HOME + "/state.json", HOME + "/state.bad")  # disk-guard.py must know that "used" is gone
        for k in ("runs", "waiting", "sizes", "used"):
            self.d.setdefault(k, {})
        self.d["used"] = {k: t for k, t in self.d["used"].items() if time.time() - t < 14 * 86400}
        self.d["sizes"] = {k: v for k, v in self.d["sizes"].items() if k.count("\t") == 4}
        for k, field in (("runs", "admitted"), ("waiting", "admit")):  # skip what an older version of this file wrote
            self.d[k] = {p: v for p, v in self.d[k].items() if isinstance(v, dict) and field in v}
        self.procs = processes()
        live = lambda pid, v: self.procs.get(int(pid), {}).get("start") == v["start"]
        for pid, v in list(self.d["runs"].items()):
            if not live(pid, v):  # finished: remember its size for next time
                sizes, lived = self.d["sizes"].get(v["key"], []), time.time() - v["admitted"]
                passed = os.path.exists(HOME + "/passed/" + pid)
                if v["peak"] and (passed or lived >= 15) or passed and lived < 10:  # over before anyone measured: small
                    self.d["sizes"][v["key"]] = (sizes + [round(v["peak"]) or 500])[-5:]
                if passed and self.held:
                    os.unlink(HOME + "/passed/" + pid)
                del self.d["runs"][pid]
        # A waiting entry counts only while its admit process works on it.
        self.d["waiting"] = {p: v for p, v in self.d["waiting"].items() if live(p, v) and " admit " in self.procs.get(v["admit"], {}).get("cmd", "")}
        return self

    def __exit__(self, *_):
        try:
            if self.held:
                with open(HOME + "/state.new", "w") as f:
                    json.dump(self.d, f)
                os.replace(HOME + "/state.new", HOME + "/state.json")
        except OSError as e:
            log("ERROR cannot save state: %s" % e)
        self.lock.close()

    def need(self, key, kind):
        return max(300, round(expect(self.d["sizes"], key, kind) * 1.1))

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
            begun = known["admitted"] if known else time.time() - age(self.procs[r])  # time spent waiting is no time to grow
            expected = known["need"] if known else DEFAULT_MB[kind_of(self.procs[r]["cmd"])]
            if time.time() - begun > RAMP_S:  # has had time to grow: what it uses now, plus some room
                expected = now * 1.2
            found[r] = {"tree": t, "now": now, "full": max(now, expected), "begun": begun}
        return found


def expect(sizes, key, kind):
    """MB for a command. Keys hold repo, tool, config, files and arguments, split by tabs; no files means a whole suite."""
    if sizes.get(key):
        return max(sizes[key])
    *family, files, _ = key.split("\t")
    known = {}  # files -> largest size seen
    for k, v in sizes.items():
        *f, names, _ = k.split("\t")
        if f == family and v:
            known[names] = max(known.get(names, 0), max(v))
    if files and files in known:
        return known[files]
    default = DEFAULT_MB["node files" if kind == "node" and files else kind] / 1.1
    if not files:
        return max([default, *known.values()])
    parts = max([v for names, v in known.items() if names and set(names.split(",")) <= set(files.split(","))], default=0)
    others = sorted(v for names, v in known.items() if names)
    return max(parts, others[(len(others) * 3 - 1) // 4] if len(others) >= 3 else default)


def files_of(args):
    """The test files or folders a command names."""
    takes_value = ("-t", "--testNamePattern", "-g", "--grep", "--config", "-c", "--root", "-r", "--dir", "--outputFile", "--output")
    return ",".join(sorted(a for before, a in zip([""] + args, args) if before not in takes_value
                           and re.fullmatch(r"[\w@.][\w@./+-]*", a) and re.search(r"/|\.(?:test|spec|browser)\b", a)))


def age(proc):
    return time.time() - calendar.timegm(time.strptime(proc["start"]))


def kind_of(command):
    return "playwright" if "playwright" in command else "browser" if "browser" in command else "node"


def repo_of(folder):
    """Main checkout plus the folder inside it, so that all worktrees of a repo share what was learned."""
    top = folder
    while not os.path.exists(top + "/.git"):
        top = os.path.dirname(top)
        if top == "/":
            return folder
    main = top
    if os.path.isfile(top + "/.git"):
        with open(top + "/.git") as f:
            main = f.read().split("gitdir:")[-1].strip().split("/.git/worktrees/")[0]
    return main + ":" + folder[len(top):]


def fits(need, active, free):
    if not active:
        return True
    growth = sum(a["full"] - a["now"] for a in active.values())
    return free - growth - need >= RESERVE_MB and sum(a["full"] for a in active.values()) + need <= BUDGET_MB


def admit(pid, tool, args):
    kind = kind_of(" ".join([tool, *args]))
    config = next((b if a in ("--config", "-c") else a.split("=", 1)[1] for a, b in zip(args, args[1:] + [""]) if re.match(r"(?:--config|-c)(?:=|$)", a)), "")
    clean = [re.sub(r"\s", " ", f) for f in (repo_of(os.getcwd()), tool, config, files_of(args), "|".join(args))]
    key = "\t".join(f[:600] for f in clean)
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
                s.d["runs"][str(pid)] = {"start": me["start"], "key": key, "need": need, "peak": 0, "admitted": time.time()}
                if os.path.exists(HOME + "/passed/" + str(pid)):  # left by an old process with this number
                    os.unlink(HOME + "/passed/" + str(pid))
                s.d["used"][os.getcwd()] = time.time()  # disk-guard.py reads this
                if told:
                    log("GO pid %d after %ds, expects %d MB" % (pid, time.time() - begun, need))
                    say("[load-gate] memory is free again, starting.")
                return 0
            waited = time.time() - begun
            if waited >= limit:
                s.d["waiting"].pop(str(pid), None)
                log("REFUSED pid %d after %ds, expects %d MB, %d MB available: %s" % (pid, waited, need, free, key.replace("\t", " ")[:200]))
                say("× LOAD GATE: this test run did NOT start. The Mac has no memory left for it (waited %ds). This is not a test "
                    "failure and not a pass. Run it again later, one run at a time, or let it queue in the background: "
                    "LOAD_GATE_WAIT=1500 <the same command>" % waited)
                return 75
            s.d["waiting"][str(pid)] = {"start": me["start"], "since": begun, "need": need, "admit": os.getpid()}
        if not told:
            told = True
            log("WAIT pid %d, expects %d MB, %d MB available, %d runs active: %s" % (pid, need, free, len(active), key.replace("\t", " ")[:200]))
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
    fields = out("/usr/sbin/lsof", "-a", "-p", str(pid), "-d", "1", "-Ftn", timeout=3).splitlines()
    return next((f[1:] for f in fields if f[0] == "n"), None) if "tREG" in fields else None


def stop(root, run, procs, total):
    try:
        path = output_file(root)
    except (OSError, subprocess.TimeoutExpired):
        path = None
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
    keep_stub()
    with State(must=False) as s:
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
    order = sorted(active, key=lambda r: (active[r]["begun"], r), reverse=True)
    oldest = active[order[-1]]["now"] if order else 0
    limit = STOP_MB if oldest <= STOP_MB else oldest + 1024  # over it alone: little runs beside it are not the problem
    for root in [r for r in order[:-1] if active[r]["now"] >= SMALL_MB]:  # newest first, never the oldest
        if left <= limit:
            break
        stop(root, active[root], procs, total)
        left -= active[root]["now"]


def keep_stub():
    path = HOME + "/gate.cjs"
    try:
        with open(path) as f:
            if f.read() == STUB:
                return
    except OSError:
        pass
    with open(path + ".new", "w") as f:
        f.write(STUB)
    os.replace(path + ".new", path)


def watch():
    os.makedirs(HOME, exist_ok=True)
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
