# Linear tasks

Linear is a coordination record, not proof of execution. Every claimed state must be verifiable against independent evidence. When evidence is unavailable, report unknown rather than assuming success.

- Reach Linear only through `linear` and `~/.claude/scripts/task-claim` (see its `--help`), never an app connector or MCP.
- "Để sau: ..." → add one Backlog issue to the right project. Never add one unasked; propose it.
- Before any work on an issue: `task-claim claim <issue> --agent "<name>" --title "<thread title>"` with `--repo owner/name`, or `--no-pr "<why>"` when no pull request is needed. Any exit but 0: change nothing and tell the owner who holds it and whether that thread still runs. Never take over without the owner's words, even when the holder looks stopped.
- Record each pull request with `task-claim pr`. Finished: `task-claim done` with its evidence. Stopped early: `task-claim release --note`. Never delete a claim comment or set the status by hand.
- One claim covers a thread and its subagents. The parent claims, tells each child not to claim, and closes it.
- "Kiểm bảng" → `task-claim check`, then report every mismatch and unknown. Fix nothing unasked.
- An issue is not required to work: a task the owner gives without one needs no claim. If `task-claim` is missing or cannot reach Linear, say so and do not start work on an issue.
