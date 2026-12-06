# Communication

Owner decision, 2026-12-03. Reply voice, length and format live in the active output style; this file sets only which language each surface uses.

## Language

- Replies to the owner use the active output style's language; `/explain` is always Vietnamese. Why: the owner reads the chat; everything else is read by tools, collaborators and future agents.
- Everything else is English, whichever style is active: commit messages, branch names, PR titles and bodies, GitHub comments and reviews, issues, code comments, test names, new log and error strings, docs (living docs, specs with `## Status`), rule and skill files, memory notes, and agent-to-agent briefs and reports.
- A spec records the owner's intent, not their words: the agent restates its understanding to the owner in chat in the reply language, and after the owner confirms it writes that decision as one clear English line in `## Decisions`. A vague or incomplete answer is clarified first (`rules/core/workflow.md`), never guessed into a decision.
- Exceptions, only these:
  - the owner explicitly asks for a language for named content (app UI copy and its locale files, a localized doc); a repo's `AGENTS.md` that sets a doc language counts as that ask;
  - the task needs verbatim text (a transcript, captions, a quote used as evidence);
  - existing identifiers or output strings that callers depend on stay as they are.
- Code identifiers, file paths and commands keep their original form in any language.
