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

    def test_two_days_are_not_enough(self):
        self.age()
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
        self.assertEqual(g.clean(True), 0)
        self.assertTrue(self.has(self.control, "node_modules"))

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
