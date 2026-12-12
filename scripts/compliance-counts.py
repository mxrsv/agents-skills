#!/usr/bin/env python3
"""Weekly rule-compliance counts from Claude Code transcripts (spec: docs/specs/2026-11-28-skill-effectiveness.md,
section "Weekly compliance"). Read-only; run by scripts/weekly-maintenance.sh.

    compliance-counts.py [--days 7]

Main sessions only (~/.claude/projects/*/*.jsonl, not subagents) whose first record falls in the window.
  1. Mock sessions without a mock check: a session edits a mock (*.html under mock/ or mocks/, or *mock*.html)
     and runs no check-mock-{shell,css,render} after its last mock edit.
  2. UI sessions without frontend.md: a session edits a UI file (*.tsx, *.jsx, *.css, *.html, *.swift,
     DESIGN.md) and rules/frontend.md was not in context (loaded or read) before the first such edit.
  3. Commits without docs-anchors.sh: a `git commit` command with no docs-anchors.sh run earlier in the session.
     Raw count: the rule only needs the check when a commit moves files or changes documented behaviour.
"""
import argparse
import glob
import json
import os
import re
import time

ROOT = os.path.expanduser("~/.claude/projects")
MOCK = re.compile(r"(^|/)mocks?/[^/]*\.html$|mock[^/]*\.html$", re.I)
UI = re.compile(r"\.(tsx|jsx|css|html|swift)$|(^|/)DESIGN\.md$")
MOCK_CHECK = re.compile(r"check-mock-(shell|css|render)")
COMMIT = re.compile(r"\bgit\b(?:\s+-C\s+\S+)?\s+commit\b")
ANCHORS = re.compile(r"docs-anchors\.sh")
FRONTEND = "rules/frontend.md"


def records(path):
    with open(path, errors="ignore") as fh:
        for line in fh:
            try:
                yield json.loads(line)
            except ValueError:
                continue


def events(path):
    """Ordered (kind, value) pairs: edit/read file paths, bash commands, rule loads."""
    out = []
    first_ts = None
    for rec in records(path):
        first_ts = first_ts or rec.get("timestamp")
        if rec.get("type") == "attachment":
            att = rec.get("attachment") or {}
            if att.get("type") == "nested_memory":
                out.append(("load", att.get("path") or ""))
            elif att.get("type") == "instructions":
                out.extend(("load", f.get("path") or "") for f in att.get("files") or [])
            continue
        if rec.get("type") != "assistant" or rec.get("isSidechain"):
            continue
        for part in (rec.get("message") or {}).get("content") or []:
            if not isinstance(part, dict) or part.get("type") != "tool_use":
                continue
            name, inp = part.get("name"), part.get("input") or {}
            if name in ("Edit", "Write", "MultiEdit"):
                out.append(("edit", inp.get("file_path") or ""))
            elif name == "Read":
                out.append(("read", inp.get("file_path") or ""))
            elif name == "Bash":
                out.append(("bash", inp.get("command") or ""))
    return first_ts, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    days = ap.parse_args().days
    since = time.time() - days * 86400
    cut = time.strftime("%Y-%m-%dT%H:%M", time.gmtime(since))
    mock_s, mock_bad, ui_s, ui_bad, commits, commit_bad = 0, [], 0, [], 0, []
    for path in glob.glob(f"{ROOT}/*/*.jsonl"):
        if os.path.getmtime(path) < since:
            continue
        first_ts, ev = events(path)
        if not first_ts or first_ts < cut:
            continue
        sid = os.path.basename(path)[:8]
        mock_edits = [i for i, (k, v) in enumerate(ev) if k == "edit" and MOCK.search(v)]
        if mock_edits:
            mock_s += 1
            if not any(k == "bash" and MOCK_CHECK.search(v) for k, v in ev[mock_edits[-1]:]):
                mock_bad.append(sid)
        ui_edits = [i for i, (k, v) in enumerate(ev) if k == "edit" and UI.search(v)]
        if ui_edits:
            ui_s += 1
            before = ev[: ui_edits[0]]
            if not any(k in ("load", "read") and v.endswith(FRONTEND) for k, v in before):
                ui_bad.append(sid)
        anchors_seen = False
        for k, v in ev:
            if k != "bash":
                continue
            if ANCHORS.search(v):
                anchors_seen = True
            if COMMIT.search(v):
                commits += 1
                if not anchors_seen:
                    commit_bad.append(sid)

    def line(label, total, bad):
        pct = f"{100 * len(bad) // total}%" if total else "-"
        sample = " ".join(sorted(set(bad))[:5])
        print(f"{label}: {len(bad)}/{total} ({pct}){'  e.g. ' + sample if sample else ''}")

    print(f"window: last {days} days (sessions started after {cut}Z)")
    line("mock sessions without a mock check", mock_s, mock_bad)
    line("UI sessions without frontend.md before the first UI edit", ui_s, ui_bad)
    line("commits without docs-anchors.sh earlier in the session", commits, commit_bad)


if __name__ == "__main__":
    main()
