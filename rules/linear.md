# Linear tasks

Linear is a coordination record, not proof of execution. Verify every claimed state against independent evidence; without it, report unknown, never success. The spec owns requirements, decisions, order and handoff; Linear owns holder and progress. On conflict the spec wins: correct the issue.

Use only `linear` and `~/.claude/scripts/task-claim` (read `--help` first), never a connector or MCP.

Before any repo edit, however small, pass both gates or change nothing. Read-only work needs neither.

1. **Register.** Skip when the owner names an issue. Understand the task read-only; ask what you cannot find out. Then run `task-claim add`, in Vietnamese: it says whether this repo needs an issue and lists existing ones. Owner wants one without a project: `linear issue create`, labelled by repo folder (`.claude`). Same task: use it. Unsure: ask. None: add. An owner command authorizes adding; otherwise propose. "Để sau: ..." → `add --later`, then stop.
2. **Claim.** `task-claim claim`. Any exit but 0: tell the owner who holds it and whether they still run. Never take over without the owner's words. Settle every INCOMPLETE or SPEC line first.

- Record pull requests with `pr`. Before you stop, `done` with evidence or `release --note`. Never delete a claim comment or set the status by hand.
- The parent claims; subagents never do.
- "Kiểm bảng" → `task-claim check`; report every mismatch and unknown, fix nothing.
