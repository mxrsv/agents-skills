# MCP catalog (servers kept off by default)

These MCP servers are off to save context (2026-11-30: ~23K tokens per session). They are off on purpose, so a missing tool is not a reason to improvise.

## Behaviour

- When a task matches a trigger below and the server's tools are neither loaded nor found by ToolSearch: stop, name the server and the one step to turn it on, and ask. Do not fall back to scraping, `curl`, hand-written API calls, Computer Use or a guess.
- Search first: ToolSearch with the server name. If the tools appear, use them; they may be deferred, not off.
- If the owner declines, say which part of the task is now degraded, then continue with the fallback.
- Turn-on step: Canva connector → the agent can call `set_session_connector_enabled` (the owner approves); `plugin:small-business:*` servers → the owner turns the Small Business plugin on in `/plugins` → Installed (Space to toggle; applies in a new session); `playwright`, `producthunt` (and its twin `claude.ai Product Hunt`), `cua-computer-use`, `claude.ai Gmail`, `claude.ai Google Drive`, `claude.ai Claude Docs` sit in `deniedMcpServers` in `~/.claude/settings.json` (2026-11-30) → remove that `serverName` entry, then `/mcp` or restart, and re-add it when done.
- When the task is done and the server was turned on for it, offer to turn it off again.

## Catalog

| Server | Turn on when | Instead of |
|---|---|---|
| Canva connector | a design, social graphic or brand asset in Canva | hand-drawn SVG or HTML mock |
| Gmail connector | reading, searching or drafting the owner's email | asking the owner to paste mail |
| `plugin:small-business:shopify` | anything about the owner's Shopify store, products, orders, theme | GraphQL by hand or screenshots |
| `claude.ai Google Drive` connector, `plugin:small-business:google-drive`, `google-calendar` | a Drive file or a calendar event | asking for exports |
| `producthunt` | finding a tool or MCP server, competitor or launch research, a Product Hunt launch | web search alone |
| `cua-computer-use`, `computer-use` | only when the owner names Computer Use (see `CLAUDE.md`) | MCP, API or Bash |
| `playwright` | headless browser verification of a UI | none, turn it on |
| `claude.ai Claude Docs` connector | the owner asks for a living doc on claude.ai | a Markdown file in the repo |
| `claude-in-chrome` | the task needs the owner's signed-in Chrome | the built-in browser (public or localhost pages only) |
| other `plugin:small-business:*` (Stripe, Slack, Notion, QuickBooks, ...) | a task on that service; they also need `/mcp` sign-in | CSV exports or asking the owner |

Keep this table in step with what is actually off. A server turned back on for good is removed from here.
