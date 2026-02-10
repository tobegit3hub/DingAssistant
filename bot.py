#!/usr/bin/env python3
"""DingTalk chatbot powered by Claude Agent SDK."""

import logging

import dingtalk_stream

from config import load_config
from dingtalk_handler import ClaudeAgentHandler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def main():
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


if __name__ == "__main__":
    main()
