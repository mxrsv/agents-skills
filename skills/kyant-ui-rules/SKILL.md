---
name: kyant-ui-rules
description: Review a UI mock or built UI against the owner's rulebook in `~/.claude/rules/frontend.md`, section by section, and report each broken rule with evidence and the fix. Use when the owner asks to check, review or audit a UI against the rules, before inviting the owner to look at a mock or build, or when a repo has no path-scoped rules loaded. The rules themselves live in `rules/frontend.md`; this skill is only the review.
---

# kyant-ui-rules (review)

The rules are in `~/.claude/rules/frontend.md` (loads by itself when a UI file is read). This skill does not repeat
them; it runs them as a checklist over a finished mock or build.

1. Read `~/.claude/rules/frontend.md` in full. Read the repo's `AGENTS.md` and `DESIGN.md`; where they differ, they win.
2. List the surfaces under review (each page, state, window size, light and dark).
3. Walk sections 1 to 8 per surface. For every rule, mark pass, fail or not applicable. A fail names the element, the
   rule by its bold name, what was seen (screenshot or the file and line) and the smallest fix. No pass without evidence.
4. Walk section 9 (Process) once for the whole piece: shell, drawn or declared states, worst case, owner runtime, open
   it, eye approval.
5. Report fails first, ordered by what the owner sees first. Fix them when the task is a build; in a read-only review,
   change nothing.

Mock review by a fresh agent is skill `mock-review`; a built feature is `build-review`; both start from the same file.
