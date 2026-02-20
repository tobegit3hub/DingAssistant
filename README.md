# DingAssistant

The personal remote agent with [Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk), MCP and skills.

DingAssistant connects Claude AI to [DingTalk](https://www.dingtalk.com/) messaging as a streaming chatbot. It also provides a terminal UI and a web UI for local use. All three modes share a single async streaming interface powered by the Claude Agent SDK, with support for MCP servers and auto-discovered skills.

## Features

- **DingTalk Bot** — Receive messages via DingTalk stream API, respond with AI markdown cards that update in real time
- **Terminal UI (TUI)** — Interactive REPL with colored output, animated spinner, and streaming responses
- **Web UI** — Browser-based chat on `localhost:8080` with markdown rendering, SSE streaming, and a configuration drawer showing MCP server status
- **MCP Server Integration** — Automatically loads MCP server configs from `~/.claude.json` and checks their live status (HTTP connectivity / binary availability)
- **Skill Discovery** — Scans `~/.claude/skills/` and `~/.claude/plugins/cache/` for `SKILL.md` files, parses YAML frontmatter, and incorporates skill descriptions into the system prompt

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure DingTalk credentials

Create a `.env` file in the project root (or export environment variables):

```
CLIENT_ID=your_dingtalk_app_id
CLIENT_SECRET=your_dingtalk_app_secret
```

> DingTalk credentials are only required for the DingTalk bot mode. TUI and WebUI modes work without them.

### 3. Run

```bash
# Start DingTalk streaming bot
python bot.py

# Start interactive terminal chat
python bot.py --tui

# Start web UI at http://localhost:8080
python bot.py --webui
```

## Configuration

DingAssistant reads configuration from multiple sources:

| Source | What it provides |
|---|---|
| `.env` / environment variables | `CLIENT_ID`, `CLIENT_SECRET` for DingTalk |
| `~/.claude.json` | MCP servers (`mcpServers` key) and model |
| `~/.claude/settings.json` | Model (fallback if not in `~/.claude.json`) |
| `~/.claude/skills/SKILL.md` | Auto-discovered skills |
| `~/.claude/plugins/cache/SKILL.md` | Auto-discovered plugin skills |

### MCP Servers

MCP servers defined in `~/.claude.json` are automatically passed to the Claude Agent SDK. The WebUI configuration drawer shows live status for each server:

- **HTTP servers** — checked via GET request (shows HTTP status code)
- **stdio servers** — checked by verifying the command binary exists in PATH

### Skills

Skill files (`SKILL.md`) are discovered by scanning the skill directories. Each file should have YAML frontmatter with `name` and `description` fields:

```markdown
---
name: my-skill
description: Does something useful
---

Skill instructions here...
```

Discovered skills are listed in the system prompt sent to Claude.

## Architecture

```
bot.py                  Entry point — dispatches to DingTalk / TUI / WebUI
├── config.py           Configuration loading (env, ~/.claude.json, skills)
├── claude_agent.py     Claude Agent SDK wrapper (async streaming generator)
├── dingtalk_handler.py DingTalk message handler (AI markdown cards)
├── tui.py              Terminal UI (async REPL with ANSI colors)
└── webui.py            Web UI (FastAPI + inline HTML + SSE)
```

All three modes call `stream_claude_response()` from `claude_agent.py`, which is an async generator yielding text chunks from the Claude Agent SDK.

## Screenshots

### WebUI

The web UI provides a chat interface with a configuration drawer:

- Chat with markdown rendering via `marked.js`
- Configuration panel showing model, MCP server status, and discovered skills
- Enter to send, Shift+Enter for newline

### TUI

The terminal UI provides colored interactive chat:

```
╔══════════════════════════════════════════╗
║          DingAssistant TUI               ║
║       Claude Agent Interactive Chat      ║
╚══════════════════════════════════════════╝

Model: claude-sonnet-4-5-20250929 | MCP servers: 3 | Skills: 5

You: Hello
⠋ Thinking...
Assistant: Hi! How can I help you today?
```

## License

[Apache License 2.0](LICENSE)
