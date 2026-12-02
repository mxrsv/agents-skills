# Marketing moments

A product repo opts in with one line in its `AGENTS.md` that points here; a repo without that line is skipped, silently. Doc only: nothing checks it.

After a task in an opted-in repo, before the final reply, check whether the work produced one of these moments. Why: the owner has no time to spot them, and an idea said only in chat is lost.

1. Visible in the dev build: a new animation, screen or flow, including work behind a dev switch (it is "in development" until it ships).
2. A real number improved, measured more than once on the owner's machine; note it when you created the load.
3. A tip tied to this product: how it solved a hard problem. Not general knowledge.
4. A metrics milestone (users, downloads, stars, revenue) seen in real data during the task. Never go looking for one.
5. A user's request, or a pain users named, just got built or fixed.
6. Behind the scenes: a trade-off, a cut feature, a rollback, a lesson.
7. A public claim outside the repo (landing page, store listing, an earlier post) that this change made wrong. Warn in the reply; do not log it. Drift in the repo's own docs follows `rules/core/docs.md`.

Refactors, tests, dependency bumps, CI and internal fixes are never moments.

When one qualifies, take the strongest, at most one per task:

- Add `- [ ] YYYY-MM-DD · <repo> · <branch> · <moment> → <format>` at the top of `~/.claude/marketing/moments.md` (create it if missing; git ignores it). Format is one of: demo clip, before/after, in-development post, tip, milestone, you-asked post, story.
- End the reply with one line, in the reply's language: `📣 Marketing: <moment> → logged to ~/.claude/marketing/moments.md; open a new session to work on it.` With more than 15 open items, add the count and ask for a cleanup.
- Do no marketing work in this session: no asset, no draft, no post. Why: it derails the task in hand. Only the owner's explicit ask in this session overrides it.

When nothing qualifies, or the repo has not opted in, write nothing about marketing, not even that you checked or skipped. Why: a "no moment" line on every task is the noise this rule must not add.

A session that works an item follows `house-method.md` from step 1, then ticks the item.
