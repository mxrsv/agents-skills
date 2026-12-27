#!/usr/bin/python3
"""Keep the disk from filling up with build output that agents leave in git worktrees (owner rule, 2026-12-22).

  disk-guard.py list     what could be removed now, with sizes; removes nothing
  disk-guard.py clean    remove it, longest unused first, until FULL_ENOUGH_GB are free (--all: everything listed).
                         Needs ~/.disk-guard/approved, or --owner-said-yes for this one run
  disk-guard.py check    clean what is finished, and below LOW_GB free also what is idle, if ~/.disk-guard/approved
                         exists; then notify. load-gate.cjs starts it when an agent runs any node command, at most hourly
  disk-guard.py alert    below LOW_GB free: only notify. For launchd, which macOS does not let into ~/Documents

Removes only node_modules, target, .build and .next that carry the mark of the tool that made them, that git
ignores, that hold no tracked file, key pair or other repo, and nothing near the top that looks made by hand (in target
and .build: any name the tool does not make). The worktree must be linked, unlocked, hold no other repo, have no change, agent transcript or test run
for IDLE_DAYS (LOW_IDLE_DAYS when under LOW_GB are free), and no process may use it. A finished worktree waits only
FINISHED_IDLE_DAYS, however much is free: its pull request is merged at this very commit, no other is open for the
branch and nothing is uncommitted; on no branch, the one that pull request came from counts. Never a main checkout, ~/scratch, ~/.t3/scratch or what a symlink in any of
these places leads to. When a check fails or cannot be made, the folder stays. A worktree's folders are first moved
aside together and checked again, so nothing is half deleted.
Claude's virtual machine holds every shared folder open; that counts as use only while it runs something (vm_is_idle).
Below LOW_GB, when the worktrees were not enough, the caches in CACHES go too, if unused for LOW_IDLE_DAYS and their tool
is not running.
Not seen: scripts that import from another worktree by path, and edits to packages under .build/checkouts.
"""
import calendar, collections, datetime, fcntl, json, os, re, shutil, signal, stat, subprocess, sys, time, unicodedata
from concurrent.futures import ThreadPoolExecutor

E = os.environ.get
TEST = bool(E("DISK_GUARD_ROOT"))
USER = os.path.realpath(E("DISK_GUARD_ROOT", os.path.expanduser("~")))
REPOS = [USER + "/Documents/Development", USER + "/Projects"]
KEEP = [os.path.realpath(USER + p) for p in ("/scratch", "/.t3/scratch")]
HOME, LOG = USER + "/.disk-guard", USER + "/scripts/logs/disk-guard.log"
VM_BUNDLE = "/Claude/vm_bundles/claudevm.bundle/"
VM_LOG, VM_HOST_LOG = (USER + "/Library/Logs/Claude/" + n for n in ("coworkd.log", "cowork_vm_swift.log"))
LOW_GB, FULL_ENOUGH_GB, IDLE_DAYS = 40, 60, 3
LOW_IDLE_DAYS = 3 / 24  # owner, 2026-12-27: with one day it freed nothing at 18 GB free, because agents had used every worktree that day
FINISHED_IDLE_DAYS = 1 / 24
TIGHT_GB = 20  # only for the wording of the alert
idle_limit = IDLE_DAYS  # set by survey() for the whole run
# folder: what it is rebuilt from (beside it), and what only its tool puts inside
KINDS = {
    "node_modules": (["package.json"], [".bin", ".package-lock.json", ".modules.yaml", ".bun", ".yarn-integrity", ".yarn-state.yml"]),
    "target": (["Cargo.toml"], ["CACHEDIR.TAG", ".rustc_info.json"]),
    ".build": (["Package.swift"], ["workspace-state.json", "build.db"]),
    ".next": (["package.json"], ["BUILD_ID", "build-manifest.json", "trace"]),
}
# What the tools put at the top of these folders; any other name may be someone's own file, so the folder stays.
USUAL = {
    "target": r"debug|release|clippy|nextest|flycheck\d*|rust-analyzer|CACHEDIR\.TAG|\.rustc_info\.json"
              r"|\.rustdoc_fingerprint\.json|\.cargo-lock|\.DS_Store|(?:aarch64|arm64\w*|armv\d\w*|x86_64\w*|i686|riscv\w*|thumb\w*|wasm32)-[a-z0-9_-]+",
    ".build": r"debug|release|out|checkouts|repositories|artifacts|plugins|registry|index-build|prebuilts|CACHEDIR\.TAG|manifest\.(?:pif|db)"
              r"|build\.db|workspace-state\.json|plugin-tools\.yaml|(?:debug|release)\.yaml|\.lock|\.buildSystem_\w+|\.DS_Store|[^/]+\.app|(?:arm64\w*|x86_64)-apple-[a-z0-9.]+",
}
BY_HAND = re.compile(r"(?!swift-version--[0-9A-F]+\.txt$).*\.(?:md|markdown|txt|rtf|pdf|csv|docx?|xlsx?|png|jpe?g|gif|webp|heic|svg|psd|fig|mov|mp4|sqlite3?|p8|p12|pem|key|env)|\.env.*|wallet.*", re.I)
BY_HAND_DEPTH = {"target": 3, ".build": 3, ".next": 1}  # deeper down the tools write such files themselves
ASIDE = "disk-guard-aside-"
# Caches a tool fills again by itself: what only that tool puts inside, and the commands that use it.
CACHES = {
    "/.cache/cargo-target/debug": (".fingerprint", r"(?:\S*/)?(?:cargo|rustc)(?:\s|$)"),
    "/.cache/cargo-target/release": (".fingerprint", r"(?:\S*/)?(?:cargo|rustc)(?:\s|$)"),
    "/Library/Caches/go-build": ("00", r"(?:\S*/)?go(?:\s|$)"),
    "/.npm/_cacache": ("content-v2", r"(?:\S*node\s+)?(?:\S*/)?(?:npx(?:-cli\.js)?|npm(?:-cli\.js)?\s+(?:.*\s)?(?:i|install|ci|add|update|up|exec|x|create|init|cache))(?:\s|$)"),
}
SKIPPED = []  # repos git could not answer for


