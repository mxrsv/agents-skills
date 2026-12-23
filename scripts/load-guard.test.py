#!/usr/bin/python3
"""Tests for load-gate.cjs and load-guard.py with fake test runs; real runs are neither seen nor touched. ~30 s."""
import fcntl, importlib.util, json, os, shutil, signal, subprocess, tempfile, time, unittest
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
FAKE = """const mb=+process.env.MB||0,b=[];for(let i=0;i<mb;i+=50)b.push(require("crypto").randomBytes(5e7));
console.log("BEGIN",Date.now());setTimeout(()=>{console.log("END",Date.now(),b.length)},(+process.env.SECS||1)*1000);"""


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="load-guard-test."))
        self.bin = self.dir + "/node_modules/.bin"
        os.makedirs(self.bin)
        for name in ("vitest", "other"):
            with open(self.bin + "/" + name, "w") as f:
                f.write(FAKE)
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("LOAD_GATE_", "LOAD_GUARD_"))}
        self.env = dict(clean, NODE_OPTIONS="--require " + HERE + "/load-gate.cjs", LOAD_GUARD_HOME=self.dir + "/state",
                        LOAD_GUARD_LOG=self.dir + "/log", LOAD_GUARD_ONLY=self.dir, LOAD_GUARD_AVAILABLE_MB="16000", LOAD_GUARD_INTERVAL="0.5")
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            if p.poll() is None:
                p.kill()
            p.communicate()
        shutil.rmtree(self.dir)

    def start(self, *args, tool="vitest", cmd=None, **env):
        p = subprocess.Popen(cmd or ["node", self.bin + "/" + tool, *args], cwd=self.dir, env=dict(self.env, **env),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.procs.append(p)
        return p

    def finish(self, p):
        o, e = p.communicate(timeout=60)
        t = {l.split()[0]: int(l.split()[1]) for l in o.splitlines() if l[:3] in ("BEG", "END")}
        return p.returncode, t.get("BEGIN"), t.get("END"), e

    def state(self):
        with open(self.dir + "/state/state.json") as f:
            return json.load(f)

    def wait_for(self, true, limit=20):
        until = time.time() + limit
        while not true():
            self.assertLess(time.time(), until, "waited too long")
            time.sleep(0.1)

    def log(self):
        return open(self.dir + "/log").read() if os.path.exists(self.dir + "/log") else ""

    def test_runs_that_fit_start_together(self):
        r = [self.finish(p) for p in [self.start("run", str(i), SECS="4") for i in range(4)]]
        self.assertEqual([x[0] for x in r], [0] * 4)
        self.assertLess(max(x[1] for x in r), min(x[2] for x in r))
        self.assertEqual(self.log(), "")

    def test_heavy_runs_go_one_after_another(self):
        script = self.dir + "/hidden.sh"
        with open(script, "w") as f:
            f.write("node %s/vitest run --config vitest.browser.config.ts c\n" % self.bin)
        ps = [self.start("run", "--config", "vitest.browser.config.ts", x) for x in "ab"] + [self.start(cmd=["bash", script])]
        r = sorted((self.finish(p) for p in ps), key=lambda x: x[1])
        self.assertEqual([x[0] for x in r], [0] * 3)
        for one, two in zip(r, r[1:]):
            self.assertLessEqual(one[2], two[1])

    def test_small_run_passes_a_waiting_heavy_one(self):
        a = self.start("run", "browser", "a", SECS="8")
        time.sleep(1.5)
        b = self.start("run", "browser", "b")
        time.sleep(1.5)
        c = self.start("run", "small")
        ra, rb, rc = self.finish(a), self.finish(b), self.finish(c)
        self.assertLess(rc[1], ra[2])
        self.assertGreaterEqual(rb[1], ra[2])

    def test_a_run_past_its_start_holds_only_what_it_uses(self):
        a = self.start("run", "browser", "a", SECS="9")
        time.sleep(4)
        rb = self.finish(self.start("run", "browser", "b", LOAD_GUARD_RAMP_S="2"))
        self.assertEqual(rb[0], 0)
        self.assertLess(rb[1], self.finish(a)[2])

    def test_low_memory_makes_a_small_run_wait_but_never_the_only_one(self):
        a = self.start("run", "a", SECS="4", LOAD_GUARD_AVAILABLE_MB="500")
        time.sleep(1.5)
        b = self.start("run", "b", LOAD_GUARD_AVAILABLE_MB="500")
        ra, rb = self.finish(a), self.finish(b)
        self.assertEqual((ra[0], rb[0]), (0, 0))
        self.assertGreaterEqual(rb[1], ra[2])

    def test_refusal_says_it_is_not_a_failure(self):
        a = self.start("run", "browser", "a", SECS="7")
        time.sleep(1.5)
        b = self.finish(self.start("run", "browser", "b", LOAD_GATE_WAIT="2"))
        self.assertEqual((b[0], b[1]), (75, None))
        self.assertIn("× LOAD GATE", b[3])
        self.assertIn("not a test failure", b[3])
        self.assertEqual(self.finish(a)[0], 0)
        self.assertEqual(self.state()["waiting"], {})

    def test_stopped_while_waiting_leaves_nothing_behind(self):
        a = self.start("run", "browser", "a", SECS="6")
        time.sleep(1.5)
        b = self.start("run", "browser", "b")
        time.sleep(1.5)
        b.send_signal(signal.SIGTERM)
        self.assertEqual(self.finish(b)[0], -signal.SIGTERM)
        time.sleep(1.5)
        left = subprocess.run(["pgrep", "-f", "load-guard.py admit %d " % b.pid], stdout=subprocess.PIPE).stdout
        self.assertEqual(left, b"")
        self.finish(a)

    def test_learns_the_real_size_and_stops_queueing(self):
        w = self.start(cmd=["/usr/bin/python3", HERE + "/load-guard.py", "watch"])
        self.finish(self.start("run", "browser", "a", SECS="3", MB="400"))
        time.sleep(1.5)
        (size,), = self.state()["sizes"].values()
        self.assertTrue(381 <= size <= 700, size)  # 400 million bytes are 381 MB
        r = [self.finish(p) for p in [self.start("run", "browser", "a", SECS="5", MB="400") for _ in range(2)]]
        self.assertLess(max(x[1] for x in r), min(x[2] for x in r))
        time.sleep(1.5)
        before = self.state()["sizes"]
        with open(self.bin + "/vitest", "a") as f:
            f.write("\nprocess.exit(1)")
        self.finish(self.start("run", "browser", "a"))
        time.sleep(1.5)
        self.assertEqual(self.state()["sizes"], before)  # a run that breaks early does not lower the size
        self.assertIsNone(w.poll())

    def test_watch_stops_the_newest_running_never_a_waiting_one(self):
        self.start(cmd=["/usr/bin/python3", HERE + "/load-guard.py", "watch"], LOAD_GUARD_STOP_MB="900")
        a = self.start("run", "a", SECS="14", MB="600")
        time.sleep(2)
        b = self.start("run", "b", SECS="14", MB="600")
        self.wait_for(lambda: str(b.pid) in self.state()["runs"])  # c is told of less memory, so it must come second
        c = self.start("run", "browser", "c", LOAD_GUARD_AVAILABLE_MB="500")
        self.assertNotEqual(self.finish(b)[0], 0)
        self.assertEqual((self.finish(a)[0], self.finish(c)[0]), (0, 0))
        self.assertEqual(self.log().count("STOPPED"), 1)

    def heavy(self, name, **env):
        return self.start("run", "browser", name, **env)

    def test_waiting_time_does_not_count_as_growing_time(self):
        a = self.heavy("a", SECS="5", LOAD_GUARD_RAMP_S="4")
        time.sleep(1)
        r = sorted((self.finish(p) for p in [a] + [self.heavy(x, SECS="3", LOAD_GUARD_RAMP_S="4") for x in "bc"]), key=lambda x: x[1])
        self.assertLessEqual(r[0][2], r[1][1] + 1200)  # past its start a run holds only what it uses
        self.assertGreater(r[2][1] - r[1][1], 2500)

    def test_a_dead_admit_leaves_no_ghost(self):
        a = self.heavy("a", SECS="8")
        time.sleep(1.5)
        b = self.heavy("b", SECS="8")
        time.sleep(1.5)
        subprocess.run(["pkill", "-KILL", "-f", "load-guard.py admit %d " % b.pid])
        time.sleep(1)
        c = self.finish(self.start("run", "small"))
        self.assertEqual((c[0], self.finish(b)[0], self.finish(a)[0]), (0, 0, 0))
        self.assertEqual(self.state()["waiting"], {})

    def test_a_hung_lock_holder_lets_tests_run_and_stops_still_work(self):
        os.makedirs(self.dir + "/state/passed")
        with open(self.dir + "/state/lock", "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            env = {"LOAD_GUARD_LOCK_S": "1", "SECS": "12", "MB": "600"}
            a = self.start("run", "a", **env)
            time.sleep(2)
            b = self.start("run", "b", **env)
            self.start(cmd=["/usr/bin/python3", HERE + "/load-guard.py", "watch"], LOAD_GUARD_STOP_MB="900", LOAD_GUARD_LOCK_S="1")
            self.assertNotEqual(self.finish(b)[0], 0)
            self.assertEqual(self.finish(a)[0], 0)

    def test_a_run_that_breaks_early_teaches_nothing(self):
        with open(self.bin + "/vitest", "a") as f:
            f.write("\nif(process.env.BREAK)process.exit(1)")
        self.start(cmd=["/usr/bin/python3", HERE + "/load-guard.py", "watch"])
        self.assertEqual(self.finish(self.heavy("a", BREAK="1"))[0], 1)
        time.sleep(1.5)
        self.assertEqual(self.state()["sizes"], {})

    def test_other_time_zone_and_unreaped_runs(self):
        a = self.heavy("a", SECS="5", TZ="Asia/Tokyo")
        time.sleep(1.5)
        b = self.heavy("b", TZ="UTC", LC_ALL="vi_VN.UTF-8")
        ra, rb = self.finish(a), self.finish(b)
        self.assertGreaterEqual(rb[1], ra[2])
        c = self.heavy("c", SECS="0")
        time.sleep(2)  # finished, but nobody has waited for it: a zombie
        self.assertEqual(self.finish(self.heavy("d", LOAD_GATE_WAIT="1"))[0], 0)
        self.finish(c)

    def test_a_new_filter_in_another_worktree_uses_what_the_repo_taught(self):
        os.makedirs(self.dir + "/main/.git/worktrees/w")
        os.makedirs(self.dir + "/w/app")
        with open(self.dir + "/w/.git", "w") as f:
            f.write("gitdir: %s/main/.git/worktrees/w\n" % self.dir)
        os.makedirs(self.dir + "/state/passed")
        with open(self.dir + "/state/state.json", "w") as f:
            json.dump({"sizes": {"%s/main:/app\tvitest\tx.browser.ts\tsrc/%d.test.ts\trun" % (self.dir, i): [400] for i in range(3)}}, f)
        cmd = ["sh", "-c", "cd w/app && exec node %s/vitest run --config x.browser.ts $0" % self.bin]
        r = [self.finish(p) for p in [self.start(cmd=cmd + [x], SECS="4") for x in ("src/a.test.ts", "src/b.test.ts")]]
        self.assertLess(max(x[1] for x in r), min(x[2] for x in r))

    def test_how_a_new_command_is_judged(self):
        spec = importlib.util.spec_from_file_location("load_guard", HERE + "/load-guard.py")
        g = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(g)
        self.assertEqual(g.files_of(["run", "--passWithNoTests", "src/b.test.ts", "src/a", "-t", "x/y.test", "--config", "a/v.config.ts", "^(a|b) c$"]), "src/a,src/b.test.ts")
        sizes = {"r\tvitest\t\t%s\t%s" % k: v for k, v in {("", "run"): [6000], ("a.test.ts", "run"): [500, 400], ("b.test.ts", "run"): [600],
                 ("c.test.ts", "run"): [700], ("d.test.ts", "run"): [300], ("big.test.ts", "run"): [4000]}.items()}
        for files, args, kind, mb in (("a.test.ts", "run", "node", 500), ("big.test.ts", "run|-t|x", "node", 4000), ("new.test.ts", "run", "node", 700),
                                      ("big.test.ts,new.test.ts", "run", "node", 4000), ("", "run|--shuffle", "node", 6000)):
            self.assertEqual(g.expect(sizes, "r\tvitest\t\t%s\t%s" % (files, args), kind), mb, files)
        self.assertEqual(round(g.expect(sizes, "other\tvitest\t\tx.test.ts\trun", "node") * 1.1), 1500)
        self.assertEqual(round(g.expect({}, "r\tvitest\tv.browser.ts\tx.test.ts\trun", "browser") * 1.1), 9000)

    def test_small_runs_beside_one_huge_run_are_spared(self):
        self.start(cmd=["/usr/bin/python3", HERE + "/load-guard.py", "watch"], LOAD_GUARD_STOP_MB="500")
        a = self.start("run", "a", SECS="7", MB="800")
        time.sleep(2)
        self.assertEqual(self.finish(self.start("run", "b", SECS="3"))[0], 0)
        self.assertEqual(self.finish(a)[0], 0)

    def test_what_counts_as_a_run(self):
        a = self.heavy("a", SECS="7")
        time.sleep(1.5)
        passes = [self.start(*x, "browser", SECS="0", LOAD_GATE_WAIT="1") for x in (["run", "--help"], ["list"], ["--watch"], ["--version"])]
        waits = [self.start(*x, "browser", SECS="0", LOAD_GATE_WAIT="1") for x in (["some"], ["--watch=false"], ["--run"])]
        self.assertEqual([self.finish(p)[0] for p in passes], [0] * 4)
        self.assertEqual([self.finish(p)[0] for p in waits], [75] * 3)
        self.finish(a)

    def test_damaged_state_and_missing_gate(self):
        os.makedirs(self.dir + "/state")
        for bad in ("[]", "{", '{"runs": 3}'):
            with open(self.dir + "/state/state.json", "w") as f:
                f.write(bad)
            self.assertEqual(self.finish(self.start("run", bad, SECS="0"))[0], 0)
            self.assertIsInstance(self.state()["runs"], dict)
        self.start(cmd=["/usr/bin/python3", HERE + "/load-guard.py", "watch"])
        time.sleep(1.5)
        with open(self.dir + "/state/gate.cjs") as f:
            stub = f.read()
        self.assertIn(HERE + "/load-gate.cjs", stub)
        with open(self.dir + "/gone.cjs", "w") as f:
            f.write(stub.replace("load-gate.cjs", "not-there.cjs"))
        self.assertEqual(self.finish(self.start("run", NODE_OPTIONS="--require " + self.dir + "/gone.cjs", SECS="0"))[0], 0)

    def test_any_node_command_starts_the_disk_check_at_most_hourly(self):
        root = self.dir + "/root"
        os.makedirs(root)
        os.makedirs(self.dir + "/state")
        with open(root + "/free", "w") as f:
            f.write("30")
        env = dict(LOAD_GUARD_ONLY="", DISK_GUARD_ROOT=root)
        told = lambda: open(root + "/scripts/logs/disk-guard.log").read().count("TOLD OWNER") if os.path.exists(root + "/scripts/logs/disk-guard.log") else 0
        self.assertEqual(self.finish(self.start(cmd=["node", "-e", "0"], **env))[0], 0)
        self.wait_for(lambda: told() == 1)
        shutil.rmtree(root + "/.disk-guard")  # so that a second check would tell again
        self.finish(self.start(cmd=["node", "-e", "0"], **env))
        time.sleep(1.5)
        self.assertEqual(told(), 1)
        os.utime(self.dir + "/state/disk-checked", (time.time() - 3700,) * 2)
        self.finish(self.start(cmd=["node", "-e", "0"], **env))
        self.wait_for(lambda: told() == 2)

    def test_other_node_commands_and_a_broken_guard_pass_straight_through(self):
        self.assertEqual(self.finish(self.start("run", tool="other"))[0], 0)
        self.assertFalse(os.path.exists(self.dir + "/state"))
        with open(self.dir + "/blocked", "w"):
            pass
        code, begun, _, _ = self.finish(self.start("run", LOAD_GUARD_HOME=self.dir + "/blocked/x"))
        self.assertEqual(code, 0)
        self.assertIsNotNone(begun)


if __name__ == "__main__":
    # Each test waits on sleeping processes, so all run at once, each in its own folder.
    suites = [unittest.TestSuite([t]) for t in unittest.defaultTestLoader.loadTestsFromTestCase(Case)]
    with ThreadPoolExecutor(len(suites)) as pool:
        results = list(pool.map(lambda s: unittest.TextTestRunner(verbosity=2).run(s), suites))
    bad = sum(not r.wasSuccessful() for r in results)
    print("%d/%d passed" % (len(results) - bad, len(results)))
    raise SystemExit(bool(bad))
