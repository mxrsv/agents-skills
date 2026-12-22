#!/usr/bin/python3
"""Keep the disk from filling up with build output that agents leave in git worktrees (owner rule, 2026-12-22).

  disk-guard.py list     what could be removed now, with sizes; removes nothing
  disk-guard.py clean    remove it, longest unused first, until FULL_ENOUGH_GB are free (--all: everything listed)
  disk-guard.py check    below LOW_GB free: clean if ~/.disk-guard/approved exists, then notify. load-guard.py starts
                         it when an agent starts a test run, at most hourly
  disk-guard.py alert    below LOW_GB free: only notify. For launchd, which macOS does not let into ~/Documents

Removes only node_modules, target, .build and .next that carry the mark of the tool that made them, that git
ignores, that hold no tracked file and no other repo, inside a linked worktree. The worktree must be unlocked, hold
no other repo, have no change, agent transcript or test run for IDLE_DAYS, and no process may use it. Never a main
checkout, ~/scratch, ~/.t3/scratch or a folder that a symlink in any of these places leads to. When a check fails or
cannot be made, the folder stays. Each folder is first moved aside and checked again, so nothing is half deleted.
"""
import fcntl, json, os, re, shutil, subprocess, sys, time, unicodedata
from concurrent.futures import ThreadPoolExecutor

E = os.environ.get
TEST = bool(E("DISK_GUARD_ROOT"))
USER = os.path.realpath(E("DISK_GUARD_ROOT", os.path.expanduser("~")))
REPOS = [USER + "/Documents/Development", USER + "/Projects"]
KEEP = [os.path.realpath(USER + p) for p in ("/scratch", "/.t3/scratch")]
HOME, LOG = USER + "/.disk-guard", USER + "/scripts/logs/disk-guard.log"
LOW_GB, FULL_ENOUGH_GB, IDLE_DAYS = 40, 60, 3
# folder: what it is rebuilt from (beside it), and what only its tool puts inside
KINDS = {
    "node_modules": (["package.json"], [".bin", ".package-lock.json", ".modules.yaml", ".bun", ".yarn-integrity", ".yarn-state.yml"]),
    "target": (["Cargo.toml"], ["CACHEDIR.TAG", ".rustc_info.json"]),
    ".build": (["Package.swift"], ["workspace-state.json", "build.db"]),
    ".next": (["package.json"], ["BUILD_ID", "build-manifest.json", "trace"]),
}
ASIDE = "disk-guard-aside-"


def run(*cmd, ok=(0,)):
    # Git variables of a calling hook would point every check at another repo.
    env = dict({k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, LC_ALL="en_US.UTF-8")
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=120, env=env)
    if r.returncode not in ok:
        raise RuntimeError("%s: exit %d" % (" ".join(cmd[:6]), r.returncode))
    return r.stdout.decode("utf-8", "surrogateescape")


def git(tree, *args, **kw):
    return run("git", "--no-optional-locks", "-C", tree, *args, **kw)


def norm(path):
    """The Mac's file system ignores case and accent encoding; so must every comparison."""
    return unicodedata.normalize("NFC", path).casefold()


def inside(path, folder):
    path, folder = norm(path), norm(folder)
    return path == folder or path.startswith(folder + "/")


def log(text):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + text + "\n")
    except OSError:
        pass


def free_gb():
    if TEST and os.path.exists(USER + "/free"):
        with open(USER + "/free") as f:
            return float(f.read())
    return shutil.disk_usage(USER).free / 1e9


def find_worktrees():
    """(linked worktrees, main checkouts). Raises when git answers for no repo at all."""
    linked, mains, failed = set(), set(), 0
    for top in filter(os.path.exists, REPOS):
        os.listdir(top)  # without permission os.walk finds nothing, which would look like nothing to clean
        for path, dirs, files in os.walk(top):
            if ".git" in dirs:
                mains.add(path)
                try:
                    blocks = [b.splitlines() for b in git(path, "worktree", "list", "--porcelain").split("\n\n") if b.strip()]
                    if "bare" not in blocks[0]:  # with a bare repo no checkout is marked as the main one
                        for b in blocks[1:]:
                            tree = os.path.realpath(b[0][9:])
                            if not any(l.split()[0] in ("locked", "prunable") for l in b[1:] if l) and os.path.isfile(tree + "/.git"):
                                linked.add(tree)
                except (RuntimeError, IndexError, subprocess.TimeoutExpired) as e:
                    failed += 1
                    log("ERROR skipped repo %s: %s" % (path, e))
            depth = path[len(top):].count("/")
            dirs[:] = [] if depth >= 5 else [d for d in dirs if d not in KINDS and not d.startswith(".")]
    if failed and failed == len(mains):
        raise RuntimeError("git failed for every repo")
    return sorted(t for t in linked if not any(inside(t, k) for k in KEEP)), sorted(mains)