def run(*cmd, ok=(0,)):
    # Git variables of a calling hook would point every check at another repo; forced colour would garble gh's answer.
    env = dict({k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k not in ("CLICOLOR_FORCE", "GH_FORCE_TTY")}, LC_ALL="en_US.UTF-8")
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
    """(linked worktrees that may be cleaned, main checkouts, every checkout). Raises when git answers for no repo."""
    linked, mains, barred, every = set(), set(), set(), set()
    del SKIPPED[:]
    for top in filter(os.path.exists, REPOS):
        os.listdir(top)  # without permission os.walk finds nothing, which would look like nothing to clean
        for path, dirs, files in os.walk(top):
            if ".git" in dirs:
                mains.add(path)
                try:
                    blocks = [b.splitlines() for b in git(path, "worktree", "list", "--porcelain").split("\n\n") if b.strip()]
                    for i, b in enumerate(blocks):
                        tree = os.path.realpath(b[0][9:])
                        every.add(tree)
                        # With a bare repo no checkout is marked as the main one.
                        if i == 0 or "bare" in blocks[0] or any(l.split()[0] in ("locked", "prunable") for l in b[1:] if l):
                            barred.add(norm(tree))
                        elif os.path.isfile(tree + "/.git"):
                            linked.add(tree)
                except (RuntimeError, IndexError, subprocess.TimeoutExpired) as e:
                    SKIPPED.append(path)
                    log("ERROR skipped repo %s: %s" % (path, e))
            depth = path[len(top):].count("/")
            dirs[:] = [] if depth >= 5 else [d for d in dirs if d not in KINDS and not d.startswith(".")]
    if SKIPPED and len(SKIPPED) == len(mains):
        raise RuntimeError("git failed for every repo")
    return sorted(t for t in linked if norm(t) not in barred and not any(inside(t, k) for k in KEEP)), sorted(mains), every


