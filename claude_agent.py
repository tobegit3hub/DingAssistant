"""Claude Agent SDK wrapper for streaming responses."""

import logging
from collections.abc import AsyncIterator

from claude_agent_sdk import query
from claude_agent_sdk.types import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    StreamEvent,
    TextBlock,
    ToolUseBlock,
)

logger = logging.getLogger(__name__)


async def stream_claude_response(
    prompt: str,
    system_prompt: str | None = None,
    mcp_servers: dict | None = None,
    model: str | None = None,
) -> AsyncIterator[str]:
    """Stream text chunks from Claude Agent SDK.

    Yields text strings as Claude generates them token-by-token via
    StreamEvent (partial messages). Falls back to full AssistantMessage
    blocks for non-text content.
    """
    options = ClaudeAgentOptions(
        system_prompt=system_prompt,
        permission_mode="bypassPermissions",
        max_turns=25,
        include_partial_messages=True,
    )
    if mcp_servers:
        options.mcp_servers = mcp_servers
    if model is not None:
        options.model = model

    try:
        async for message in query(prompt=prompt, options=options):
            if isinstance(message, StreamEvent):
                event = message.event
                event_type = event.get("type", "")
                if event_type == "content_block_delta":
                    delta = event.get("delta", {})
                    if delta.get("type") == "text_delta":
                        yield delta.get("text", "")
            elif isinstance(message, AssistantMessage):
                # Handle tool use blocks (not covered by stream events)
                for block in message.content:
                    if isinstance(block, ToolUseBlock):
                        yield f"\n> Using tool: {block.name}\n"
            elif isinstance(message, ResultMessage):
                logger.info(
                    "Claude finished: turns=%s, cost=$%s, error=%s",
                    message.num_turns,
                    message.total_cost_usd,
                    message.is_error,
                )
                if message.is_error and message.result:
                    yield f"\n**Error:** {message.result}"
    except Exception:
        logger.exception("Error in stream_claude_response")
        yield "\n**Error:** Failed to get response from Claude."
