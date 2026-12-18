---
name: tong-quan
description: Build or refresh a private Vietnamese overview of the current repo (TONG-QUAN.md in the primary checkout, hidden from git through .git/info/exclude) from its English AGENTS.md, PRODUCT.md, DESIGN.md, internals docs, active specs and repo rules. Use when the owner says "tổng quan", "tong-quan", "/tong-quan", asks in Vietnamese what a project is, what its rules say or what is in progress, or wants to read project docs in Vietnamese. Regenerates only when a source doc changed. Never commits or pushes the overview.
effort: medium
---

# Tổng quan

The owner rarely reads English project docs. This skill gives one Vietnamese page per repo that is generated, never hand-maintained, so it cannot silently drift.

| Decision | Rule |
| --- | --- |
| Location | `<primary checkout>/TONG-QUAN.md`, next to `README.md`, so opening the repo shows it. Worktrees use the primary checkout's copy. |
| Privacy | Listed in `.git/info/exclude` (local only). Never commit, push or `git add -f` it. Never edit the repo `.gitignore` for it. |
| Source of truth | The English docs. The overview only restates them with links. Never edit it by hand; fix the English source and regenerate. |
| Freshness | The header stores a hash per source doc. Regenerate only when `state.sh` reports `stale` or `missing`, or the owner asks. |
| Scope | One repo's own docs and rules. Global rules in `~/.claude` are out of scope. |

## Procedure

1. Run `bash ~/.claude/skills/tong-quan/scripts/state.sh [repo-path]` (default: current directory).
   - `ERROR=not-a-git-repo` or a `NESTED` block while the start folder is a container of other repos: list those repos, recommend one, and wait for the owner's pick.
   - `STATUS=fresh` and the owner did not ask to rebuild: give the link to `TARGET` and stop.
2. Run `bash ~/.claude/skills/tong-quan/scripts/state.sh --exclude <REPO>`. Stop if it prints `EXCLUDED=no` or a `WARNING`.
3. Read every source the header lists, plus `git log --oneline -15` for recent work. Read code only to confirm a claim the docs make unclear. For `stale`, read the previous `TARGET` and the `CHANGED` files to write the "Có gì mới" section.
4. Write `TARGET` with the `HEADER` block printed by step 1 as the very first lines, then the sections below. Overwrite the whole file.
5. Run `bash ~/.claude/skills/tong-quan/scripts/state.sh --verify <REPO>` and fix every `BROKEN` link. Re-run step 1 and confirm `STATUS=fresh`.
6. Report the link to `TARGET`, the status before the run and, when stale, the changed sources. Confirm `git -C <REPO> status --porcelain` does not list `TONG-QUAN.md`.

## Page content

Write in everyday Vietnamese for a tired reader: short sentences, explain a technical term on first use, keep dev words (build, deploy, merge, test) as they are. Keep commands, paths and identifiers verbatim. Every claim ends with a relative link to its source file (`[PRODUCT.md](PRODUCT.md)`, line anchors welcome). If a source is missing, say so in one line; never fill the gap with guesses.

Sections, in order (omit any with nothing to say):

1. A one-line banner: generated date and commit, "Đừng sửa tay file này, gọi /tong-quan để tạo lại."
2. **Có gì mới** (only when regenerating): what changed in the sources since the last version, one line each.
3. **Dự án này là gì**: what it does, for whom, why it exists, in 3 to 5 sentences.
4. **Ưu tiên và giới hạn**: what the product focuses on and what it deliberately will not do.
5. **Các phần của repo**: a short table of main folders or components and how they connect.
6. **Lệnh hay dùng**: build, test, run and release commands copied exactly.
7. **Luật agent đang làm theo trong repo này**: one line per repo-specific rule. List first the rules that make agents act on their own (ship, merge, deploy, release, delete, migrate) or forbid something, because the owner approved them long ago and may not remember.
8. **Bẫy cần biết**: known traps.
9. **Việc đang dở**: active specs (Status not done or frozen) with what remains, one line each.
10. **Đọc sâu ở đâu**: links to the English sources.

## Don't

- Don't translate whole documents; summarize what a reader needs to act.
- Don't present inferred behavior as a documented rule; mark it "suy ra từ code".
- Don't create the file anywhere else, and don't add it to a Git commit, even in a docs commit.