def outputs(tree):
    """Build folders in this worktree, where symlinks named like one lead, and other repos inside it."""
    found, links, repos = [], [], []
    for path, dirs, files in os.walk(tree):
        if path != tree and (".git" in dirs or ".git" in files):
            repos.append(path)
            dirs[:] = []
            continue
        for d in [d for d in dirs + files if d in KINDS]:
            full, (sources, marks) = path + "/" + d, KINDS[d]
            if os.path.islink(full):
                links.append(os.path.realpath(full))
            elif d in dirs and any(s in files for s in sources) and any(os.path.exists(full + "/" + m) for m in marks):
                found.append(full)
        dirs[:] = [d for d in dirs if d not in KINDS and d != ".git"]
    return found, links, repos


def look_through(folder):
    """(newest change anywhere in it, whether it holds a repo that the build tool did not fetch itself)."""
    newest, repo = os.lstat(folder).st_mtime, False
    fetched = (folder + "/checkouts/", folder + "/repositories/") if folder.endswith("/.build") else ()
    stack = [folder]
    while stack:
        path = stack.pop()
        with os.scandir(path) as entries:
            names = set()
            for e in entries:
                names.add(e.name)
                newest = max(newest, e.stat(follow_symlinks=False).st_mtime)
                if e.is_dir(follow_symlinks=False):
                    stack.append(e.path)
        if (".git" in names or {"HEAD", "objects", "refs"} <= names) and not (path + "/").startswith(fetched or ("\0",)):
            repo = True
    return newest, repo


def disposable(tree, folder):
    rel = os.path.relpath(folder, tree)
    ignored = git(tree, "check-ignore", "--", rel, ok=(0, 1)).strip()
    return bool(ignored) and not git(tree, "ls-files", "--", ":(icase,literal)" + rel).strip()


def last_used(tree):
    """Newest change to git state or to any file that is not ignored, agent transcript, or test run."""
    gitdir = git_dir(tree)
    paths = [gitdir + "/" + n for n in ("HEAD", "index", "logs/HEAD")]
    paths += [tree + "/" + f for f in git(tree, "ls-files", "-z", "-co", "--exclude-standard").split("\0") if f]
    chats, name = USER + "/.claude/projects", re.sub(r"[^A-Za-z0-9]", "-", tree)
    for d in os.listdir(chats) if os.path.isdir(chats) else []:
        if d == name or d.startswith(name + "-"):
            paths += [e.path for e in os.scandir(chats + "/" + d)]
    newest = 0
    for p in paths:
        try:
            newest = max(newest, os.lstat(p).st_mtime)
        except OSError:
            pass
    try:
        with open(USER + "/.load-guard/state.json") as f:
            newest = max([newest] + [t for folder, t in json.load(f).get("used", {}).items() if inside(folder, tree)])
    except (OSError, ValueError):
        pass
    return newest


def git_dir(tree):
    path = git(tree, "rev-parse", "--absolute-git-dir").strip()
    if "/worktrees/" not in path:
        raise RuntimeError("not a linked worktree")
    return path


def open_paths():
    # lsof exits 1 when it could not read some process; the lines it did print are still right.
    found = {l[1:] for l in run("/usr/sbin/lsof", "-nP", "-w", "-u", str(os.getuid()), "-Fn", ok=(0, 1)).splitlines() if l.startswith("n/")}
    if not found:
        raise RuntimeError("cannot tell which files are open")
    return found


def in_use(tree, opened, aside=None):
    commands = norm(run("/bin/ps", "-Awwxo", "command="))
    return bool(re.search(re.escape(norm(tree)) + r"(?![\w.-])", commands)) or any(inside(p, t) for p in opened for t in (tree, aside) if t)


def inspect(tree, opened):
    folders, links, idle = [], [], 0
    try:
        folders, links, repos = outputs(tree)
        idle = (time.time() - last_used(tree)) / 86400
        why = "another repo lives inside it" if repos else "used %.1f days ago" % idle if idle < IDLE_DAYS else ""
        if not why:
            folders = [f for f in folders if disposable(tree, f)]
            seen = {f: look_through(f) for f in folders}
            folders = [f for f in folders if not seen[f][1]]
            idle = min([idle] + [(time.time() - seen[f][0]) / 86400 for f in folders])
            why = "built %.1f days ago" % idle if idle < IDLE_DAYS else "a process is using it" if in_use(tree, opened) else ""
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        why = "could not check: %s" % e
    return {"tree": tree, "folders": folders, "links": links, "idle": idle, "why": why}


