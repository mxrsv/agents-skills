#!/usr/bin/python3
"""Keep the disk from filling up with build output that agents leave in git worktrees (owner rule, 2026-12-22).

  disk-guard.py list     what could be removed now, with sizes; removes nothing
  disk-guard.py clean    remove it, longest unused first, until FULL_ENOUGH_GB are free (--all: everything listed)
  disk-guard.py check    below LOW_GB free: clean if ~/.disk-guard/approved exists, then notify. load-guard.py starts
                         it when an agent starts a test run, at most hourly
  disk-guard.py alert    below LOW_GB free: only notify. For launchd, which macOS does not let into ~/Documents

Removes only node_modules, target, .build, .next and .turbo that git ignores, that hold no tracked file, that sit
next to the file they are rebuilt from, inside a linked worktree where nothing changed for IDLE_DAYS and no
process has a file open. Never a main checkout, ~/scratch, ~/.t3/scratch or anything a symlink elsewhere points to.
"""
import os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

E = os.environ.get
USER = os.path.realpath(E("DISK_GUARD_ROOT", os.path.expanduser("~")))
REPOS = [USER + "/Documents/Development", USER + "/Projects"]
KEEP = [USER + "/scratch", USER + "/.t3/scratch"]
HOME, LOG = USER + "/.disk-guard", USER + "/scripts/logs/disk-guard.log"
LOW_GB, FULL_ENOUGH_GB, IDLE_DAYS = 40, 60, 3
SOURCES = {"node_modules": ["package.json"], "target": ["Cargo.toml"], ".build": ["Package.swift"],
           ".next": ["package.json"], ".turbo": ["package.json", "turbo.json"]}


def run(*cmd, ok=(0,)):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=120)
    if r.returncode not in ok:
        raise RuntimeError("%s: exit %d" % (" ".join(cmd[:6]), r.returncode))
    return r.stdout.decode("utf-8", "surrogateescape")


def git(tree, *args, **kw):
    return run("git", "--no-optional-locks", "-C", tree, *args, **kw)


def inside(path, folder):
    return path == folder or path.startswith(folder + "/")


def log(text):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a") as f:
        f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + text + "\n")


def free_gb():
    return shutil.disk_usage(USER).free / 1e9


def worktrees():
    """Linked worktrees of every repo under REPOS; the first entry git lists is the main checkout and is left out."""
    found = set()
    for top in filter(os.path.exists, REPOS):
        os.listdir(top)  # without permission os.walk finds nothing, which would look like nothing to clean
        for path, dirs, files in os.walk(top):
            if ".git" in dirs:
                try:
                    listed = [l[9:] for l in git(path, "worktree", "list", "--porcelain").splitlines() if l.startswith("worktree ")]
                    found |= {os.path.realpath(p) for p in listed[1:] if os.path.isfile(p + "/.git")}
                except RuntimeError:
                    pass
            depth = path[len(top):].count("/")
            dirs[:] = [] if depth >= 5 else [d for d in dirs if d not in SOURCES and not d.startswith(".")]
    return sorted(p for p in found if not any(inside(p, k) for k in KEEP))


def outputs(tree):
    """Build folders in this worktree, and where build folders that are symlinks lead."""
    found, links = [], []
    for path, dirs, files in os.walk(tree):
        for d in [d for d in dirs if d in SOURCES]:
            full = path + "/" + d
            if os.path.islink(full):
                links.append(os.path.realpath(full))
            elif any(s in files for s in SOURCES[d]):
                found.append(full)
        dirs[:] = [d for d in dirs if d not in SOURCES and d != ".git" and not (path != tree and os.path.exists(path + "/" + d + "/.git"))]
    return found, links


def disposable(tree, folder):
    rel = os.path.relpath(folder, tree)
    ignored = git(tree, "check-ignore", "--", rel, ok=(0, 1)).strip()
    return bool(ignored) and not git(tree, "ls-files", "--", rel).strip()


