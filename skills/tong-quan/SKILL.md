---
name: tong-quan
description: Build, refresh and open a private Vietnamese overview of the current repo (TONG-QUAN.html in the primary checkout, hidden from git through .git/info/exclude) from its English AGENTS.md, PRODUCT.md, DESIGN.md, internals docs, active specs and repo rules. Use when the owner says "tổng quan", "tong-quan", "/tong-quan", asks in Vietnamese what a project is, what its rules say or what is in progress, or wants to read project docs in Vietnamese. Regenerates only when a source doc changed. Never commits or pushes the overview.
effort: medium
---

# Tổng quan

The owner rarely reads English project docs. This skill gives one Vietnamese page per repo that is generated, never hand-maintained, so it cannot silently drift. Calling the skill is also how the owner opens the page.

| Decision | Rule |
| --- | --- |
| Location | `<primary checkout>/TONG-QUAN.html`. Worktrees use the primary checkout's copy. |
| Privacy | Listed in `.git/info/exclude` (local only). Never commit, push or `git add -f` it. Never edit the repo `.gitignore` for it. |
| Source of truth | The English docs. The page only restates them with links. Never edit it by hand; fix the English source and regenerate. |
| Freshness | The header stores a hash per source doc. Regenerate only when `state.sh` reports `stale` or `missing`, or the owner asks. |
| Look | Fixed: [`assets/template.html`](assets/template.html) owns all CSS. The body uses only the components below; no inline styles, scripts, emoji or icons. |
| Scope | One repo's own docs and rules. Global rules in `~/.claude` are out of scope. |

## Procedure

`S=~/.claude/skills/tong-quan/scripts/state.sh`

1. Run `bash $S [repo-path]` (default: current directory).
   - `ERROR=not-a-git-repo`, or a `NESTED` block while the start folder is a container of other repos: list those repos, recommend one, and wait for the owner's pick.
   - `STATUS=fresh` and the owner did not ask to rebuild: go to step 6.
2. Run `bash $S --exclude <REPO>`. Stop if it prints `EXCLUDED=no` or a `WARNING`.
3. Read every source listed by `sources()` in the script, plus `git log --oneline -15` for recent work. Read code only to confirm a claim the docs make unclear. For `stale`, read the previous page and the `CHANGED` files to write the "Có gì mới" section.
4. Write the body fragment to `${TMPDIR:-/tmp}/tong-quan-body.html`, then run `bash $S --build ${TMPDIR:-/tmp}/tong-quan-body.html <REPO>`.
5. Run `bash $S --verify <REPO>` and fix every `BROKEN` line. Re-run step 1 and confirm `STATUS=fresh`.
6. Open the page with `~/.claude/scripts/open-in-browser.sh <TARGET>` when the owner is attended (a plain `open` sends `.html` to a non-browser app on this Mac). Report the file link, the status before the run and, when stale, the changed sources. Confirm `git -C <REPO> status --porcelain` does not list `TONG-QUAN.html`.

## Page content

Write in everyday Vietnamese for a tired reader: short sentences, explain a technical term on first use, keep dev words (build, deploy, merge, test) as they are. Keep commands, paths and identifiers verbatim inside `<code>`. Escape `<`, `>` and `&` in text. No em dashes. Every claim ends with a source link; if a source is missing, say so in one line and never fill the gap with guesses.

Sections, in order (omit any with nothing to say). Ids are fixed so the table of contents works:

| id | Title | Content |
| --- | --- | --- |
| `moi` | Có gì mới | Only when regenerating: what changed in the sources since the last version. |
| `la-gi` | Dự án này là gì | What it does, for whom, why it exists, 3 to 5 sentences. |
| `uu-tien` | Ưu tiên và giới hạn | What the product focuses on and deliberately will not do. |
| `cac-phan` | Các phần của repo | Table of main folders or components and how they connect. |
| `lenh` | Lệnh hay dùng | Table of build, test, run and release commands, copied exactly. |
| `luat` | Luật agent đang làm theo | One item per repo-specific rule. Rules that make agents act on their own (ship, merge, deploy, release, delete, migrate) come first, then prohibitions, then requirements. |
| `bay` | Bẫy cần biết | Known traps. |
| `dang-do` | Việc đang dở | Active specs (Status not done or frozen) with what remains. |
| `doc-sau` | Đọc sâu ở đâu | Links to the English sources. |

## Body components

The body is everything inside `<div class="page">`. Links are relative to the repo root (`href="AGENTS.md"`); a browser cannot jump to a line, so name the line in the link text.

```html
<header>
  <h1>TinySift</h1>
  <p class="meta">Tạo ngày 2026-12-18 từ commit <code>c3dfacf</code>. Đừng sửa tay, gọi /tong-quan để tạo lại.</p>
  <p class="private">Chỉ nằm trên máy bro: giấu bằng <code>.git/info/exclude</code>, không commit, không push.</p>
</header>
<nav class="toc" aria-label="Mục lục"><a href="#la-gi">Là gì</a> <!-- one link per section present --></nav>

<section id="la-gi"><details open><summary><h2>Dự án này là gì</h2></summary><div class="body">
  <p>Câu ngắn. <a class="src" href="PRODUCT.md">PRODUCT.md</a></p>
  <ul><li>Một ý. <a class="src" href="AGENTS.md">AGENTS.md dòng 16</a></li></ul>
  <div class="table-wrap"><table><thead><tr><th>Phần</th><th>Làm gì</th></tr></thead><tbody>…</tbody></table></div>
</div></details></section>
```

- `class="new"` on the "Có gì mới" section only. Every section is `<details open>`, so the owner can fold it.
- Optional count after the title: `<span class="count">11 luật</span>` inside `<summary>`.
- Rule tags, always text plus colour: `<span class="tag auto">Tự làm</span>`, `<span class="tag deny">Cấm</span>`, `<span class="tag must">Bắt buộc</span>`.
- Work status tags: `<span class="tag ok">Xong</span>`, `<span class="tag wait">Chờ bro</span>`, `<span class="tag todo">Chưa build</span>`, `<span class="tag must">Đang làm</span>`.
- Secondary text: `<p class="note">`. Closing line: `<footer>Nguồn: …</footer>`.

## Don't

- Don't translate whole documents; summarize what a reader needs to act.
- Don't present inferred behavior as a documented rule; mark it "suy ra từ code".
- Don't change the template from inside a run; propose template changes to the owner.
- Don't create the page anywhere else, and don't add it to a Git commit, even in a docs commit.
