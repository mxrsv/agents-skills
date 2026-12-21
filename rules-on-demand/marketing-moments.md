# Marketing moments

Owner decision, 2026-12-02. Doc only: nothing checks it.

Opted-in: TinySift (`~/Documents/Development/Personal/tinysift/`, all repos/worktrees). Other repos: skip silently.

- **When:** replies reporting visible work in an opted-in product (commit, push, PR, merge, release or opened dev build), not pure Q&A. Subagents skip; parent judges from reports. Why: chat-only ideas get lost.
- **Counts** (take the strongest, at most one per reply, and never one already in the log):
  1. Visible in the dev build: a new animation, screen or flow, including work behind a dev switch ("in development" until it ships).
  2. A release: a version out to users (update feed, Homebrew, store).
  3. A real number improved, measured >1x on the owner's machine under a reproducible load.
  4. A tip tied to this product: how it solved a hard problem. Not general knowledge.
  5. A metrics milestone (users, downloads, stars, revenue) seen in real data during the task. Never go looking for one.
  6. A user's request, or a pain users named, just got built or fixed.
  7. Behind the scenes: a trade-off, a cut feature, a rollback, a lesson.
- **Never counts:** refactors, tests, CI, dependency bumps, internal fixes, and marketing work itself.
- **Log it:** add `- [ ] YYYY-MM-DD · <repo> · <branch or PR> · <moment> → <format>` at the top of `~/.claude/marketing/moments.md` (create it if missing; it is outside git). Format: demo clip, before/after, in-development post, release post, tip, milestone, you-asked post, story. The log line is part of the commanded task; it needs no ask.
- **Say it:** put `📣 Marketing: <moment> → logged to ~/.claude/marketing/moments.md; open a new session to work on it.` on the line just before the closing next step, in the reply's language. With more than 15 open items, add the count and ask for a cleanup.
- **Do no marketing work in this session** (no asset, draft or post) unless the owner asks for it here. Why: it derails the task in hand.
- A public claim outside the repo (landing page, store listing, an earlier post) that this change made wrong: warn in the reply; do not log it.
- **External content:** the owner is the author. AI researches and proposes topics, must interview the owner for real thoughts and experiences before drafting, and never fabricates stories or claims. The owner publishes and contacts users directly.
- **Nothing counts:** write nothing about marketing, not even that you checked. Why: a "no moment" line on every reply is the noise this rule must not add.
