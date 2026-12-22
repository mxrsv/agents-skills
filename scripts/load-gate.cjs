// Preloaded into every node process an agent starts (NODE_OPTIONS=--require). Test runs wait here, before
// they begin, until load-guard.py says the Mac has memory for them. Everything else passes straight through.
// Any problem in the gate lets the test run: a broken gate must never look like a broken test.
// Never move or delete this file while NODE_OPTIONS names it: node refuses to start without it.
try {
  const [, script = "", ...args] = process.argv;
  const name = script.split("/").pop();
  const isTest =
    (/^vitest(\.mjs)?$/.test(name) && args.some((a) => a === "run" || a === "--run")) ||
    (/^(playwright|cli\.js)$/.test(name) && /playwright/.test(script) && args[0] === "test") ||
    /^jest(\.js)?$/.test(name);
  if (isTest && !process.env.LOAD_GATE_HELD && require("worker_threads").isMainThread) {
    const guard = require("path").join(__dirname, "load-guard.py");
    const { status } = require("child_process").spawnSync(
      "/usr/bin/python3",
      [guard, "admit", String(process.pid), name, ...args],
      { stdio: ["ignore", "ignore", "inherit"] },
    );
    process.env.LOAD_GATE_HELD = "1";
    if (status === 75) process.exit(75);
  }
} catch {}
