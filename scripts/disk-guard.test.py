#!/usr/bin/python3
"""Tests for disk-guard.py on throwaway repos; DISK_GUARD_ROOT keeps it away from the real home folder.

Every test holds an idle worktree "control" that must be cleaned, so a guard that does nothing cannot pass."""
import importlib.util, json, os, re, shutil, signal, subprocess, tempfile, threading, time, unittest
from concurrent.futures import ThreadPoolExecutor

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "disk-guard.py")
LOADING = threading.Lock()
OLD = time.time() - 10 * 86400
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "DISK_GUARD_"))}


class Case(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="disk-guard-test."))
        self.repo = self.root + "/Projects/app"
        os.makedirs(self.repo)
        self.git("init", "-q", "-b", "main")
        self.write(self.repo + "/.gitignore", "node_modules\ntarget\n.build\nouter\ninner\nclone\n")
        for f in ("package.json", "Cargo.toml", "Package.swift", "src/a.js"):
            self.write(self.repo + "/" + f, "{}")
        self.commit(self.repo)
        self.modules(self.repo)
        self.control = self.tree("control")
        self.write(self.root + "/free", "30")  # not what the real disk has at the moment

    def tearDown(self):
        subprocess.run(["chmod", "-R", "u+rwx", self.root])
        shutil.rmtree(self.root)

    def git(self, *a, cwd=None):
        subprocess.run(["git", "-C", cwd or self.repo, *a], check=True, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def commit(self, path):
        self.git("add", "-A", cwd=path)
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x", cwd=path)

    def write(self, path, text="x"):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def modules(self, path):
        self.write(path + "/node_modules/.bin/tool")
        self.write(path + "/node_modules/m/lib/i.js")

    def tree(self, name, where=None):
        path = (where or self.root + "/.t3/worktrees") + "/" + name
        self.git("worktree", "add", "-q", "-b", re.sub(r"\W", "", name), path)
        self.modules(path)
        return path

    def age(self):
        for p, ds, fs in os.walk(self.root):
            for n in ds + fs + ["."]:
                os.utime(os.path.join(p, n), (OLD, OLD), follow_symlinks=False)

    def guard(self, *a, code=0, **env):
        r = subprocess.run(["/usr/bin/python3", GUARD, *a], env=dict(ENV, DISK_GUARD_ROOT=self.root, **env), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode != 0, code != 0, r.stderr)
        return (r.stdout + r.stderr).decode()

    def has(self, *p):
        return os.path.exists(os.path.join(*p))

    def cleans_only_control(self, *kept, **env):
        self.guard("clean", "--all", "--owner-said-yes", **env)
        self.assertFalse(self.has(self.control, "node_modules"), "control was not cleaned")
        for k in kept:
            self.assertTrue(self.has(k), k)

    def module(self):
        with LOADING:
            os.environ["DISK_GUARD_ROOT"] = self.root
            spec = importlib.util.spec_from_file_location("guard" + str(id(self)), GUARD)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
        assert m.USER == self.root and m.TEST, "would act on the real home folder"
        return m

    def test_removes_only_build_output(self):
        t = self.control
        self.write(t + "/src/unsaved.js")
        self.write(t + "/target/debug/x")
        self.write(t + "/target/CACHEDIR.TAG")
        self.write(t + "/.build/build.db")
        self.write(t + "/.build/checkouts/Dep/.git/HEAD")
        os.makedirs(t + "/node_modules/ro")
        self.write(t + "/node_modules/ro/f")
        self.age()
        os.chmod(t + "/node_modules/ro", 0o500)
        self.assertIn("REMOVE", self.guard("list"))
        self.assertTrue(self.has(t, "node_modules"))
        self.cleans_only_control(t + "/src/a.js", t + "/src/unsaved.js", t + "/.git", self.repo + "/node_modules/m/lib/i.js")
        self.assertFalse(self.has(t, "target") or self.has(t, ".build"))
        self.assertEqual([n for n in os.listdir(self.repo + "/.git/worktrees/control") if "aside" in n], [])

    def test_other_repos_inside_a_worktree(self):
        o = self.tree("outer")
        self.git("worktree", "add", "-q", "-b", "inner", o + "/inner")
        self.modules(o + "/inner")
        p = self.tree("outer2")
        self.git("init", "-q", p + "/clone")
        self.write(p + "/clone/Cargo.toml")
        self.write(p + "/clone/target/CACHEDIR.TAG")
        q = self.tree("outer3")
        self.write(q + "/target/CACHEDIR.TAG")
        self.git("worktree", "add", "-q", "-b", "deep", q + "/target/deep")
        self.age()
        self.write(o + "/inner/src/a.js", "edited today")
        self.cleans_only_control(o + "/node_modules", o + "/inner/node_modules", p + "/clone/target", q + "/target/deep/src/a.js")

    def test_folders_that_are_not_build_output(self):
        a, b, c = self.tree("a"), self.tree("b"), self.tree("c")
        self.write(a + "/target/src/lib.rs", "hand written, no mark of cargo")
        self.write(b + "/Target/a.rs")
        self.git("add", "-f", "Target/a.rs", cwd=b)
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x", cwd=b)
        os.rename(b + "/Target", b + "/t2")
        os.rename(b + "/t2", b + "/target")
        self.write(b + "/target/CACHEDIR.TAG")
        self.git("add", "-f", "node_modules/m/lib/i.js", cwd=c)
        self.write(c + "/sub/package.json")
        self.write(c + "/sub/.next/BUILD_ID", "not ignored by git")
        self.age()
        self.cleans_only_control(a + "/target/src/lib.rs", b + "/target/a.rs", c + "/node_modules/m/lib/i.js", c + "/sub/.next/BUILD_ID")

    def test_every_sign_of_recent_use(self):
        names = ("edited", "deep", "tested", "chatted")
        t = {n: self.tree(n) for n in names}
        self.age()
        self.write(t["edited"] + "/src/new.js")
        self.write(t["deep"] + "/node_modules/m/lib/i.js")
        self.write(self.root + "/.load-guard/state.json", json.dumps({"used": {t["tested"] + "/src": time.time()}}))
        self.write(self.root + "/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", t["chatted"]) + "/s.jsonl")
        self.cleans_only_control(*[p + "/node_modules/m/lib/i.js" for p in t.values()])

    def test_two_days_are_not_enough_while_there_is_space(self):
        self.age()
        self.write(self.root + "/free", "45")
        t = self.tree("young")
        for p, ds, fs in list(os.walk(t)) + list(os.walk(self.repo + "/.git/worktrees/young")):
            for n in ds + fs + ["."]:
                os.utime(os.path.join(p, n), (time.time() - 2 * 86400,) * 2, follow_symlinks=False)
        self.cleans_only_control(t + "/node_modules")

    def test_every_way_a_process_uses_a_worktree(self):
        t = [self.tree(n) for n in ("cwd", "arg", "Case", "việt")]
        self.age()
        ps = [subprocess.Popen(c, cwd=d, start_new_session=True) for c, d in (
            (["sleep", "60"], t[0] + "/src"), (["sh", "-c", "sleep 60; :", "--root", t[1]], "/"),
            (["sh", "-c", "sleep 60; :", t[2].lower() + "/src"], "/"), (["sleep", "60"], t[3]))]
        try:
            self.cleans_only_control(*[p + "/node_modules" for p in t], LC_ALL="C")
        finally:
            for p in ps:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()

    def test_a_process_that_arrives_during_the_removal_gets_its_folder_back(self):
        self.age()
        g, real, calls = self.module(), None, []
        real, g.in_use = g.in_use, lambda *a: calls.append(a) or (len(a) == 3 or real(*a))
        g.clean(True)
        self.assertTrue(any(len(a) == 3 for a in calls))
        self.assertTrue(self.has(self.control, "node_modules/m/lib/i.js"))
        g.in_use, g.open_paths = real, lambda: (_ for _ in ()).throw(RuntimeError("lsof said nothing"))
        with self.assertRaises(RuntimeError):
            g.remove(self.control, [self.control + "/node_modules"])
        self.assertTrue(self.has(self.control, "node_modules/m/lib/i.js"))

    def test_no_answer_from_lsof_stops_everything(self):
        self.age()
        g = self.module()
        real, g.run = g.run, lambda *c, **k: "" if "lsof" in c[0] else real(*c, **k)
        with self.assertRaises(RuntimeError):
            g.clean(True)
        self.assertTrue(self.has(self.control, "node_modules"))

    def test_protected_places_and_links(self):
        s, u = self.tree("s", self.root + "/Scratch"), self.tree("u", self.root + "/.t3/scratch")
        a, b, c = self.tree("a"), self.tree("b"), self.tree("c")
        l = self.tree("locked")
        self.git("worktree", "lock", l)
        shutil.rmtree(b + "/node_modules")
        os.symlink(a + "/node_modules", b + "/node_modules")
        self.write(self.root + "/scratch/try/x")
        os.symlink(c + "/node_modules", self.root + "/scratch/try/node_modules")
        self.age()
        self.cleans_only_control(*[p + "/node_modules/m/lib/i.js" for p in (s, u, a, b, c, l)])

    def test_git_variables_of_a_hook(self):
        t = self.tree("t")
        self.git("add", "-f", "node_modules/m/lib/i.js", cwd=t)
        self.age()
        self.cleans_only_control(t + "/node_modules", GIT_DIR=self.repo + "/.git", GIT_WORK_TREE=self.repo)

    def test_a_check_that_cannot_be_made_is_an_error(self):
        self.age()
        self.write(self.root + "/bin/git", "#!/bin/sh\nexit 1\n")
        os.chmod(self.root + "/bin/git", 0o755)
        self.guard("list", code=1, PATH=self.root + "/bin:/usr/bin:/bin")
        os.chmod(self.root + "/Projects", 0)
        self.assertIn("PermissionError", self.guard("list", code=1))

    def test_cleans_only_when_low_and_approved(self):
        self.age()
        node = self.control + "/node_modules"
        self.write(self.root + "/free", "30")
        self.guard("check")
        self.assertTrue(self.has(node))
        self.write(self.root + "/.disk-guard/approved")
        self.guard("alert")
        self.assertTrue(self.has(node))
        self.write(self.root + "/free", "45")
        self.guard("check")
        self.assertTrue(self.has(node))
        self.write(self.root + "/free", "61")
        self.guard("clean")
        self.assertTrue(self.has(node))
        os.unlink(self.root + "/.disk-guard/approved")
        self.assertIn("not approved", self.guard("clean", "--all", code=1))
        self.assertTrue(self.has(node))
        self.write(self.root + "/.disk-guard/approved")
        self.write(self.root + "/free", "30")
        self.guard("check")
        self.assertFalse(self.has(node))

    def log(self):
        with open(self.root + "/scripts/logs/disk-guard.log") as f:
            return f.read()

    def test_a_failed_clean_is_told_even_after_an_alert(self):
        self.write(self.root + "/free", "30")
        self.write(self.root + "/.disk-guard/approved")
        self.guard("alert")
        self.write(self.root + "/bin/git", "#!/bin/sh\nexit 1\n")
        os.chmod(self.root + "/bin/git", 0o755)
        self.guard("check", PATH=self.root + "/bin:/usr/bin:/bin")
        self.assertIn("TOLD OWNER: Khong don duoc", self.log())
        self.assertTrue(self.has(self.control, "node_modules"))

    def test_files_no_tool_makes_keep_the_folder(self):
        a, b, c = self.tree("a"), self.tree("b"), self.tree("c")
        for t, f in ((a, "target/release/deploy/x-keypair.json"), (b, "target/notes/findings.md"), (c, ".build/hand.png")):
            self.write(t + "/target/CACHEDIR.TAG")
            self.write(t + "/.build/build.db")
            self.write(t + "/" + f)
        self.write(self.control + "/target/CACHEDIR.TAG")
        self.write(self.control + "/target/aarch64-apple-darwin/release/x")
        self.age()
        self.cleans_only_control(a + "/target/release/deploy/x-keypair.json", b + "/target/notes/findings.md", c + "/.build/hand.png")
        self.assertFalse(self.has(self.control, "target"))

    def test_a_worktree_in_an_unmarked_build_folder_keeps_the_outer_one(self):
        o = self.tree("o")
        self.git("worktree", "add", "-q", "-b", "deep", o + "/target/deep")
        self.age()
        self.write(o + "/target/deep/src/a.js", "today")
        self.cleans_only_control(o + "/node_modules/m/lib/i.js")

    def test_leftovers_and_a_worktree_that_cannot_be_cleaned(self):
        t, bad = self.tree("t"), self.tree("bad")
        aside = "/.git/worktrees/%s/disk-guard-aside-1"
        os.rename(t + "/node_modules", self.repo + aside % "t")
        self.write(self.repo + aside % "bad" + "/stuck")
        self.age()
        subprocess.run(["chflags", "uchg", self.repo + aside % "bad" + "/stuck"], check=True)
        try:
            self.cleans_only_control()
        finally:
            subprocess.run(["chflags", "nouchg", self.repo + aside % "bad" + "/stuck"], check=True)
        self.assertFalse(self.has(self.repo + aside % "t"))
        self.assertIn("ERROR leftover", self.log())

    def test_all_folders_of_a_worktree_come_back_together(self):
        self.modules(self.control + "/web")
        self.write(self.control + "/web/package.json")
        self.age()
        g = self.module()
        real, seen = g.in_use, []
        def arrives(tree, opened, aside=()):
            if aside:
                seen.append([self.has(self.control, p) for p in ("node_modules", "web/node_modules")] + [len(aside)])
                self.write(self.control + "/node_modules/new")
            return bool(aside) or real(tree, opened)
        g.in_use = arrives
        g.clean(True)
        self.assertEqual(seen, [[False, False, 2]])
        self.assertTrue(self.has(self.control, "web/node_modules/m/lib/i.js"))
        self.assertIn("LOST", self.log())

    def test_someone_who_comes_back_after_the_survey(self):
        self.age()
        g = self.module()
        real = g.survey
        def then_edit():
            found = real()
            self.write(self.control + "/src/new.js")
            return found
        g.survey = then_edit
        self.assertEqual(g.clean(True), (0, 0))
        self.assertTrue(self.has(self.control, "node_modules"))

    def test_files_made_by_hand_deeper_down(self):
        spots = ["target/debug/findings.md", "target/release/wallet.json", "target/compare-linux/x", "target/tmp/x", "target/aarch64-apple-notes",
                 ".build/artifacts/shot.png", ".build/plan.app", ".build/debug/a/notes.txt", "node_modules/notes", ".next/notes.md"]
        trees = [self.tree("t%d" % i) for i in range(len(spots))]
        for t, spot in zip(trees, spots):
            for mark in ("target/CACHEDIR.TAG", ".build/build.db", ".next/BUILD_ID"):
                self.write(t + "/" + mark)
            self.write(t + "/" + spot)
        c = self.control  # what the tools themselves write must not keep a folder
        for f in ("target/CACHEDIR.TAG", "target/debug/build/a/out/README.md", "node_modules/m/README.md", ".build/build.db", ".build/App.app/Contents/Info.plist",
                  ".build/App.app/Contents/Resources/icon.png", ".build/checkouts/Dep/README.md", ".build/debug/swift-version--58304C5D6DBC2206.txt", ".build/arm64-apple-macosx/debug/App_App.bundle/a.png"):
            self.write(c + "/" + f)
        self.age()
        self.cleans_only_control(*[t + "/" + s for t, s in zip(trees, spots)])
        self.assertFalse(self.has(c, "target") or self.has(c, ".build"))

    def test_links_from_locked_and_scratch_checkouts_and_made_late(self):
        a, b, late, l = self.tree("a"), self.tree("b"), self.tree("late"), self.tree("locked")
        c, plain = self.tree("c"), self.tree("plain")  # plain has no build folder of its own, only a link
        shutil.rmtree(plain + "/node_modules")
        os.symlink(c + "/node_modules", plain + "/src/deps")
        shutil.rmtree(l + "/node_modules")
        os.symlink(a + "/node_modules", l + "/node_modules")
        self.git("worktree", "lock", l)
        self.git("init", "-q", self.root + "/scratch/clone")
        os.symlink(b + "/node_modules", self.root + "/scratch/clone/node_modules")
        self.age()
        g = self.module()
        real = g.survey
        def then_link():
            found = real()
            os.symlink(late + "/node_modules", self.repo + "/src/late")
            return found
        g.survey = then_link
        g.clean(True)
        self.assertFalse(self.has(self.control, "node_modules"))
        for t in (a, b, c, late):
            self.assertTrue(self.has(t, "node_modules/m/lib/i.js"), t)

    def test_an_agent_that_works_from_the_main_checkout(self):
        ran, stood, listed = self.tree("ran"), self.tree("stood"), self.tree("listed")
        self.age()
        now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        lines = [{"type": "assistant", "command": "cd %s && ls" % ran, "timestamp": now}, {"type": "user", "cwd": stood + "/src", "timestamp": now},
                 {"type": "user", "stdout": listed, "cwd": self.repo, "timestamp": now},
                 {"type": "assistant", "command": "cd " + listed, "timestamp": "2020-01-01T00:00:00.000Z"}]
        self.write(self.root + "/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", self.repo) + "/s/subagents/x.jsonl",
                   "\n".join(json.dumps(l, separators=(",", ":")) for l in lines))
        self.cleans_only_control(ran + "/node_modules", stood + "/node_modules")
        self.assertFalse(self.has(listed, "node_modules"))

    def test_folders_set_aside_come_back_after_a_cut_off_clean(self):
        self.modules(self.control + "/web")
        self.write(self.control + "/web/package.json")
        busy = self.tree("busy")
        self.age()
        g = self.module()
        def cut(*_):
            raise SystemExit(143)
        real, g.in_use, g.os.rename, rename = g.in_use, cut, g.os.rename, os.rename
        with self.assertRaises(SystemExit):
            g.remove(busy, [busy + "/node_modules"])
        self.assertTrue(self.has(busy, "node_modules/m/lib/i.js"))
        g.in_use = real
        base = self.repo + "/.git/worktrees/control/disk-guard-aside-7"
        rename(self.control + "/node_modules", base + "0")
        self.write(base + "from.json", json.dumps({base + "0": self.control + "/node_modules"}))
        g.leftovers(self.control)
        self.assertTrue(self.has(self.control, "node_modules/m/lib/i.js"))
        self.assertEqual([n for n in os.listdir(self.repo + "/.git/worktrees/control") if "aside" in n], [])

    def test_one_failed_put_back_does_not_strand_the_rest(self):
        for w in ("web", "api"):
            self.modules(self.control + "/" + w)
            self.write(self.control + "/" + w + "/package.json")
        self.age()
        g = self.module()
        folders = [self.control + p + "/node_modules" for p in ("/web", "/api", "")]
        def gone(*_):
            shutil.rmtree(self.control + "/web")
            return True
        g.in_use = gone
        self.assertEqual(g.remove(self.control, folders), [])
        self.assertTrue(self.has(folders[1]) and self.has(folders[2]))
        self.assertIn("could not put back", self.log())

    def test_a_clone_in_an_unmarked_build_folder_and_a_key_beside_a_clone(self):
        a, b = self.tree("a"), self.tree("b")
        self.git("init", "-q", a + "/target/clone")
        self.write(b + "/target/CACHEDIR.TAG")
        self.git("init", "-q", b + "/target/debug/clone")
        self.write(b + "/target/debug/z/x-keypair.json")
        self.age()
        self.cleans_only_control(a + "/node_modules", b + "/node_modules", b + "/target/debug/z/x-keypair.json")

    def test_partial_failures_are_counted_and_told(self):
        stuck = self.tree("stuck")
        self.write(self.root + "/free", "30")
        self.write(self.root + "/.disk-guard/approved")
        self.age()
        f = stuck + "/node_modules/m/lib/i.js"
        subprocess.run(["chflags", "uchg", f], check=True)
        try:
            self.guard("check")
        finally:
            subprocess.run("chflags -R nouchg '%s'" % self.root, shell=True, check=True)
        self.assertFalse(self.has(self.control, "node_modules"))
        self.assertIn("TOLD OWNER: Co 1 cho khong don duoc", self.log())

    def test_a_sandboxed_lsof_and_a_lost_test_record_stop_the_clean(self):
        self.age()
        g = self.module()
        real = g.run
        g.run = lambda *c, **k: "p1\nn/usr/lib/x\np2\nn/tmp" if "lsof" in c[0] else real(*c, **k)
        with self.assertRaises(RuntimeError):
            g.clean(True)
        self.write(self.root + "/.load-guard/state.json", "{}")
        self.write(self.root + "/.load-guard/state.bad")
        self.guard("clean", "--all", "--owner-said-yes")
        self.assertTrue(self.has(self.control, "node_modules"))

    def set_age(self, tree, days):
        when = time.time() - days * 86400
        for top in (tree, self.repo + "/.git/worktrees/" + os.path.basename(tree)):
            for p, ds, fs in os.walk(top):
                for n in ds + fs + ["."]:
                    os.utime(os.path.join(p, n), (when, when), follow_symlinks=False)

    def test_three_idle_hours_are_enough_when_space_is_low(self):
        t, today, named = self.tree("yesterday"), self.tree("today"), self.tree("named")
        self.age()
        self.set_age(t, 3.5 / 24)
        self.set_age(today, 2.5 / 24)
        self.set_age(named, 1.5)
        self.write(self.root + "/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", self.repo) + "/s.jsonl", json.dumps(
            {"type": "assistant", "command": "cd " + named, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())}, separators=(",", ":")))
        self.write(self.root + "/.disk-guard/approved")
        self.write(self.root + "/free", "41")
        self.guard("clean")
        self.assertFalse(self.has(self.control, "node_modules"))
        self.assertTrue(self.has(t, "node_modules"))
        self.write(self.root + "/free", "39")
        self.guard("check")
        self.assertFalse(self.has(t, "node_modules"))
        self.assertTrue(self.has(today, "node_modules") and self.has(named, "node_modules"))

    def test_recent_ones_go_only_until_the_danger_is_over(self):
        a, b = self.tree("a"), self.tree("b")
        self.age()
        self.set_age(a, 2)
        self.set_age(b, 1.5)
        g = self.module()
        real, free = g.remove, [15]
        g.free_gb = lambda: free[0]
        def grow(*x):
            free[0] += 15
            return real(*x)
        g.remove = grow
        g.clean()
        self.assertFalse(self.has(self.control, "node_modules") or self.has(a, "node_modules"))
        self.assertTrue(self.has(b, "node_modules"))

    def test_tight_space_is_told_at_once_and_again_after_a_recovery(self):
        told = []
        for free in ("30", "15", "14", "30", "15", "50", "30"):
            self.write(self.root + "/free", free)
            self.guard("alert")
            told.append(self.log().count("TOLD OWNER"))
        self.assertEqual(told, [1, 2, 2, 2, 3, 3, 4])

    def caches(self):
        """The caches of cargo, go and npm, all unused for ten days."""
        found = [self.root + "/" + p for p in (".cache/cargo-target/debug", "Library/Caches/go-build", ".npm/_cacache")]
        for c, mark in zip(found, (".fingerprint/a/lib", "00/a-d", "content-v2/sha512/00/a")):
            self.write(c + "/" + mark)
        self.write(self.root + "/.cache/cargo-target/.rustc_info.json", "{}")
        self.write(self.root + "/.npm/_logs/a.log")
        self.age()
        return found

    def quiet(self, commands="", lsof=()):
        """The guard as a module, on a Mac that runs only these commands and holds only these files open."""
        g = self.module()
        run = g.run
        g.run = lambda *c, **k: commands if c[0] == "/bin/ps" and c[-1] == "command=" else run(*c, **k)
        g.open_paths = lambda: set(lsof)
        return g

    def left(self, found):
        return [os.path.basename(c) for c in found if self.has(c)]

    def test_caches_go_only_when_space_is_low(self):
        found, g = self.caches(), self.quiet()
        g.free_gb = lambda: 45
        g.clean()
        g.clean(only_finished=True)
        self.assertEqual(len(self.left(found)), 3)
        g.free_gb = lambda: 30
        g.clean()
        self.assertEqual(self.left(found), [])
        self.assertTrue(self.has(self.root, ".npm/_logs/a.log") and self.has(self.root, ".cache/cargo-target/.rustc_info.json"))
        self.assertEqual(os.listdir(self.root + "/Library/Caches"), [])

    def test_caches_go_after_worktrees_and_only_until_there_is_space(self):
        found, g, free = self.caches(), self.quiet(), [30]
        g.free_gb = lambda: free[0]
        remove = g.remove
        def enough(*x):
            free[0] = 50
            return remove(*x)
        g.remove = enough
        g.clean()
        self.assertFalse(self.has(self.control, "node_modules"))
        self.assertEqual(len(self.left(found)), 3)

    def test_a_cache_in_use_stays(self):
        for commands, held, stays in (("/opt/homebrew/bin/go build ./...", (), "go-build"), ("npm install", (), "_cacache"), ("npm install-test", (), "_cacache"), ("node /x/bin/npm ci", (), "_cacache"),
                                      ("/x/bin/cargo test", (), "debug"), ("", (".cache/cargo-target/debug/.cargo-lock",), "debug")):
            found = self.caches()
            g = self.quiet(commands + "\nnpm run dev\n/x/django go.py\n", [self.root + "/" + h for h in held])
            g.free_gb = lambda: 30
            g.clean()
            self.assertEqual(self.left(found), [stays], commands)

    def test_a_cache_that_is_new_linked_or_not_the_tools_own_stays(self):
        def by_hand(c):
            self.write(c + "/notes.md")
        def fuzzed(c):
            self.write(c + "/fuzz/a")
        def linked(c):
            shutil.move(c, self.root + "/elsewhere")
            os.symlink(self.root + "/elsewhere", c)
        def recent(c):
            pass
        for number, spoil in ((0, by_hand), (1, fuzzed), (2, linked), (1, recent)):
            found = self.caches()
            spoil(found[number])
            self.age()
            if spoil is recent:
                os.utime(found[1] + "/00/a-d", (time.time() - 2.5 * 3600,) * 2)
            g = self.quiet()
            g.free_gb = lambda: 30
            g.clean()
            self.assertEqual(self.left(found), [os.path.basename(found[number])], spoil.__name__)
            if spoil is linked:
                self.assertTrue(self.has(self.root, "elsewhere/content-v2/sha512/00/a"))
                os.unlink(found[number])
            else:
                shutil.rmtree(found[number])

    def test_caches_go_one_by_one_until_there_is_space(self):
        found, g, free = self.caches(), self.quiet(), [30]
        delete, g.free_gb = g.delete, lambda: free[0]
        def enough(path):
            free[0] = 50 if "/.cache/" in path else free[0]
            delete(path)
        g.delete = enough
        g.clean()
        self.assertEqual(self.left(found), ["go-build", "_cacache"])

    def test_one_cache_that_fails_does_not_stop_the_others(self):
        found, g = self.caches(), self.quiet()
        delete, g.free_gb = g.delete, lambda: 30
        def fails(path):
            if path.endswith("-go-build"):
                raise OSError("stuck")
            delete(path)
        g.delete = fails
        self.assertEqual(g.clean()[1], 1)
        self.assertEqual(self.left(found), [])
        self.assertEqual(len(os.listdir(self.root + "/Library/Caches")), 1)

    def test_a_tool_that_starts_while_its_cache_is_moved_gets_it_back(self):
        found, g, moved = self.caches(), self.quiet(), []
        g.free_gb = lambda: 30
        def open_paths():  # the tool has a file open that was moved with its cache
            aside = [p + "/" + n for p in map(os.path.dirname, found) for n in os.listdir(p) if n.startswith(g.ASIDE)]
            moved.extend(aside)
            return {a + "/open" for a in aside}
        g.open_paths = open_paths
        g.clean()
        self.assertEqual(len(self.left(found)), 3)
        self.assertEqual(len(moved), 3)
        self.assertTrue(self.has(found[1], "00/a-d"))

    def test_a_cache_left_aside_by_a_cut_off_clean_goes(self):
        found, g = self.caches(), self.quiet()
        aside = os.path.dirname(found[1]) + "/" + g.ASIDE + "1-go-build"
        os.rename(found[1], aside)
        shutil.rmtree(aside + "/00")  # it was cut off after the mark was gone
        self.write(aside + "/01/b-d")
        g.free_gb = lambda: 100
        g.open_paths = lambda: {aside + "/01/b-d"}
        g.clean(only_finished=True)
        self.assertTrue(self.has(aside))
        g.open_paths = set
        g.clean(only_finished=True)
        self.assertEqual(os.listdir(self.root + "/Library/Caches"), [])
        self.assertEqual(len(self.left(found)), 2)

    def github(self, *prs, broken=False, holds={}):
        """A gh that knows these pull requests (branch, state, commit); returns the PATH that finds it."""
        self.git("remote", "add", "origin", "https://github.com/o/app.git")
        answers = {}
        for branch, state, oid in prs:
            answers.setdefault(branch, []).append({"state": state, "headRefOid": oid, "holds": holds.get(branch)})
        self.write(self.root + "/bin/gh", "#!/usr/bin/python3\nimport json, sys\na, prs = sys.argv, %r\n" % answers + ("sys.exit(1)\n" if broken else """
if a[1] == 'api':
    sha = a[2][len('repos/o/app/commits/'):-len('/pulls')]
    assert a[2] == 'repos/o/app/commits/%s/pulls' % sha
    known = [(b, p) for b in prs for p in prs[b] if sha in (p['headRefOid'], p.get('holds'))]
    if not known:
        print(json.dumps({'message': 'No commit found for SHA: ' + sha, 'status': '422'}))
        sys.exit(1)
    print(json.dumps([{'state': 'open' if p['state'] == 'OPEN' else 'closed', 'merged_at': 'x' if p['state'] == 'MERGED' else None, 'head': {'sha': p['headRefOid'], 'ref': b}} for b, p in known]))
else:
    assert a[a.index('-R') + 1] == 'o/app'
    print(json.dumps(prs.get(a[a.index('--head') + 1], [])))
"""))
        os.chmod(self.root + "/bin/gh", 0o755)
        return self.root + "/bin:/usr/bin:/bin"

    def head(self, tree):
        return subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], env=ENV, stdout=subprocess.PIPE, check=True).stdout.decode().strip()

    def test_a_merged_worktree_goes_after_an_hour_even_with_space(self):
        names = ("merged", "ahead", "dirty", "open", "again", "closed", "busy", "fresh", "none")
        t = {n: self.tree(n) for n in names}
        old = self.head(t["ahead"])
        self.write(t["ahead"] + "/src/more.js")
        self.commit(t["ahead"])
        self.write(t["dirty"] + "/src/new.js")
        path = self.github(*[(n, "MERGED", self.head(t[n])) for n in ("merged", "dirty", "busy", "fresh", "again")], ("ahead", "MERGED", old),
                           ("again", "OPEN", self.head(t["again"])), ("open", "OPEN", self.head(t["open"])), ("closed", "CLOSED", self.head(t["closed"])))
        self.age()
        for n in names:
            self.set_age(t[n], 0.01 if n == "fresh" else 0.2)
        self.write(self.root + "/.disk-guard/approved")
        self.write(self.root + "/free", "100")
        p = subprocess.Popen(["sleep", "60"], cwd=t["busy"], start_new_session=True)
        try:
            self.guard("alert", PATH=path)
            self.assertTrue(self.has(t["merged"], "node_modules"))
            self.guard("check", PATH=path)
        finally:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
        self.assertFalse(self.has(t["merged"], "node_modules"))
        self.assertTrue(self.has(t["merged"], "src/a.js"))
        for n in names[1:]:
            self.assertTrue(self.has(t[n], "node_modules"), n)
        self.assertTrue(self.has(self.control, "node_modules"), "there was space, so an idle one without a merge stays")

    def vm(self, log, quiet=2, bundle="/vm_bundles/claudevm.bundle/rootfs.img", name="com.apple.Virtualization.VirtualMachine", host="", host_quiet=2):
        """A guard that sees Claude's virtual machine hold the control worktree open; the machine started three hours ago."""
        path = self.root + "/Library/Logs/Claude/coworkd.log"
        self.write(path, log)
        os.utime(path, (time.time() - quiet * 3600,) * 2)
        path = self.root + "/Library/Logs/Claude/cowork_vm_swift.log"
        self.write(path, "[VM] 2026-01-01 00:00:00 [info] Process spawned: id=oneshot-long-ago name=x\n" + "".join(
            "[VM] %s [info] Process spawned: id=%s name=x\n" % (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 2.5 * 3600)), i) for i in host.split()))
        os.utime(path, (time.time() - host_quiet * 3600,) * 2)
        g = self.module()
        real = g.run
        def run(*c, **k):
            if "lsof" in c[0]:
                return real(*c, **k) + "p999999\nn%s/Library/Application Support/Claude%s\nn%s/node_modules\n" % (self.root, bundle, self.control)
            if c[0] == "/bin/ps" and "999999" in c:
                return time.strftime("%a %b %d %H:%M:%S %Y", time.localtime(time.time() - 3 * 3600)) + "  /x/%s\n" % name
            return real(*c, **k)
        g.run = run
        return g

    def vm_log(self, *lines, hours=3):
        stamp = time.strftime("%Y/%m/%d %H:%M:%S", time.gmtime(time.time() - hours * 3600))
        return "[KERNEL] [    0.070510] loop: module load[KERNEL] ed\n[KERNEL] [    0.069000] tun\n[KERNEL] [    8.103045] eth0 up\n" + "".join("[KERNEL] %s %s[KERNEL] \n" % (stamp, l) for l in lines)

    MADE = "[cgroup] created cgroup /sys/fs/cgroup/coworkd/"
    DONE = "[cgroup] cleaned up cgroup "

    def test_a_virtual_machine_that_runs_nothing_does_not_hold_a_worktree(self):
        self.age()
        old = self.vm_log(self.MADE + "oneshot-dead", hours=50)  # the machine was switched off while this ran
        done = self.vm_log(self.MADE + "oneshot-a1", "[process:oneshot-a1] runs in the spare sandbox spare-b2", self.MADE + "spare-b2", self.DONE + "oneshot-a1", self.DONE + "spa[KERNEL] re-b2")
        self.vm(old + done, host="oneshot-a1").clean(True)
        self.assertFalse(self.has(self.control, "node_modules"))

    def test_a_virtual_machine_that_may_be_working_holds_its_worktrees(self):
        self.age()
        done = self.vm_log(self.MADE + "oneshot-a1", self.DONE + "oneshot-a1")
        cases = {
            "still running": dict(log=self.vm_log(self.MADE + "oneshot-a1", self.DONE + "oneshot-a1", self.MADE + "session-c3")),
            "running in the spare": dict(log=self.vm_log(self.MADE + "oneshot-a1", self.DONE + "oneshot-a1", "[process:oneshot-a1] runs in the spare sandbox spare-b2")),
            "start line lost": dict(log=done + self.vm_log("[process:session-c3] started PID 9").split("\n", 3)[3]),
            "busy a moment ago": dict(log=done, quiet=0.5),
            "no log": dict(log=""),
            "log in another form": dict(log="[    0.070510] boot\nall is well\n"),
            "log of an earlier start": dict(log=self.vm_log(self.MADE + "oneshot-a1", self.DONE + "oneshot-a1", hours=9)),
            "log cut off after the start": dict(log=done.split("\n", 3)[3]),
            "log no longer copied": dict(log=done + "[KERNEL] 2026/12/24 04:59:02 [logger] not copying this log to the host (write /dev/hvc0: input/output error)\n"),
            "started again under the same name": dict(log=done + self.vm_log(self.MADE + "oneshot-a1").split("\n", 3)[3]),
            "the Mac knows of one more": dict(log=done, host="oneshot-a1 session-c3"),
            "the Mac started one a moment ago": dict(log=done, host_quiet=0.5),
            "a program that is no machine": dict(log=done, name="Claude"),
            "another machine": dict(log=done, bundle="/Docker.raw"),
        }
        for name, case in cases.items():
            with self.subTest(name):
                self.vm(**case).clean(True)
                self.assertTrue(self.has(self.control, "node_modules"))

    def test_a_merged_worktree_an_agent_worked_in_stays(self):
        names = ("parent", "relative", "bare", "asked")
        t = {n: self.tree(n + "-tree") for n in names}
        path = self.github(*[(n + "tree", "MERGED", self.head(t[n])) for n in names])
        self.age()
        for n in names:
            self.set_age(t[n], 0.2)
        now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        self.git("worktree", "add", "-q", "-b", "twin1", self.root + "/.t3/worktrees/one/app")
        self.git("worktree", "add", "-q", "-b", "twin2", self.root + "/.t3/worktrees/two/app")
        twins = [self.root + "/.t3/worktrees/%s/app" % n for n in ("one", "two")]
        for p in twins:
            self.modules(p)
        self.age()
        for n in names:
            self.set_age(t[n], 0.2)
        commands = ["cd %s && ls" % t["parent"], "cd ../worktrees/relative-tree && ls", "cat /else/asked-tree-2/a.py", "cd worktrees/two/app && ls", "ls Projects/app"]
        self.write(self.root + "/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", self.root) + "/s.jsonl",
                   "\n".join(json.dumps(l, separators=(",", ":")) for l in [{"type": "assistant", "command": c, "timestamp": now} for c in commands]
                             + [{"type": "assistant", "command": "cd bare-tree && ls", "cwd": self.root + "/.t3/worktrees", "timestamp": now}]))
        self.write(self.root + "/.disk-guard/approved")
        self.write(self.root + "/free", "100")
        self.guard("check", PATH=path)
        self.assertFalse(self.has(t["asked"], "node_modules"))
        for n in names[:3]:
            self.assertTrue(self.has(t[n], "node_modules"), n)
        os.makedirs(self.root + "/.claude/projects/locked")
        os.chmod(self.root + "/.claude/projects/locked", 0)
        self.write(self.root + "/free", "30")
        self.guard("check", PATH=path)
        self.assertTrue(self.has(twins[0], "node_modules"), "not every transcript could be read")
        os.chmod(self.root + "/.claude/projects/locked", 0o700)
        os.mkfifo(self.root + "/.claude/projects/locked/pipe.jsonl")
        self.guard("check", PATH=path)
        self.assertEqual([self.has(p, "node_modules") for p in twins], [False, True], "two worktrees with the same folder name")

    def test_a_merged_worktree_on_no_branch(self):
        names = ("merged", "again", "behind", "dirty", "none", "shared", "rebase")
        t = {n: self.tree(n) for n in names}
        for n in names:  # its own commit, because GitHub is asked about the commit
            self.write(t[n] + "/src/%s.js" % n)
            self.commit(t[n])
        heads = {n: self.head(t[n]) for n in names}
        for n in names:
            self.git("checkout", "-q", "--detach", cwd=t[n])
        self.write(t["dirty"] + "/src/new.js")
        os.makedirs(self.repo + "/.git/worktrees/rebase/rebase-merge")
        path = self.github(*[(n, "MERGED", heads[n]) for n in ("merged", "again", "dirty", "shared", "rebase")], ("other", "OPEN", heads["shared"]), ("again", "OPEN", "0" * 40), ("behind", "MERGED", "1" * 40), holds={"behind": heads["behind"]})
        self.age()
        for n in names:
            self.set_age(t[n], 0.2)
        self.write(self.root + "/.disk-guard/approved")
        self.write(self.root + "/free", "100")
        self.guard("check", PATH=path)
        self.assertEqual([n for n in names if not self.has(t[n], "node_modules")], ["merged"])
        self.assertNotIn("could not ask", self.log())

    def test_a_commit_made_while_github_answers(self):
        t = self.tree("t")
        self.github(("t", "MERGED", self.head(t)))
        g, late = self.module(), False
        run = g.run
        def then_commit(*c, **k):
            out = run(*((self.root + "/bin/gh",) + c[1:] if c[1] == "pr" else c), **k)
            if c[1] == "pr" and late:
                self.write(t + "/src/late.js")
                self.commit(t)
            return out
        g.run = then_commit
        self.assertTrue(g.finished(t))
        late = True
        self.assertFalse(g.finished(t))

    def test_with_space_a_merge_that_is_taken_back_stops_the_clean(self):
        self.age()
        g, answers = self.module(), [True, False]
        g.free_gb = lambda: 100
        g.finished = lambda tree: answers.pop(0)
        g.clean(only_finished=True)
        self.assertEqual(answers, [])
        answers += [True, False]
        g.clean()
        self.assertEqual(answers, [])
        self.assertTrue(self.has(self.control, "node_modules"))

    def test_colour_forced_by_the_calling_agent(self):
        self.write(self.root + "/bin/show", "#!/bin/sh\necho \"$CLICOLOR_FORCE$GH_FORCE_TTY\"\n")
        os.chmod(self.root + "/bin/show", 0o755)
        g = self.module()
        os.environ.update(CLICOLOR_FORCE="1", GH_FORCE_TTY="1")
        try:
            self.assertEqual(g.run(self.root + "/bin/show").strip(), "")
        finally:
            del os.environ["CLICOLOR_FORCE"], os.environ["GH_FORCE_TTY"]

    def test_no_answer_from_github_leaves_the_idle_rule(self):
        t = self.tree("t")
        path = self.github(broken=True)
        self.age()
        self.set_age(t, 0.1)
        self.cleans_only_control(t + "/node_modules", PATH=path)

    def test_empty_folders_and_logs_in_target_do_not_keep_it(self):
        a, b = self.tree("a"), self.tree("b")
        for t in (self.control, a, b):
            self.write(t + "/target/CACHEDIR.TAG")
            self.write(t + "/target/core.log")
            os.makedirs(t + "/target/tmp")
            os.makedirs(t + "/target/fix-tests")
        self.write(a + "/target/fix-tests/x")
        self.write(b + "/target/bench.log/results.json")
        self.age()
        self.cleans_only_control(a + "/target/fix-tests/x", b + "/target/bench.log/results.json")
        self.assertFalse(self.has(self.control, "target"))

    def test_two_cleans_at_once(self):
        self.age()
        g = self.module()
        os.makedirs(g.HOME)
        with open(g.HOME + "/lock", "w") as f:
            g.fcntl.flock(f, g.fcntl.LOCK_EX)
            self.guard("clean", "--all", "--owner-said-yes")
            self.assertTrue(self.has(self.control, "node_modules"))

    def test_links_with_any_name_and_shared_files(self):
        a, b, c, d = (self.tree(n) for n in "abcd")
        self.write(self.root + "/scratch/x/f")
        os.symlink(a + "/node_modules", self.root + "/scratch/x/deps")
        os.symlink(b + "/node_modules/.bin/tool", self.repo + "/src/lint")
        os.symlink(c, self.root + "/scratch/x/wt")
        os.symlink(d + "/node_modules/m", self.control + "/src/m")
        shared = self.repo + "/shared"
        self.write(shared)
        os.makedirs(self.control + "/node_modules/ro")
        os.link(shared, self.control + "/node_modules/ro/f")
        self.age()
        os.chmod(shared, 0o444)
        os.chmod(self.control + "/node_modules/ro", 0o500)
        self.cleans_only_control(*[t + "/node_modules/m/lib/i.js" for t in (a, b, c, d)])
        self.assertEqual(os.stat(shared).st_mode & 0o777, 0o444)

    def test_bare_repos_scratch_links_and_damaged_records(self):
        bare = self.root + "/Projects/b"
        os.makedirs(bare)
        self.git("clone", "-q", "--bare", self.repo, bare + "/.git")
        self.git("worktree", "add", "-q", bare + "/main", "main", cwd=bare + "/.git")
        self.modules(bare + "/main")
        os.makedirs(self.root + "/elsewhere")
        os.symlink(self.root + "/elsewhere", self.root + "/scratch")
        s = self.tree("s", self.root + "/elsewhere")
        self.age()
        self.cleans_only_control(bare + "/main/node_modules", s + "/node_modules")
        self.modules(self.control)
        self.age()
        self.write(self.root + "/.load-guard/state.json", "{")
        self.guard("clean", "--all", "--owner-said-yes")
        self.assertTrue(self.has(self.control, "node_modules"))


if __name__ == "__main__":
    suites = [unittest.TestSuite([t]) for t in unittest.defaultTestLoader.loadTestsFromTestCase(Case)]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda s: unittest.TextTestRunner(verbosity=2).run(s), suites))
    bad = sum(not r.wasSuccessful() for r in results)
    print("%d/%d passed" % (len(results) - bad, len(results)))
    raise SystemExit(bool(bad))
