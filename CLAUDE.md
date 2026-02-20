# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

DingAssistant is a remote AI agent that connects Claude (via the Claude Agent SDK) to DingTalk messaging. It supports three interaction modes: DingTalk bot, terminal UI (TUI), and web UI (WebUI).

## Running the Application

```bash
pip install -r requirements.txt

# Set DingTalk credentials in .env or environment
export CLIENT_ID=your_app_id
export CLIENT_SECRET=your_secret

python bot.py            # DingTalk streaming bot
python bot.py --tui      # Interactive terminal chat
python bot.py --webui    # Web UI on http://localhost:8080
```

There are no tests, linter, or build steps configured.

## Architecture

**Entry point:** `bot.py` — CLI router that dispatches to one of three modes based on `--tui` or `--webui` flags.

**Core streaming function:** `claude_agent.py:stream_claude_response()` — async generator that wraps the Claude Agent SDK `query()` call. All three modes consume this same function. It uses `permission_mode="bypassPermissions"`, `max_turns=25`, and `include_partial_messages=True` for streaming. Yields text deltas from `StreamEvent`, tool use notifications from `AssistantMessage`, and error info from `ResultMessage`.

**Configuration:** `config.py:load_config()` — builds an `AppConfig` dataclass by:
1. Reading `CLIENT_ID`/`CLIENT_SECRET` from `.env` or environment
2. Loading MCP server configs from `~/.claude.json` (`mcpServers` key)
3. Reading model from `~/.claude.json` or fallback `~/.claude/settings.json`
4. Auto-discovering skills by scanning `~/.claude/skills/` and `~/.claude/plugins/cache/` for `SKILL.md` files with YAML frontmatter
5. Building a system prompt that incorporates discovered skill descriptions

**DingTalk handler:** `dingtalk_handler.py:ClaudeAgentHandler` — subclasses `ChatbotHandler`. Sends an immediate ACK to avoid DingTalk timeouts, then processes messages in a background `asyncio.create_task`. Streams responses via AI markdown cards with 0.5s throttling to respect DingTalk rate limits. Uses a filtered `CARD_ORDER` to avoid blank card previews.

**TUI:** `tui.py` — async REPL with terminal echo suppression during streaming (via `termios`), animated spinner while waiting for first chunk, and ANSI-colored output.

**WebUI:** `webui.py` — FastAPI app with three routes:
- `GET /` — inline HTML chat page using `marked.js` for markdown rendering
- `GET /api/config` — returns model, MCP servers (with live status checks via `httpx`/`shutil.which`), and skills
- `GET /api/chat?message=...` — SSE endpoint that streams Claude responses as JSON-encoded text deltas

## Key Patterns

- **Async-first:** All I/O uses `asyncio`. Blocking calls (terminal I/O, DingTalk SDK) are wrapped with `asyncio.to_thread()`.
- **Single streaming interface:** All three modes consume the same `stream_claude_response()` async generator — changes to Claude interaction only need to happen in one place.
- **Config is read-once:** WebUI caches config in a module-level `_config` global. DingTalk and TUI modes load config at startup.
- **No external templates:** WebUI HTML/CSS/JS is a single inline string constant (`HTML_PAGE`) in `webui.py`.
