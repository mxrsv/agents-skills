# MCP servers kept off

These servers are off to save context. A missing tool is not a reason to improvise.

- A task needs a server whose tools are not loaded → ToolSearch with the server name first. Still nothing → stop, name the server and its turn-on step, ask. No scraping, `curl`, hand-written API calls, Computer Use or guessing.
- Owner declines → say what is degraded, continue with the fallback. Turned on for a task → offer to turn it off after.
- Computer Use only when the owner asks for it in the current task; never on your own to cross-check an MCP/API, read a UI or fill in for a missing tool. Its servers `computer-use` (enable in `/mcp`) and `rea`, `cua-computer-use`, `pencil`, `node_repl` (remove its `serverName` from `deniedMcpServers` in `~/.claude/settings.json`, then `/mcp` or restart; re-add it when done) stay off until the owner names them.

## Where the off switch lives (checked 2026-12-01)

- **CLI** obeys `deniedMcpServers` and `enabledPlugins` in `~/.claude/settings.json`.
- **Desktop app** delivers claude.ai connectors in-process, so `deniedMcpServers` does not reach them, and keeps its own plugin toggles apart from `enabledPlugins`. Off there = disconnect at claude.ai/customize/connectors, or toggle the plugin in desktop Customize. Whether desktop obeys the deny list for user-configured servers (`playwright` …) is unchecked.
- **Claude Docs** has no off switch in desktop; it stays loaded. Use it only when the owner asks for a living doc.

## Catalog

| Server | Turn on when | Instead of | Turn on |
|---|---|---|---|
| Canva | a design or brand asset in Canva | hand-drawn SVG/HTML mock | `set_session_connector_enabled` (owner approves) |
| `playwright` | headless UI verification | skipping the check | drop its `deniedMcpServers` entry, `/mcp` or restart |
| Product Hunt | finding a tool/MCP server, competitor or launch research | web search alone | reconnect at claude.ai connectors; CLI also drop `producthunt` + `claude.ai Product Hunt` from the deny list |
| Gmail, Google Drive | the owner's mail or Drive files | asking for pastes/exports | same as Product Hunt (`claude.ai Gmail`, `claude.ai Google Drive`) |
| `plugin:small-business:*` (Shopify, Calendar, Stripe…) | a task on that service; most also need `/mcp` sign-in | GraphQL by hand, CSV exports | enable the plugin (CLI `/plugins`, desktop Customize), new session |
| `computer-use`, `cua-computer-use` | only when the owner names Computer Use | MCP, API or Bash | `/mcp`; CLI also drop `cua-computer-use` from the deny list |
| `claude-in-chrome` | the owner's signed-in Chrome | the built-in browser | desktop settings |

Re-add a deny entry when the task is done. Keep this table in step with what is actually off.
