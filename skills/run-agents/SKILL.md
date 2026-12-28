---
name: run-agents
description: Delegate the owner's work to subagents with house defaults — split tasks, pick a model per job, run independent ones in parallel, review once at the end. Use when the owner asks in any language to run or hand work to subagents ("chạy subagent", "gọi agent", "dùng subagent sonnet", "chạy 5 agents review", "build song song"). Not for a plain review with no ask for agents (/code-review), agents as the topic, or a Workflow script.
argument-hint: "[plan path | task] [model] [number of agents]"
---

# run-agents

The owner says "run các subagent"; this skill supplies what they would otherwise type after it.
Their words win: a named model, agent count or order overrides every default below.

## 1. Find the work

Take the tasks from the spec they named (and any legacy plan), else the approach just
agreed in plan mode or chat, else the conversation. Do not redo a settled brainstorm or spec. If one is still
required, the spec threshold in `rules/workflow.md` decides; otherwise start. No work to split → ask one question.

## 2. Pick the model

Pass `model` to a general-purpose agent: leaving it out inherits the main session's model. An agent whose own
definition sets a model (`code-reviewer`, `read-only-reviewer`, `Explore`) keeps it unless the owner names another.

| Job                                        | `model`  |
| ------------------------------------------ | -------- |
| Write code, fix, mock, docs, research scan | `sonnet` |
| Plan, spec, root-cause debug, a decision   | `opus`   |
| Review of a mock, video, copy              | `opus`   |

## 3. Split into waves

Record `git rev-parse HEAD` as the baseline before the first wave; section 5 needs it.

- **Same wave, same message:** tasks with no dependency and no shared file. At most 5 per wave
  unless the owner gives a number; the rest go in the next wave.
- **Later wave:** a task that needs another's result or edits the same file. No worktree unless the
  owner asks or a PR needs one.
- **Brief:** goal, files it owns, files it must not touch, the risks to handle, the check to run. A subagent knows nothing
  else. It does not commit: parallel commits collide on the shared git index.

## 4. Build through

After each wave, in the same turn: run the repo's checks yourself (the done check), read each task's diff, commit
only verified work, one commit per complete step, with `git commit -- <paths>` (it takes the whole file, so nothing unverified may
sit in those paths), update the spec's `## Status`, start the next wave. Waiting for agents is not a stop.

Stop only for:

- an irreversible or outward-facing action not already authorized, such as release, publish, force-push
  or deleting the owner's data (side-branch pushes and PRs of verified work need no ask; merge and deploy follow `~/.claude/CLAUDE.md`).
  A dev-switch track they approved counts; temp files you made do not;
- something only the owner can do, such as a login;
- a UI direction requiring a mock under `rules/frontend.md` with no chosen direction: render the mocks, stop once, then build through;
- a material change to the approved scope or approach;
- nothing left can proceed.

Anything else: take the recommended option, record it in the spec, report it at the end. The
owner looks at UI after it ships, not between waves (`rules/frontend.md`, Build verification). An older spec that
lists an eye approval between tasks does not stop the build.

A task that fails: first check what it left behind. Retry once, with the error in the brief, only if
running it again is safe. Otherwise, or if it fails again, mark it blocked. Tasks that depend on it
or touch the files it left dirty wait; the rest finish.

## 5. Review once, at the end

After the last wave, never per task, skipped only if no file changed: run the `code-reviewer` agent on
`<baseline>..HEAD`. Without that range it reads only the last commit. Fix its confirmed blocker, high
and medium findings in the work just built, re-run the checks, fold or commit per `~/.claude/CLAUDE.md`. Report the rest. A blocker you
cannot resolve means the work is not done: say so.

A plain review ask goes to built-in `/code-review`; the `code-reviewer` agent only when the owner asks for severity ranks. Spawn reviewers directly only for what it
skips (a mock, a video) or when the owner names the agents or criteria.

## 6. Report

Use the output style's reply format, with one row per task: task, model, status. Then the decisions taken,
then what still waits for the owner, only what applies: blocked tasks, and a release if one is due.
