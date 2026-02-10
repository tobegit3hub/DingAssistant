#!/usr/bin/env python3
"""钉钉聊天机器人 - 使用 Stream 模式接收并打印用户消息"""

import json
import logging
import os

from dotenv import load_dotenv
import dingtalk_stream
from dingtalk_stream import AckMessage

# 加载 .env 配置
load_dotenv()

CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


class ChatBotHandler(dingtalk_stream.ChatbotHandler):
    """处理机器人收到的聊天消息"""

    async def process(self, callback: dingtalk_stream.CallbackMessage):
        incoming_message = dingtalk_stream.ChatbotMessage.from_dict(callback.data)

        # 提取关键信息
        sender_nick = incoming_message.sender_nick
        sender_staff_id = incoming_message.sender_staff_id
        conversation_type = "单聊" if incoming_message.conversation_type == "1" else "群聊"
        conversation_title = getattr(incoming_message, "conversation_title", None) or ""
        msg_type = incoming_message.message_type

        # 获取消息文本内容
        text_content = ""
        if msg_type == "text":
            text_content = incoming_message.text.content.strip() if incoming_message.text else ""
        elif msg_type == "richText":
            text_content = "[富文本消息]"
        elif msg_type == "picture":
            text_content = "[图片消息]"
        elif msg_type == "audio":
            text_content = "[语音消息]"
        elif msg_type == "video":
            text_content = "[视频消息]"
        elif msg_type == "file":
            text_content = "[文件消息]"
        else:
            text_content = f"[{msg_type}类型消息]"

        # 打印聊天内容
        logger.info("=" * 60)
        logger.info(f"消息类型: {conversation_type} {conversation_title}")
        logger.info(f"发送者:   {sender_nick} (ID: {sender_staff_id})")
        logger.info(f"消息格式: {msg_type}")
        logger.info(f"消息内容: {text_content}")
        logger.info(f"消息ID:   {incoming_message.message_id}")
        logger.info("=" * 60)

        # 回复用户，echo 收到的文本
        reply_text = f"收到你的消息: {text_content}"
        self.reply_text(reply_text, incoming_message)

        return AckMessage.STATUS_OK, "OK"


def main():
    if not CLIENT_ID or not CLIENT_SECRET:
        logger.error("请在 .env 文件中配置 CLIENT_ID 和 CLIENT_SECRET")
        return

    logger.info(f"启动钉钉机器人, CLIENT_ID={CLIENT_ID}")

    credential = dingtalk_stream.Credential(CLIENT_ID, CLIENT_SECRET)
    client = dingtalk_stream.DingTalkStreamClient(credential)
    client.register_callback_handler(
        dingtalk_stream.ChatbotMessage.TOPIC, ChatBotHandler()
    )

    logger.info("机器人已启动，等待接收消息...")
    client.start_forever()


if __name__ == "__main__":
    main()
