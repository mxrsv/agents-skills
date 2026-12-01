# MCP servers kept off

These servers are off to save context. A missing tool is not a reason to improvise.

- A task needs a server whose tools are not loaded → ToolSearch with the server name first. Still nothing → stop, name the server and its turn-on step, ask. No scraping, `curl`, hand-written API calls, Computer Use or guessing.
- Owner declines → say what is degraded, continue with the fallback. Turned on for a task → offer to turn it off after.
- Computer Use only when the owner names it (see `CLAUDE.md`).

## Where the off switch lives (checked 2026-12-01)

- **CLI** obeys `deniedMcpServers` and `enabledPlugins` in `~/.claude/settings.json`.
- **Desktop app** ignores both: it delivers claude.ai connectors in-process and keeps its own plugin toggles. Off there = disconnect at claude.ai/customize/connectors, or toggle the plugin in desktop Customize.
- **Claude Docs** has no off switch in desktop; it stays loaded. Use it only when the owner asks for a living doc.
- Canva connector: the agent can call `set_session_connector_enabled` (the owner approves).
