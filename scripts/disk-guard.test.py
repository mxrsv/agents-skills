#!/usr/bin/python3
"""Tests for disk-guard.py on throwaway repos; DISK_GUARD_ROOT keeps it away from the real home folder."""
import os, shutil, subprocess, tempfile, time, unittest

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "disk-guard.py")
OLD = time.time() - 10 * 86400


class Case(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="disk-guard-test."))
        self.repo = self.root + "/Projects/app"
        os.makedirs(self.repo)
        self.git("init", "-q", "-b", "main")
        self.write(self.repo + "/.gitignore", "node_modules\ntarget\n.build\n")
        self.write(self.repo + "/package.json", "{}")
        self.write(self.repo + "/src/a.js", "code")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x")
        self.write(self.repo + "/node_modules/m/i.js", "main")

    def tearDown(self):
        shutil.rmtree(self.root)

    def git(self, *a, cwd=None):
        subprocess.run(["git", "-C", cwd or self.repo, *a], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def tree(self, name, where=None):
        path = (where or self.root + "/.t3/worktrees") + "/" + name
        self.git("worktree", "add", "-q", "-b", name, path)
        self.write(path + "/node_modules/m/i.js", "x")
        return path

    def age(self, path):
        gitdir = subprocess.run(["git", "-C", path, "rev-parse", "--absolute-git-dir"], stdout=subprocess.PIPE).stdout.decode().strip()
        for top in (path, gitdir):
            for p, ds, fs in os.walk(top):
                for n in ds + fs + ["."]:
                    os.utime(os.path.join(p, n), (OLD, OLD), follow_symlinks=False)

    def guard(self, *a):
        r = subprocess.run(["/usr/bin/python3", GUARD, *a], env=dict(os.environ, DISK_GUARD_ROOT=self.root), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.decode()

    def has(self, *p):
        return os.path.exists(os.path.join(*p))

    def test_removes_only_build_output_of_an_idle_worktree(self):
        t = self.tree("idle")
        self.write(t + "/src/unsaved.js", "not committed")
        self.write(t + "/target/keep.txt", "no Cargo.toml here, so not known build output")
        self.age(t)
        self.age(self.repo)
        self.assertIn("REMOVE", self.guard("list"))
        self.assertTrue(self.has(t, "node_modules"))
        self.guard("clean", "--all")
        self.assertFalse(self.has(t, "node_modules"))
        for f in ("src/a.js", "src/unsaved.js", "target/keep.txt", ".git"):
            self.assertTrue(self.has(t, f), f)
        self.assertTrue(self.has(self.repo, "node_modules/m/i.js"))

    def test_keeps_a_worktree_with_a_recent_edit(self):
        t = self.tree("edited")
        self.age(t)
        self.write(t + "/src/new.js", "today")
        self.guard("clean", "--all")
        self.assertTrue(self.has(t, "node_modules"))

    def test_keeps_a_worktree_a_process_works_in(self):
        t = self.tree("busy")
        self.age(t)
        p = subprocess.Popen(["sleep", "30"], cwd=t + "/src")
        try:
            self.assertIn("a process is using it", self.guard("list"))
            self.guard("clean", "--all")
        finally:
            p.kill()
            p.wait()
        self.assertTrue(self.has(t, "node_modules"))

    def test_keeps_tracked_and_not_ignored_folders(self):
        t = self.tree("tracked")
        self.git("add", "-f", "node_modules/m/i.js", cwd=t)
        self.write(t + "/sub/package.json", "{}")
        self.write(t + "/sub/.next/x", "not ignored by git")
        self.age(t)
        self.guard("clean", "--all")
        self.assertTrue(self.has(t, "node_modules/m/i.js"))
        self.assertTrue(self.has(t, "sub/.next/x"))

    def test_says_so_when_it_may_not_look(self):
        os.chmod(self.root + "/Projects", 0)
        r = subprocess.run(["/usr/bin/python3", GUARD, "list"], env=dict(os.environ, DISK_GUARD_ROOT=self.root), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        os.chmod(self.root + "/Projects", 0o755)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(b"PermissionError", r.stderr)

    def test_keeps_scratch_and_what_another_worktree_links_to(self):
        s = self.tree("s", self.root + "/scratch")
        a, b = self.tree("a"), self.tree("b")
        shutil.rmtree(b + "/node_modules")
        os.symlink(a + "/node_modules", b + "/node_modules")
        for t in (s, a, b):
            self.age(t)
        self.guard("clean", "--all")
        self.assertTrue(self.has(s, "node_modules/m/i.js"))
        self.assertTrue(self.has(b, "node_modules/m/i.js"))


if __name__ == "__main__":
    unittest.main()
