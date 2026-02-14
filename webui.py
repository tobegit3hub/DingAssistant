"""WebUI for interactive Claude Agent chat via browser.

Provides a FastAPI application with:
- GET /        — Chat page (inline HTML)
- GET /api/chat — SSE endpoint for streaming Claude responses
"""

import json
import logging

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from starlette.responses import StreamingResponse

from claude_agent import stream_claude_response
from config import load_config

logger = logging.getLogger(__name__)

app = FastAPI(title="DingAssistant WebUI")

_config = None


def _get_config():
    global _config
    if _config is None:
        _config = load_config()
    return _config


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>DingAssistant WebUI</title>
<script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    background: #eef1f5;
    height: 100vh;
    display: flex;
    flex-direction: column;
  }
  header {
    background: #1a1a2e;
    color: #fff;
    padding: 16px 20px;
    font-size: 18px;
    font-weight: 600;
    flex-shrink: 0;
    text-align: center;
    letter-spacing: 0.5px;
    position: relative;
  }
  #config-btn {
    position: absolute;
    right: 20px;
    top: 50%;
    transform: translateY(-50%);
    background: rgba(255,255,255,0.15);
    border: 1px solid rgba(255,255,255,0.25);
    color: #fff;
    padding: 6px 14px;
    border-radius: 8px;
    font-size: 13px;
    cursor: pointer;
    transition: background 0.2s;
  }
  #config-btn:hover { background: rgba(255,255,255,0.25); }
  .container {
    flex: 1;
    display: flex;
    flex-direction: column;
    max-width: 860px;
    width: 100%;
    margin: 0 auto;
    min-height: 0;
  }
  #chat {
    flex: 1;
    overflow-y: auto;
    padding: 24px 16px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .msg { max-width: 85%; padding: 12px 16px; border-radius: 14px; line-height: 1.6; word-wrap: break-word; font-size: 15px; }
  .msg.user { align-self: flex-end; background: #0066ff; color: #fff; border-bottom-right-radius: 4px; }
  .msg.assistant { align-self: flex-start; background: #fff; color: #222; border-bottom-left-radius: 4px; box-shadow: 0 1px 4px rgba(0,0,0,0.08); }
  .msg.assistant .md-content { overflow-x: auto; }
  .msg.assistant .md-content p { margin: 0.4em 0; }
  .msg.assistant .md-content pre { background: #f4f4f4; padding: 10px 12px; border-radius: 8px; overflow-x: auto; margin: 0.5em 0; }
  .msg.assistant .md-content code { font-size: 0.9em; }
  .msg.assistant .md-content pre code { background: none; }
  .msg.assistant .md-content code:not(pre code) { background: #f0f0f0; padding: 1px 5px; border-radius: 4px; }
  .msg.assistant .md-content blockquote { border-left: 3px solid #ccc; padding-left: 12px; color: #666; margin: 0.5em 0; }
  .msg.assistant .md-content ul, .msg.assistant .md-content ol { padding-left: 1.5em; }
  .thinking { align-self: flex-start; color: #999; font-style: italic; padding: 12px 16px; font-size: 15px; }
  .thinking .dots::after { content: ''; animation: dots 1.2s steps(4, end) infinite; }
  @keyframes dots {
    0% { content: ''; }
    25% { content: '.'; }
    50% { content: '..'; }
    75% { content: '...'; }
    100% { content: ''; }
  }
  #input-area {
    display: flex;
    gap: 10px;
    padding: 14px 16px;
    background: #fff;
    max-width: 860px;
    width: 100%;
    margin: 0 auto;
  }
  #input-area textarea {
    flex: 1;
    padding: 10px 14px;
    border: 1px solid #d0d0d0;
    border-radius: 10px;
    font-size: 15px;
    font-family: inherit;
    resize: none;
    min-height: 44px;
    max-height: 120px;
    line-height: 1.4;
    transition: border-color 0.2s;
  }
  #input-area textarea:focus { outline: none; border-color: #0066ff; box-shadow: 0 0 0 2px rgba(0,102,255,0.12); }
  #input-area button {
    padding: 0 22px;
    background: #0066ff;
    color: #fff;
    border: none;
    border-radius: 10px;
    font-size: 15px;
    cursor: pointer;
    flex-shrink: 0;
    transition: background 0.2s;
  }
  #input-area button:disabled { background: #99c2ff; cursor: not-allowed; }
  #input-area button:hover:not(:disabled) { background: #0052cc; }
  #input-bottom-border {
    flex-shrink: 0;
    border-top: 1px solid #e0e0e0;
    background: #fff;
  }
  /* Drawer overlay & panel */
  #drawer-overlay {
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(0,0,0,0.3);
    z-index: 100;
  }
  #drawer-overlay.open { display: block; }
  #drawer {
    position: fixed;
    top: 0;
    right: -420px;
    width: 400px;
    max-width: 85vw;
    height: 100vh;
    background: #fff;
    box-shadow: -4px 0 20px rgba(0,0,0,0.12);
    z-index: 101;
    transition: right 0.3s ease;
    display: flex;
    flex-direction: column;
  }
  #drawer.open { right: 0; }
  #drawer-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 16px 20px;
    background: #1a1a2e;
    color: #fff;
    flex-shrink: 0;
  }
  #drawer-header h2 { font-size: 16px; font-weight: 600; margin: 0; }
  #drawer-close {
    background: none;
    border: none;
    color: #fff;
    font-size: 22px;
    cursor: pointer;
    padding: 0 4px;
    line-height: 1;
  }
  #drawer-body {
    flex: 1;
    overflow-y: auto;
    padding: 20px;
  }
  .drawer-section { margin-bottom: 24px; }
  .drawer-section h3 {
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    color: #888;
    margin-bottom: 12px;
    padding-bottom: 6px;
    border-bottom: 1px solid #eee;
  }
  .drawer-model {
    display: inline-block;
    background: #f0f4ff;
    color: #0052cc;
    padding: 4px 12px;
    border-radius: 6px;
    font-size: 14px;
    font-weight: 500;
  }
  .config-card {
    background: #f8f9fb;
    border: 1px solid #e8eaee;
    border-radius: 10px;
    padding: 12px 14px;
    margin-bottom: 10px;
  }
  .config-card .card-name {
    font-size: 14px;
    font-weight: 600;
    color: #222;
    margin-bottom: 4px;
  }
  .config-card .card-detail {
    font-size: 12px;
    color: #888;
    font-family: "SF Mono", "Fira Code", monospace;
    word-break: break-all;
  }
  .config-card .card-desc {
    font-size: 13px;
    color: #555;
    margin-top: 4px;
  }
  .empty-hint {
    color: #bbb;
    font-size: 13px;
    font-style: italic;
  }