def last_used(tree, folders):
    """Newest change to git state, to any file that is not ignored, or to the top of a build folder."""
    gitdir = git(tree, "rev-parse", "--absolute-git-dir").strip()
    paths = [gitdir + "/" + n for n in ("HEAD", "index", "logs/HEAD")]
    paths += [tree + "/" + f for f in git(tree, "ls-files", "-z", "-co", "--exclude-standard").split("\0") if f]
    for f in folders:
        paths += [f] + [e.path for e in os.scandir(f)]
    newest = 0
    for p in paths:
        try:
            newest = max(newest, os.lstat(p).st_mtime)
        except OSError:
            pass
    return newest


def open_paths():
    # lsof exits 1 when it could not read some process; the lines it did print are still right.
    return {l[1:] for l in run("/usr/sbin/lsof", "-nP", "-w", "-u", str(os.getuid()), "-Fn", ok=(0, 1)).splitlines() if l.startswith("n/")}


def in_use(tree, opened):
    commands = run("/bin/ps", "-Awwxo", "command=")
    return tree + "/" in commands or any(inside(p, tree) for p in opened)


def inspect(tree, opened):
    folders, links = outputs(tree)
    try:
        folders = [f for f in folders if disposable(tree, f)]
        idle = (time.time() - last_used(tree, folders)) / 86400
        why = "" if idle >= IDLE_DAYS else "used %.1f days ago" % idle
        if not why and in_use(tree, opened):
            why = "a process is using it"
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        idle, why = 0, "could not check: %s" % e
    return {"tree": tree, "folders": folders, "links": links, "idle": idle, "why": why}


def size_gb(folder):
    out = subprocess.run(["du", "-xsk", folder], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.split()
    return int(out[0]) * 1024 / 1e9 if out else 0


def survey():
    opened = open_paths()
    if not opened:
        raise RuntimeError("cannot tell which files are open, so nothing is safe to remove")
    with ThreadPoolExecutor(6) as pool:
        trees = list(pool.map(lambda t: inspect(t, opened), worktrees()))
        linked = [l for t in trees for l in t["links"]]
        for t in trees:
            t["folders"] = [f for f in t["folders"] if not any(inside(l, f) or inside(f, l) for l in linked)]
        trees = [t for t in trees if t["folders"]]
        for t, gb in zip(trees, pool.map(lambda t: sum(size_gb(f) for f in t["folders"]), trees)):
            t["gb"] = gb
    return sorted(trees, key=lambda t: -t["idle"])


def clean(everything=False):
    before = free_gb()
    for t in [t for t in survey() if not t["why"]]:
        if not everything and free_gb() >= FULL_ENOUGH_GB:
            break
        now = inspect(t["tree"], open_paths())  # someone may have come back since the survey
        if now["why"]:
            log("SKIPPED %s: %s" % (t["tree"], now["why"]))
            continue
        for f in [f for f in t["folders"] if f in now["folders"]]:
            shutil.rmtree(f, ignore_errors=True)
            log("REMOVED %s%s" % (f, " (partly)" if os.path.exists(f) else ""))
    log("CLEANED: %.1f GB free before, %.1f GB after" % (before, free_gb()))


def check(may_clean=True):
    free = free_gb()
    if free >= LOW_GB:
        return
    approved = os.path.exists(HOME + "/approved")
    if approved and may_clean:
        try:
            clean()
        except Exception as e:
            log("ERROR %s: %s" % (type(e).__name__, e))
    os.makedirs(HOME, exist_ok=True)
    stamp = HOME + "/notified"
    if os.path.exists(stamp) and time.time() - os.path.getmtime(stamp) < 6 * 3600:
        return
    open(stamp, "w").close()
    log("LOW: %.1f GB free, now %.1f GB, cleaning %s" % (free, free_gb(), ("on" if may_clean else "left to agents") if approved else "not approved yet"))
    text = "O cung con %d GB trong" % free_gb() + (", da don do build cu" if approved and may_clean else "")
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
