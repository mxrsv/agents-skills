# Linear tasks

Linear coordinates, proves nothing. Verify claimed states independently, else report unknown. The spec owns requirements, decisions, order and handoff; Linear owns holder and progress.

Use only `linear` and `~/.claude/scripts/task-claim` (read `--help` first), never MCP.

Before any repo edit, however small, pass both gates. Read-only work needs neither.

1. **Register.** Skip when the owner names an issue. Understand the task read-only; ask what stays unclear. Then run `task-claim add`, in Vietnamese; follow its output. One issue per result that can finish alone, never per coding step. Wanted without a project: `linear issue create`, labelled by repo folder (`.claude`). An owner command authorizes adding; otherwise propose. "Để sau: ..." → `add --later`, then stop.
2. **Claim.** Parent only: `task-claim claim`. Any exit but 0: tell the owner who holds it and if they still run. Never take over without the owner's words. Follow its output.

- Record pull requests with `pr`. Before you stop: merged and the owner can try it → `verify`; only time can tell → `watch`; owner ok, or nothing to see → `done`; unfinished → `release --note`. Relay its report. Never delete a claim comment or set the status by hand.
- Other work found mid-task, or scope growth: never widen the issue. Propose an `add --later` in that message; run on approval.
- "Kiểm bảng" → `task-claim check`; report all, fix nothing.
