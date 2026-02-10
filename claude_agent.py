"""Claude Agent SDK wrapper for streaming responses."""

import logging
from collections.abc import AsyncIterator
from pathlib import Path

from claude_agent_sdk import query
from claude_agent_sdk.types import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)

logger = logging.getLogger(__name__)


async def stream_claude_response(
    prompt: str,
    system_prompt: str | None = None,
    mcp_config_path: Path | None = None,
    model: str | None = None,
) -> AsyncIterator[str]:
    """Stream text chunks from Claude Agent SDK.

    Yields text strings as Claude generates them. Tool use is indicated
    with a markdown blockquote line.
    """
    options = ClaudeAgentOptions(
        system_prompt=system_prompt,
        permission_mode="bypassPermissions",
        max_turns=25,
    )
    if mcp_config_path is not None:
        options.mcp_servers = str(mcp_config_path)
    if model is not None:
        options.model = model

    try:
        async for message in query(prompt=prompt, options=options):
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        yield block.text
                    elif isinstance(block, ToolUseBlock):
                        yield f"\n> Using tool: {block.name}\n"
            elif isinstance(message, ResultMessage):
                cost = message.total_cost_usd
                turns = message.num_turns
                logger.info(
                    "Claude finished: turns=%s, cost=$%s, error=%s",
                    turns,
                    cost,
                    message.is_error,
                )
                if message.is_error and message.result:
                    yield f"\n**Error:** {message.result}"
    except Exception:
        logger.exception("Error in stream_claude_response")
        yield "\n**Error:** Failed to get response from Claude."
