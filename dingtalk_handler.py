"""DingTalk ChatbotHandler with Claude Agent SDK integration and AI card streaming."""

import asyncio
import logging
import time

import dingtalk_stream
from dingtalk_stream import AckMessage
from dingtalk_stream.chatbot import ChatbotHandler, ChatbotMessage
from dingtalk_stream.frames import CallbackMessage, Headers

from claude_agent import stream_claude_response
from config import AppConfig

logger = logging.getLogger(__name__)

# Minimum interval between ai_streaming calls (seconds) to avoid DingTalk rate limits
STREAM_THROTTLE_INTERVAL = 0.5

# Only include card components we actually use; the default order includes
# msgSlider / msgImages / msgTextList which are empty and cause blank previews.
CARD_ORDER = ["msgTitle", "msgContent", "staticMsgContent", "msgButtons"]


class ClaudeAgentHandler(ChatbotHandler):
    """Handle DingTalk messages by forwarding to Claude and streaming back via AI cards."""

    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config

    async def raw_process(self, callback_message: CallbackMessage):
        """ACK immediately, then process in background."""
        # Build ACK response right away so DingTalk doesn't time out
        ack_message = AckMessage()
        ack_message.code = AckMessage.STATUS_OK
        ack_message.headers.message_id = callback_message.headers.message_id
        ack_message.headers.content_type = Headers.CONTENT_TYPE_APPLICATION_JSON
        ack_message.data = {"response": "OK"}

        # Spawn background task for the actual Claude processing
        asyncio.create_task(self._handle(callback_message))

        return ack_message

    async def _handle(self, callback_message: CallbackMessage):
        """Process the message: start AI card, stream Claude response, finalize card."""
        incoming_message = ChatbotMessage.from_dict(callback_message.data)

        # Extract user text
        text_content = self._extract_text(incoming_message)
        if not text_content:
            self.reply_text("Please send a text message.", incoming_message)
            return

        sender = incoming_message.sender_nick or "Unknown"
        logger.info("Message from %s: %s", sender, text_content[:100])

        # Start AI markdown card
        card_instance = await asyncio.to_thread(
            self.ai_markdown_card_start,
            incoming_message,
            title="Claude Assistant",
        )
        # Remove unused components (msgSlider etc.) from render order
        card_instance.set_order(CARD_ORDER)

        accumulated_text = ""
        last_stream_time = 0.0

        try:
            async for chunk in stream_claude_response(
                prompt=text_content,
                system_prompt=self.config.system_prompt,
                mcp_servers=self.config.mcp_servers,
                model=self.config.model,
            ):
                accumulated_text += chunk

                # Throttle streaming updates
                now = time.monotonic()
                if now - last_stream_time >= STREAM_THROTTLE_INTERVAL:
                    await asyncio.to_thread(
                        card_instance.ai_streaming, accumulated_text
                    )
                    last_stream_time = now

            # Set static content so the card preview (消息摘要) is not empty
            card_instance.static_markdown = accumulated_text
            # Final update
            await asyncio.to_thread(card_instance.ai_finish, accumulated_text)
            logger.info("Response finished for %s (%d chars)", sender, len(accumulated_text))

        except Exception:
            logger.exception("Error processing message from %s", sender)
            try:
                await asyncio.to_thread(card_instance.ai_fail)
            except Exception:
                logger.exception("Failed to send ai_fail card")

    @staticmethod
    def _extract_text(msg: ChatbotMessage) -> str:
        """Extract plain text from a ChatbotMessage."""
        if msg.message_type == "text" and msg.text:
            return msg.text.content.strip()
        if msg.message_type == "richText":
            return "[Rich text message - please send plain text]"
        return ""