</style>
</head>
<body>
<header>
  DingAssistant WebUI
  <button id="config-btn" onclick="toggleDrawer()">&#9881; Config</button>
</header>
<div id="drawer-overlay" onclick="toggleDrawer()"></div>
<div id="drawer">
  <div id="drawer-header">
    <h2>Configuration</h2>
    <button id="drawer-close" onclick="toggleDrawer()">&times;</button>
  </div>
  <div id="drawer-body">
    <div class="drawer-section" id="section-model"></div>
    <div class="drawer-section" id="section-mcp"></div>
    <div class="drawer-section" id="section-skills"></div>
  </div>
</div>
<div class="container">
<div id="chat"></div>
</div>
<div id="input-bottom-border">
<div id="input-area">
  <textarea id="msg" rows="1" placeholder="Type a message... (Enter to send, Shift+Enter for newline)" autofocus></textarea>
  <button id="send" onclick="sendMessage()">Send</button>
</div>
</div>
<script>
const chat = document.getElementById('chat');
const msgInput = document.getElementById('msg');
const sendBtn = document.getElementById('send');

// Auto-resize textarea
msgInput.addEventListener('input', () => {
  msgInput.style.height = 'auto';
  msgInput.style.height = Math.min(msgInput.scrollHeight, 120) + 'px';
});

// Enter to send, Shift+Enter for newline
msgInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

function scrollToBottom() {
  chat.scrollTop = chat.scrollHeight;
}

function addUserMsg(text) {
  const div = document.createElement('div');
  div.className = 'msg user';
  div.textContent = text;
  chat.appendChild(div);
  scrollToBottom();
}

function addThinking() {
  const div = document.createElement('div');
  div.className = 'thinking';
  div.id = 'thinking';
  div.innerHTML = 'Thinking<span class="dots"></span>';
  chat.appendChild(div);
  scrollToBottom();
  return div;
}

function removeThinking() {
  const el = document.getElementById('thinking');
  if (el) el.remove();
}

function addAssistantMsg() {
  const div = document.createElement('div');
  div.className = 'msg assistant';
  const md = document.createElement('div');
  md.className = 'md-content';
  div.appendChild(md);
  chat.appendChild(div);
  scrollToBottom();
  return md;
}

function setDisabled(disabled) {
  sendBtn.disabled = disabled;
  if (!disabled) msgInput.focus();
}