def outputs(tree, into_repos=False):
    """Build folders in this worktree, where its symlinks lead (not those inside build folders), other repos inside it,
    and folders with a build name but without the mark."""
    found, links, repos, unmarked = [], [], [], []
    for path, dirs, files in os.walk(tree):
        if path != tree and (".git" in dirs or ".git" in files) and not into_repos:
            repos.append(path)
            dirs[:] = []
            continue
        links += [os.path.realpath(path + "/" + n) for n in dirs + files if os.path.islink(path + "/" + n)]
        for d in [d for d in dirs if d in KINDS and not os.path.islink(path + "/" + d)]:
            full, (sources, marks) = path + "/" + d, KINDS[d]
            marked = any(s in files for s in sources) and any(os.path.exists(full + "/" + m) for m in marks)
            (found if marked else unmarked).append(full)
        dirs[:] = [d for d in dirs if d not in KINDS and d != ".git"]
    return found, links, repos, unmarked


def look_through(folder):
    """(newest change anywhere in it, why it must stay or "", whether another repo lives in it)."""
    newest, why, repo, kind = os.lstat(folder).st_mtime, "", False, os.path.basename(folder)
    for n in os.listdir(folder):
        full, usual = folder + "/" + n, USUAL.get(kind)
        plain = not os.path.isdir(full)
        empty = kind == "target" and os.path.isdir(full) and not os.path.islink(full) and not os.listdir(full)  # cargo leaves tmp
        output = kind == "target" and plain and n.endswith(".log")  # what a build printed
        if (usual and not empty and not output and not re.fullmatch(usual, n) or kind == "node_modules" and plain and not n.startswith(".")
                or n.endswith(".app") and not os.path.exists(full + "/Contents/Info.plist") or plain and re.search(r"-(?:apple|linux|unknown|pc)", n)):
            why = "%s holds %s, which its tool did not make" % (kind, n)
    fetched = (folder + "/checkouts/", folder + "/repositories/") if folder.endswith("/.build") else ()
    stack = [folder]
    while stack:
        path = stack.pop()
        level = path[len(folder):].count("/") + 1
        watch = level <= BY_HAND_DEPTH.get(kind, 0) and not re.search(r"\.(?:app|bundle|framework|xcframework)(?:/|$)", path[len(folder):])
        with os.scandir(path) as entries:
            names = set()
            for e in entries:
                names.add(e.name)
                if e.name.endswith("-keypair.json"):
                    why = "holds a key pair"
                elif watch and BY_HAND.fullmatch(e.name) and not (path + "/").startswith(fetched or ("\0",)):
                    why = "%s holds %s, which looks made by hand" % (kind, e.name)
                newest = max(newest, e.stat(follow_symlinks=False).st_mtime)
                if e.is_dir(follow_symlinks=False):
                    stack.append(e.path)
        if (".git" in names or {"HEAD", "objects", "refs"} <= names) and not (path + "/").startswith(fetched or ("\0",)):
            repo = True
    return newest, why, repo


def disposable(tree, folder):
    rel = os.path.relpath(folder, tree)
    ignored = git(tree, "check-ignore", "--", rel, ok=(0, 1)).strip()
    return bool(ignored) and not git(tree, "ls-files", "--", ":(icase,literal)" + rel).strip()


def last_used(tree, every=()):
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
        if time.time() - os.path.getmtime(USER + "/.load-guard/state.bad") < IDLE_DAYS * 86400:
            raise RuntimeError("load-guard lost its record of test runs")
    except FileNotFoundError:
        pass
    except (ValueError, AttributeError, TypeError) as e:
        raise RuntimeError("load-guard state is unreadable: %s" % e)
    if time.time() - newest > FINISHED_IDLE_DAYS * 86400 and os.path.isdir(chats):  # slow, so only when nothing else shows use
        newest = max(newest, last_mentioned(tree, every))
    return newest


