// Loaded into every node process an agent starts, through ~/.load-guard/gate.cjs (a stub outside this repo, so a
// branch without this file cannot break node; load-guard.py keeps the stub in place). Test runs wait here, before
// they begin, until load-guard.py says the Mac has memory for them. Everything else passes straight through.
// Any problem in the gate lets the test run: a broken gate must never look like a broken test.
try {
  const [, script = "", ...args] = process.argv;
  const name = script.split("/").pop();
  const has = (...flags) => args.some((a) => flags.includes(a));
  const info = has("--help", "-h", "--version", "-v", "--list", "--listTests", "--showConfig", "--init", "--ui");
  const watching = has("--watch", "-w", "--watchAll", "--watch=true", "--watchAll=true");
  let tool = "";
  if (/^vitest(\.mjs)?$/.test(name)) {
    const other = /^(watch|dev|list|init|bench|typecheck)$/.test(args[0] || "");
    const run = has("run", "--run", "--watch=false") || !process.stdout.isTTY; // without a terminal vitest runs once
    if (!other && !watching && run) tool = "vitest";
  } else if (/^(playwright|cli\.js)$/.test(name) && /playwright/.test(script)) {
    if (args[0] === "test") tool = "playwright";
  } else if (/^jest(\.js)?$/.test(name) && !watching) tool = "jest";

  if (tool && !info && !process.env.LOAD_GATE_HELD && require("worker_threads").isMainThread) {
    const path = require("path");
    const home = process.env.LOAD_GUARD_HOME || path.join(require("os").homedir(), ".load-guard");
    const { status } = require("child_process").spawnSync(
      "/usr/bin/python3",
      [path.join(__dirname, "load-guard.py"), "admit", String(process.pid), tool, ...args],
      { stdio: ["ignore", "ignore", "inherit"], timeout: ((+process.env.LOAD_GATE_WAIT || 90) + 60) * 1000, killSignal: "SIGKILL" },
    );
    process.env.LOAD_GATE_HELD = "1";
    if (status === 75) process.exit(75);
    // A short run that passed really is small; one that broke early says nothing about its size.
    process.on("exit", (code) => {
      try {
        if (code === 0) require("fs").writeFileSync(path.join(home, "passed", String(process.pid)), "");
      } catch {}
    });
  }
} catch {}

// Agents fill the disk while they work, whatever language they build, and unlike a launchd job they may read
// ~/Documents: so any node command of theirs starts the disk check, at most hourly.
try {
  if (!process.env.LOAD_GUARD_ONLY && require("worker_threads").isMainThread) {
    const fs = require("fs");
    const path = require("path");
    const home = process.env.LOAD_GUARD_HOME || path.join(require("os").homedir(), ".load-guard");
    const stamp = path.join(home, "disk-checked");
    const last = fs.statSync(stamp, { throwIfNoEntry: false });
    if (fs.existsSync(home) && !(last && Date.now() - last.mtimeMs < 3600e3)) {
      fs.writeFileSync(stamp, "");
      require("child_process")
        .spawn("/usr/bin/nice", ["-n", "15", "/usr/bin/python3", path.join(__dirname, "disk-guard.py"), "check"], {
          cwd: "/", // standing in a worktree would make that worktree look used
          detached: true,
          stdio: "ignore",
        })
        .on("error", () => {})
        .unref();
    }
  }
} catch {}