function sendMessage() {
  const text = msgInput.value.trim();
  if (!text) return;
  msgInput.value = '';
  msgInput.style.height = 'auto';
  addUserMsg(text);
  setDisabled(true);

  addThinking();
  let mdEl = null;
  let rawText = '';

  const url = '/api/chat?message=' + encodeURIComponent(text);
  const es = new EventSource(url);

  es.onmessage = (e) => {
    if (!mdEl) {
      removeThinking();
      mdEl = addAssistantMsg();
    }
    // Server sends JSON-encoded strings as data
    try {
      rawText += JSON.parse(e.data);
    } catch(_) {
      rawText += e.data;
    }
    mdEl.innerHTML = marked.parse(rawText);
    scrollToBottom();
  };

  es.addEventListener('done', () => {
    es.close();
    if (!mdEl) {
      removeThinking();
      // No content received
      mdEl = addAssistantMsg();
      mdEl.innerHTML = '<em>No response received.</em>';
    }
    setDisabled(false);
  });

  es.onerror = () => {
    es.close();
    removeThinking();
    if (!mdEl) {
      mdEl = addAssistantMsg();
    }
    if (!rawText) {
      mdEl.innerHTML = '<em>Error: connection lost.</em>';
    }
    setDisabled(false);
  };
}

// Focus input on load
msgInput.focus();

// --- Drawer logic ---
const drawer = document.getElementById('drawer');
const overlay = document.getElementById('drawer-overlay');
let drawerLoaded = false;

function toggleDrawer() {
  const open = drawer.classList.toggle('open');
  overlay.classList.toggle('open', open);
  if (open && !drawerLoaded) loadConfig();
}

async function loadConfig() {
  try {
    const res = await fetch('/api/config');
    const data = await res.json();
    renderConfig(data);
    drawerLoaded = true;
  } catch (e) {
    document.getElementById('drawer-body').innerHTML = '<p style="color:#c00">Failed to load configuration.</p>';
  }
}

function renderConfig(data) {
  // Model
  const modelEl = document.getElementById('section-model');
  modelEl.innerHTML = '<h3>Model</h3>' +
    (data.model ? '<span class="drawer-model">' + escHtml(data.model) + '</span>' : '<span class="empty-hint">Default</span>');

  // MCP Servers
  const mcpEl = document.getElementById('section-mcp');
  let mcpHtml = '<h3>MCP Servers (' + data.mcp_servers.length + ')</h3>';
  if (data.mcp_servers.length === 0) {
    mcpHtml += '<span class="empty-hint">No MCP servers configured</span>';
  } else {
    data.mcp_servers.forEach(s => {
      const cmd = s.command + (s.args.length ? ' ' + s.args.join(' ') : '');
      mcpHtml += '<div class="config-card">' +
        '<div class="card-name">' + escHtml(s.name) + '</div>' +
        '<div class="card-detail">' + escHtml(cmd) + '</div>' +
        (s.env.length ? '<div class="card-detail" style="margin-top:3px">env: ' + escHtml(s.env.join(', ')) + '</div>' : '') +
        '</div>';
    });
  }
  mcpEl.innerHTML = mcpHtml;

  // Skills
  const skillEl = document.getElementById('section-skills');
  let skillHtml = '<h3>Skills (' + data.skills.length + ')</h3>';
  if (data.skills.length === 0) {
    skillHtml += '<span class="empty-hint">No skills discovered</span>';
  } else {
    data.skills.forEach(s => {
      skillHtml += '<div class="config-card">' +
        '<div class="card-name">' + escHtml(s.name) + '</div>' +
        (s.description ? '<div class="card-desc">' + escHtml(s.description) + '</div>' : '') +
        '</div>';
    });
  }
  skillEl.innerHTML = skillHtml;
}

function escHtml(str) {
  const d = document.createElement('div');
  d.textContent = str;
  return d.innerHTML;
}
</script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTML_PAGE


@app.get("/api/config")
async def get_config():
    """Return current MCP servers and skills configuration."""
    config = _get_config()
    mcp_list = []
    for name, server in config.mcp_servers.items():
        mcp_list.append({
            "name": name,
            "command": server.get("command", ""),
            "args": server.get("args", []),
            "env": list(server.get("env", {}).keys()),  # keys only, hide values
        })
    skill_list = [{"name": s.name, "description": s.description} for s in config.skills]
    return {
        "model": config.model,
        "mcp_servers": mcp_list,
        "skills": skill_list,
    }


@app.get("/api/chat")
async def chat_sse(message: str):
    config = _get_config()

    async def event_stream():
        try:
            async for chunk in stream_claude_response(
                prompt=message,
                system_prompt=config.system_prompt,
                mcp_servers=config.mcp_servers,
                model=config.model,
            ):
                data = json.dumps(chunk, ensure_ascii=False)
                yield f"data: {data}\n\n"
        except Exception:
            logger.exception("Error streaming response")
            yield f"data: {json.dumps('[Error: Failed to get response]')}\n\n"
        yield "event: done\ndata: \n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def main():
    """Start the WebUI server."""
    import uvicorn

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    config = _get_config()
    logger.info(
        "Starting WebUI: model=%s, mcp_servers=%d, skills=%d",
        config.model,
        len(config.mcp_servers),
        len(config.skills),
    )

    uvicorn.run(app, host="0.0.0.0", port=8080)


if __name__ == "__main__":
    main()
