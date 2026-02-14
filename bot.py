#!/usr/bin/env python3
"""DingTalk chatbot powered by Claude Agent SDK.

Usage:
    python bot.py            Start the DingTalk bot
    python bot.py --tui      Start the interactive TUI chat
    python bot.py --webui    Start the WebUI chat server
"""

import logging
import sys

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def run_dingtalk_bot():
    """Start the DingTalk stream bot."""
    import dingtalk_stream

    from config import load_config
    from dingtalk_handler import ClaudeAgentHandler

    config = load_config()

    if not config.client_id or not config.client_secret:
        logger.error("Please set CLIENT_ID and CLIENT_SECRET in .env")
        return

    logger.info("Starting DingTalk bot, CLIENT_ID=%s", config.client_id)

    credential = dingtalk_stream.Credential(config.client_id, config.client_secret)
    client = dingtalk_stream.DingTalkStreamClient(credential)
    client.register_callback_handler(
        dingtalk_stream.ChatbotMessage.TOPIC,
        ClaudeAgentHandler(config),
    )

    logger.info("Bot started, waiting for messages...")
    client.start_forever()


def main():
    if "--tui" in sys.argv:
        from tui import main as tui_main
        tui_main()
    elif "--webui" in sys.argv:
        from webui import main as webui_main
        webui_main()
    else:
        run_dingtalk_bot()


if __name__ == "__main__":
    main()