def size_gb(folder):
    out = subprocess.run(["du", "-xsk", folder], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.split()
    return int(out[0]) * 1024 / 1e9 if out else 0


def survey():
    opened = open_paths()
    linked, mains = find_worktrees()
    with ThreadPoolExecutor(6) as pool:
        elsewhere = pool.map(lambda p: outputs(p)[1], [p for p in mains + KEEP if os.path.isdir(p)])
        trees = list(pool.map(lambda t: inspect(t, opened), linked))
        targets = [l for links in list(elsewhere) + [t["links"] for t in trees] for l in links]
        for t in trees:
            t["folders"] = [f for f in t["folders"] if not any(inside(l, f) or inside(f, l) for l in targets)]
        trees = [t for t in trees if t["folders"]]
        for t, gb in zip(trees, pool.map(lambda t: [size_gb(f) for f in t["folders"]], trees)):
            t["sizes"], t["gb"] = dict(zip(t["folders"], gb)), sum(gb)
    return sorted(trees, key=lambda t: -t["idle"])


def delete(path):
    def unlock(func, p, _):  # a read-only folder inside
        os.chmod(os.path.dirname(p), 0o700)
        if not os.path.islink(p):
            os.chmod(p, 0o700)
        func(p)
    shutil.rmtree(path, onerror=unlock)


def remove(tree, folder, number):
    """Move the folder into the worktree's git dir (one step, same disk), check once more, then delete or put it back."""
    aside = "%s/%s%d-%d" % (git_dir(tree), ASIDE, os.getpid(), number)
    os.rename(folder, aside)
    back = True
    try:
        back = in_use(tree, open_paths(), aside)
    finally:
        if back and not os.path.exists(folder):
            os.rename(aside, folder)
    if back:
        log("KEPT %s: a process began to use it" % folder)
        return False
    log("REMOVING %s" % folder)
    delete(aside)
    return True


def clean(everything=False):
    """GB removed."""
    os.makedirs(HOME, exist_ok=True)
    lock = open(HOME + "/lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return 0
    before, gone, number = free_gb(), 0, 0
    trees = survey()
    for t in trees:  # an earlier clean was cut off: these had passed every check
        for e in list(os.scandir(git_dir(t["tree"]))):
            if e.name.startswith(ASIDE) and e.is_dir(follow_symlinks=False):
                delete(e.path)
    for t in [t for t in trees if not t["why"]]:
        if not everything and free_gb() >= FULL_ENOUGH_GB:
            break
        try:
            now = inspect(t["tree"], open_paths())  # someone may have come back since the survey
            if now["why"]:
                log("KEPT %s: %s" % (t["tree"], now["why"]))
                continue
            for f in [f for f in t["folders"] if f in now["folders"]]:
                number += 1
                if not remove(t["tree"], f, number):
                    break
                gone += t["sizes"][f]
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            log("ERROR %s: %s" % (t["tree"], e))
    log("CLEANED %.1f GB: %.1f GB free before, %.1f GB after" % (gone, before, free_gb()))
    return gone


def check(may_clean=True):
    free = free_gb()
    if free >= LOW_GB:
        return
    approved, result = os.path.exists(HOME + "/approved"), ""
    if approved and may_clean:
        try:
            result = ", da don %.0f GB do build cu" % clean()
        except Exception as e:
            log("ERROR %s: %s" % (type(e).__name__, e))
            result = ", khong don duoc"
    os.makedirs(HOME, exist_ok=True)
    stamp = HOME + "/notified"
    if os.path.exists(stamp) and time.time() - os.path.getmtime(stamp) < 6 * 3600:
        return
    open(stamp, "w").close()
    log("LOW: %.1f GB free, now %.1f GB, cleaning %s" % (free, free_gb(), ("on" if may_clean else "left to agents") if approved else "not approved yet"))
    if not TEST:
        text = "O cung con %d GB trong%s" % (free_gb(), result)
        subprocess.run(["/usr/bin/osascript", "-e", 'display notification "%s" with title "Disk Guard"' % text], timeout=10)


def show():
    trees = survey()
    for t in trees:
        print("%-6s %5.1f GB  idle %5.1f d  %s%s" % ("keep" if t["why"] else "REMOVE", t["gb"], t["idle"], t["tree"].replace(USER, "~"), "  (%s)" % t["why"] if t["why"] else ""))
    go = [t for t in trees if not t["why"]]
    print("can remove %.1f GB in %d worktrees, keep %.1f GB in %d; %.1f GB free" % (
        sum(t["gb"] for t in go), len(go), sum(t["gb"] for t in trees if t["why"]), len(trees) - len(go), free_gb()))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what not in ("list", "clean", "check", "alert"):
        sys.exit(__doc__)
    {"list": show, "clean": lambda: clean("--all" in sys.argv), "check": check, "alert": lambda: check(False)}[what]()