def last_mentioned(tree, every=()):
    """When an agent, wherever its session was opened, last ran something in this worktree or stood in it. Commands may
    name it by a relative path, so its folder name is enough, or the last two when another checkout has the same name."""
    parent, base = os.path.split(tree)
    shared = sum(os.path.basename(o) == base for o in every) > 1
    chats, recent, name = USER + "/.claude/projects", [], "/%s/%s" % (os.path.basename(parent), base) if shared else "/" + base
    whole = re.compile(re.escape(name) + r"(?![\w.-])")
    beside = '"cwd":"%s"' % parent  # from here the bare name is a path
    def unreadable(e):  # a folder that cannot be read may hold the very session
        raise e
    for path, _, files in os.walk(chats, onerror=unreadable):
        for f in (path + "/" + f for f in files if f.endswith(".jsonl")):
            try:
                info = os.lstat(f)
                if stat.S_ISREG(info.st_mode) and time.time() - info.st_mtime < IDLE_DAYS * 86400:
                    recent.append(f)
            except FileNotFoundError:  # a session was just removed
                pass
    newest = 0
    for i in range(0, len(recent), 200):
        with subprocess.Popen(["/usr/bin/grep", "-hF", "-e", name, "-e", beside, "--", *recent[i:i + 200]], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as grep:
            for line in grep.stdout:  # one by one: together they can fill a gigabyte
                line = line.decode("utf-8", "surrogateescape")
                # What tools printed does not count: "git worktree list" names every worktree.
                if '"type":"assistant"' in line and (whole.search(line) or beside in line and base in line) or '"cwd":"%s' % tree in line:
                    for t in re.findall(r'"timestamp":"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)', line)[-1:]:
                        newest = max(newest, datetime.datetime.fromisoformat(t + "+00:00").timestamp())
        if grep.returncode > 1 or grep.returncode < 0:
            raise RuntimeError("could not read the agent transcripts")
    return newest


def finished(tree):
    """Whether GitHub merged this worktree's branch at the commit it is on, with nothing uncommitted. No answer: no.
    On no branch, the branch is the one the merged pull request came from."""
    try:
        branch = git(tree, "symbolic-ref", "-q", "--short", "HEAD", ok=(0, 1)).strip()
        origin = git(tree, "remote", "get-url", "origin", ok=(0, 2)).strip()
        repo = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", origin)
        rebasing = any(os.path.exists(git_dir(tree) + "/rebase-" + n) for n in ("merge", "apply"))
        if not repo or rebasing or git(tree, "status", "--porcelain").strip():
            return False
        gh, head = shutil.which("gh") or "/opt/homebrew/bin/gh", git(tree, "rev-parse", "HEAD").strip()
        branches = {branch}
        if not branch:
            known = json.loads(run(gh, "api", "repos/%s/commits/%s/pulls" % (repo[1], head), ok=(0, 1)))
            if isinstance(known, dict) and known["message"].startswith("No commit found"):  # never pushed
                return False
            if any(p["state"] == "open" for p in known):
                return False
            branches = {p["head"]["ref"] for p in known if p["merged_at"] and p["head"]["sha"] == head}
        prs = [p for b in branches for p in json.loads(run(gh, "pr", "list", "-R", repo[1], "--head", b, "--state", "all", "--limit", "200", "--json", "state,headRefOid"))]
        merged = any(p["state"] == "MERGED" and p["headRefOid"] == head for p in prs) and not any(p["state"] == "OPEN" for p in prs)
        return merged and git(tree, "rev-parse", "HEAD").strip() == head  # a commit may have come while GitHub answered
    except (RuntimeError, OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
        log("ERROR could not ask whether %s is merged: %s" % (tree, e))
        return False


def git_dir(tree):
    path = git(tree, "rev-parse", "--absolute-git-dir").strip()
    if "/worktrees/" not in path:
        raise RuntimeError("not a linked worktree")
    return path


def vm_is_idle(pid):
    """Whether Claude's virtual machine has run nothing for an hour. It shares the project folders and keeps every folder
    it once looked at open until it stops, so an open folder says nothing about use. Its log names a cgroup for each
    command, once made and once cleaned up; the Mac keeps its own list of what it started. Anything unclear counts as busy."""
    try:
        started, name = re.fullmatch(r"(\w+ +\w+ +\d+ +[\d:]+ +\d{4}) +(.*)", run("/bin/ps", "-o", "lstart=,comm=", "-p", pid).strip()).groups()
        started = time.mktime(time.strptime(started, "%a %b %d %H:%M:%S %Y"))
        if not name.endswith("/com.apple.Virtualization.VirtualMachine") or time.time() - max(map(os.path.getmtime, (VM_LOG, VM_HOST_LOG))) < FINISHED_IDLE_DAYS * 86400:
            return False  # the times of the files, because the clock inside the machine stops while the Mac sleeps
        with open(VM_LOG, errors="replace") as f:
            text = re.sub(r"\[KERNEL\] ?", "", f.read())  # it is also put in the middle of words
        with open(VM_HOST_LOG, errors="replace") as f:
            spawned = re.findall(r"^\[VM\] (\S+ \S+) \[info\] Process spawned: id=(\S+)", f.read(), re.M)
        start, up = None, 0  # since the last start: there the seconds the machine has been up begin again
        for m in re.finditer(r"^\[ *(\d+\.\d+)\]", text, re.M):
            if float(m[1]) < 1 and (start is None or up > 5):
                start = m.start()
            up = float(m[1])
        if start is None:
            return False  # the log was cut off, so a command from before may still run
        text = text[start:]
        made = re.findall(r"(\d{4}/\d\d/\d\d \d\d:\d\d:\d\d) \[cgroup\] created cgroup \S*/coworkd/(\S+)", text)
        if not any(calendar.timegm(time.strptime(at, "%Y/%m/%d %H:%M:%S")) >= started - 60 for at, _ in made):
            return False
        logger = re.findall(r"\[logger\] (.*)", text)
        if logger and logger[-1].startswith("not copying"):
            return False
        gone = collections.Counter(re.findall(r"\[cgroup\] cleaned up cgroup (\S+)", text))
        named = re.findall(r"\[process:([^\]\s]+)\]", text) + re.findall(r"spare sandbox (\S+)", text)
        named += [i for at, i in spawned if time.mktime(time.strptime(at, "%Y-%m-%d %H:%M:%S")) >= started - 5]
        return all(gone[i] for i in named) and all(gone[i] >= n for i, n in collections.Counter(i for _, i in made).items())
    except (AttributeError, ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as e:
        log("ERROR could not tell what the virtual machine does: %s" % e)
        return False


def open_paths():
    # lsof exits 1 when it could not read some process; the lines it did print are still right.
    lines = run("/usr/sbin/lsof", "-nP", "-w", "-u", str(os.getuid()), "-Fpn", ok=(0, 1)).splitlines()
    held, pid = {}, ""
    for l in lines:
        if l.startswith("p"):
            pid = l[1:]
        elif l.startswith("n/"):
            held.setdefault(pid, set()).add(l[1:])
    found = {p for pid, paths in held.items() if not (any(VM_BUNDLE in p for p in paths) and vm_is_idle(pid)) for p in paths}
    running = len(run("/bin/ps", "-U", str(os.getuid()), "-o", "pid=").split())
    if not found or sum(l.startswith("p") for l in lines) < running / 2:  # in a sandbox lsof sees only a few processes
        raise RuntimeError("cannot tell which files are open")
    return found


def in_use(tree, opened, aside=()):
    commands = norm(run("/bin/ps", "-Awwxo", "command="))
    return bool(re.search(re.escape(norm(tree)) + r"(?![\w.-])", commands)) or any(inside(p, t) for p in opened for t in (tree, *aside))


def inspect(tree, opened, every=()):
    folders, links, idle, odd, done, limit = [], [], 0, {}, False, idle_limit
    try:
        folders, links, repos, unmarked = outputs(tree)
        if not folders:  # nothing to clean, so the slow questions need no answer
            return {"tree": tree, "folders": [], "links": links, "idle": 0, "why": "", "odd": {}, "finished": False}
        idle = (time.time() - last_used(tree, every)) / 86400
        if idle >= FINISHED_IDLE_DAYS and finished(tree):
            done, limit = True, FINISHED_IDLE_DAYS
        why = "another repo lives inside it" if repos or any(inside(o, tree) and norm(o) != norm(tree) for o in every) else "used %.1f days ago" % idle if idle < limit else ""
        if not why:
            folders = [f for f in folders if disposable(tree, f)]
            seen = {f: look_through(f) for f in folders}
            odd = {f: seen[f][1] for f in folders if seen[f][1]}
            if any(s[2] for s in seen.values()) or any(look_through(u)[2] for u in unmarked):
                raise RuntimeError("another repo lives inside a build folder")
            folders = [f for f in folders if f not in odd]
            idle = min([idle] + [(time.time() - seen[f][0]) / 86400 for f in folders])
            why = "built %.1f days ago" % idle if idle < limit else "a process is using it" if in_use(tree, opened) else ""
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        why = "could not check: %s" % e
    return {"tree": tree, "folders": folders, "links": links, "idle": idle, "why": why, "odd": odd, "finished": done}


def size_gb(folder):
    out = subprocess.run(["du", "-xsk", folder], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.split()
    return int(out[0]) * 1024 / 1e9 if out else 0


def links_of(place):
    """Where the symlinks of a place that is never cleaned lead; scratch folders also through the repos in them."""
    return outputs(place, into_repos=place in KEEP)[1] if os.path.isdir(place) else []


def free_of_links(tree, folders, links):
    """The folders no link from outside leads into, or to a folder of this worktree that holds them."""
    targets = [l for l in links if inside(l, tree)]
    return [f for f in folders if not any(inside(l, f) or inside(f, l) for l in targets)]


def survey():
    global idle_limit
    idle_limit = LOW_IDLE_DAYS if free_gb() < LOW_GB else IDLE_DAYS
    opened = open_paths()
    linked, mains, every = find_worktrees()
    with ThreadPoolExecutor(6) as pool:
        fixed = sorted(set(mains) | set(KEEP) | (every - set(linked)))
        elsewhere = pool.map(links_of, fixed)
        trees = list(pool.map(lambda t: inspect(t, opened, every), linked))
        outside = {l for links in elsewhere for l in links}
        for t in trees:  # a link counts when it leads into the folder, or to a folder of this worktree that holds it
            t["folders"] = free_of_links(t["tree"], t["folders"], outside.union(*[o["links"] for o in trees if o is not t]))
            t["every"], t["places"] = every, sorted(set(fixed) | (set(linked) - {t["tree"]}))
        trees = [t for t in trees if t["folders"] or t["odd"]]
        for t, gb in zip(trees, pool.map(lambda t: [size_gb(f) for f in t["folders"]], trees)):
            t["sizes"], t["gb"] = dict(zip(t["folders"], gb)), sum(gb)
    return sorted(trees, key=lambda t: (not t["finished"], -t["idle"]))


def delete(path):
    def unlock(func, p, _):  # a read-only folder inside
        os.chmod(os.path.dirname(p), 0o700)
        if os.path.isdir(p) and not os.path.islink(p):  # never a file: a hard link elsewhere would change with it
            os.chmod(p, 0o700)
        if func in (os.unlink, os.rmdir):
            func(p)
        else:  # it could not be opened to look inside
            shutil.rmtree(p)
    shutil.rmtree(path, onerror=unlock)


def remove(tree, folders):
    """Move the folders into the worktree's git dir (one step each, same disk), check once more, then delete all or
    put all back. Returns the folders removed."""
    base, moved, back = "%s/%s%d-" % (git_dir(tree), ASIDE, time.time_ns()), [], True
    with open(base + "from.json", "w") as f:  # while this exists, the folders belong back in their places
        json.dump({base + str(i): f for i, f in enumerate(folders)}, f)
    try:
        for i, f in enumerate(folders):
            os.rename(f, base + str(i))
            moved.append((f, base + str(i)))
        back = in_use(tree, open_paths(), [m[1] for m in moved])
    finally:
        if back:
            for f, aside in moved:
                if os.path.lexists(f):  # someone built a new one in this very moment; a later clean removes the old
                    log("LOST %s: it was made anew while it was being checked" % f)
                else:
                    try:
                        os.rename(aside, f)
                    except OSError as e:  # the next clean tries again
                        log("ERROR could not put back %s: %s" % (f, e))
            if not any(os.path.exists(aside) for _, aside in moved):
                os.unlink(base + "from.json")
    if back:
        log("KEPT %s: a process began to use it" % tree)
        return []
    os.unlink(base + "from.json")
    for f, aside in moved:
        log("REMOVING %s" % f)
        delete(aside)
    return folders


def leftovers(tree):
    """Build folders that a clean which was cut off left aside: put back unless they had passed the last check."""
    entries = [e for e in os.scandir(git_dir(tree)) if e.name.startswith(ASIDE)]
    for e in [e for e in entries if e.name.endswith("from.json")]:
        with open(e.path) as f:
            places = json.load(f)
        for aside, place in places.items():
            if os.path.isdir(aside) and not os.path.lexists(place) and os.path.isdir(os.path.dirname(place)):
                os.rename(aside, place)
                log("PUT BACK %s" % place)
        os.unlink(e.path)
    for e in [e for e in entries if os.path.isdir(e.path)]:
        if in_use(e.path, open_paths()):
            log("KEPT leftover %s: a process is using it" % e.path)
            continue
        log("REMOVING leftover %s" % e.path)
        delete(e.path)


def cache_busy(path, tool, opened):
    commands = run("/bin/ps", "-Awwxo", "command=")
    return bool(re.search("^" + tool, commands, re.M)) or in_use(path, opened)


def caches():
    """(cache, its tool's commands, idle days, why it stays or "") for each one there is."""
    found = []
    for rel, (mark, tool) in CACHES.items():
        path, why, newest = USER + rel, "", 0
        if not os.path.isdir(path + "/" + mark):
            continue
        try:
            if os.path.realpath(path) != path:
                why = "a link leads to it"
            elif any(BY_HAND.fullmatch(n) for n in os.listdir(path)):
                why = "holds a file that looks made by hand"
            else:
                for d, _, files in os.walk(path):
                    newest = max([newest, os.lstat(d).st_mtime] + [os.lstat(d + "/" + f).st_mtime for f in files])
                if time.time() - newest < LOW_IDLE_DAYS * 86400:
                    why = "used %.1f days ago" % ((time.time() - newest) / 86400)
                elif cache_busy(path, tool, open_paths()):
                    why = "a process is using it"
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:  # also a file that went away: its tool is at work
            why = "could not check: %s" % e
        found.append((path, tool, (time.time() - newest) / 86400 if newest else 0, why))
    return found


def clean_caches(everything):
    """GB removed. A cache is first moved aside and checked again, so its tool never loses it half-way."""
    gone = 0
    for rel, (mark, tool) in CACHES.items():  # a clean that was cut off
        parent = os.path.dirname(USER + rel)
        for n in os.listdir(parent) if os.path.isdir(parent) else []:
            if n.startswith(ASIDE) and os.path.isdir(parent + "/" + n + "/" + mark) and not cache_busy(parent + "/" + n, tool, open_paths()):
                log("REMOVING leftover %s/%s" % (parent, n))
                delete(parent + "/" + n)
    for path, tool, _, why in caches() if everything or free_gb() < LOW_GB else []:
        if why or not everything and free_gb() >= LOW_GB:
            continue
        gb, aside = size_gb(path), "%s/%s%d" % (os.path.dirname(path), ASIDE, time.time_ns())
        os.rename(path, aside)
        busy = True
        try:
            busy = cache_busy(aside, tool, open_paths())
        finally:
            if busy and not os.path.lexists(path):
                os.rename(aside, path)
        if busy:
            log("KEPT %s: a process began to use it" % path)
            continue
        log("REMOVING %s" % path)
        delete(aside)
        gone += gb
    return gone


def clean(everything=False, only_finished=False):
    """(GB removed, how many worktrees or repos failed). Raises when nothing could be looked at."""
    os.makedirs(HOME, exist_ok=True)
    lock = open(HOME + "/lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return 0, 0
    before, gone, failed = free_gb(), 0, 0
    for tree in find_worktrees()[0]:
        try:
            leftovers(tree)
        except Exception as e:
            failed += 1
            log("ERROR leftover in %s: %s" % (tree, e))
    trees = survey()
    failed += len(SKIPPED)
    for t in [t for t in trees if not t["why"] and t["folders"]]:
        # A finished worktree always goes; one used in the last three days only until the danger zone is left.
        if not t["finished"] and (only_finished or not everything and free_gb() >= (FULL_ENOUGH_GB if t["idle"] >= IDLE_DAYS else LOW_GB)):
            break
        try:
            now = inspect(t["tree"], open_paths(), t["every"])  # someone may have come back since the survey
            if now["why"] or t["finished"] and not now["finished"]:
                log("KEPT %s: %s" % (t["tree"], now["why"] or "no longer merged"))
                continue
            with ThreadPoolExecutor(6) as pool:  # and someone may have made a link to it
                links = {l for found in pool.map(links_of, t["places"]) for l in found}
            folders = free_of_links(t["tree"], [f for f in t["folders"] if f in now["folders"]], links)
            try:
                remove(t["tree"], folders)
            finally:
                gone += sum(t["sizes"][f] for f in folders if not os.path.lexists(f))
        except Exception as e:
            failed += 1
            log("ERROR %s: %s" % (t["tree"], e))
    if not only_finished:
        try:
            gone += clean_caches(everything)
        except Exception as e:
            failed += 1
            log("ERROR caches: %s" % e)
    log("CLEANED %.1f GB: %.1f GB free before, %.1f GB after" % (gone, before, free_gb()))
    return gone, failed


def notify(about, text, always=False):
    """At most one message per subject in six hours, unless always."""
    stamp = HOME + "/notified-" + about
    if not always and os.path.exists(stamp) and time.time() - os.path.getmtime(stamp) < 6 * 3600:
        return
    os.makedirs(HOME, exist_ok=True)
    open(stamp, "w").close()
    shown = TEST or subprocess.run(["/usr/bin/osascript", "-e", 'display notification "%s" with title "Disk Guard"' % text], timeout=10).returncode == 0
    log(("TOLD OWNER: " if shown else "ERROR could not show: ") + text)


def rearm(*subjects):
    """The danger is over: the next time is told at once, not after six hours."""
    for about in subjects:
        if os.path.exists(HOME + "/notified-" + about):
            os.unlink(HOME + "/notified-" + about)


def approved():
    return os.path.exists(HOME + "/approved")


def check(may_clean=True):
    if free_gb() >= LOW_GB:
        rearm("low", "tight")
    if approved() and may_clean:
        try:
            gone, failed = clean(only_finished=free_gb() >= LOW_GB)
            if gone >= 0.5:
                notify("cleaned", "Da don %.0f GB do build cu, con %d GB trong" % (gone, free_gb()), always=True)
            if failed:
                notify("failed", "Co %d cho khong don duoc, nho Claude xem log disk-guard" % failed)
        except Exception as e:
            log("ERROR %s: %s" % (type(e).__name__, e))
            notify("failed", "Khong don duoc o cung, nho Claude xem log disk-guard")
    free = free_gb()
    if free < TIGHT_GB:
        notify("tight", "GAP: o cung chi con %d GB trong" % free)
    elif free < LOW_GB:
        rearm("tight")
        notify("low", "O cung chi con %d GB trong" % free)


def show():
    trees = survey()
    for t in trees:
        t["why"] = t["why"] or ("" if t["folders"] else next(iter(t["odd"].values())))
        print("%-6s %5.1f GB  idle %5.1f d  %s%s" % ("keep" if t["why"] else "REMOVE", t["gb"], t["idle"], t["tree"].replace(USER, "~"), "  (%s)" % t["why"] if t["why"] else "  (merged)" if t["finished"] else ""))
    go = [t for t in trees if not t["why"]]
    print("can remove %.1f GB in %d worktrees, keep %.1f GB in %d; %.1f GB free" % (
        sum(t["gb"] for t in go), len(go), sum(t["gb"] for t in trees if t["why"]), len(trees) - len(go), free_gb()))
    for path, _, idle, why in caches():
        print("%-6s %5.1f GB  idle %5.1f d  %s  (cache, goes below %d GB free%s)" % ("keep" if why or free_gb() >= LOW_GB else "REMOVE", size_gb(path), idle, path.replace(USER, "~"), LOW_GB, "; " + why if why else ""))
    for repo in SKIPPED:
        print("NOT CHECKED, git failed: " + repo)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what not in ("list", "clean", "check", "alert"):
        sys.exit(__doc__)
    if what == "clean" and not approved() and "--owner-said-yes" not in sys.argv:
        sys.exit("The owner has not approved cleaning. Ask first; then pass --owner-said-yes for one run.")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # so that folders set aside are put back
    {"list": show, "clean": lambda: clean("--all" in sys.argv), "check": check, "alert": lambda: check(False)}[what]()
