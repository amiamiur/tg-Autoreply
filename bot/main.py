"""Запуск: python -m bot.main"""
import logging
import time

from .api import Telegram, make_llm
from .config import Config, load_env
from .responder import Responder, load_rules
from .storage import Storage

log = logging.getLogger(__name__)

GREETING = "Здравствуйте! Я автоответчик. Задайте вопрос. Команда /reset очищает историю."


def handle_update(update: dict, telegram, responder, pause_seconds: int) -> None:
    business = "business_message" in update
    message = update.get("business_message") or update.get("message")
    if not message or message.get("sender_business_bot"):
        return
    chat, sender = message["chat"], message.get("from", {})
    if chat.get("type") != "private" or sender.get("is_bot"):
        return
    chat_id = chat["id"]
    business_id = message.get("business_connection_id")

    # В бизнес-режиме сообщение не от собеседника — это ответ самого владельца.
    if business and sender.get("id") != chat_id:
        responder.storage.pause(chat_id, pause_seconds)
        return
    if business and responder.storage.is_paused(chat_id):
        return

    text = message.get("text")
    if not text:
        telegram.send(chat_id, "Пока я понимаю только текстовые сообщения.", business_id)
    elif not business and text == "/start":
        telegram.send(chat_id, GREETING)
    elif not business and text == "/reset":
        responder.storage.clear(chat_id)
        telegram.send(chat_id, "История очищена.")
    else:
        telegram.send(chat_id, responder.reply(chat_id, text), business_id)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_env()
    config = Config.from_env()
    llm = None
    if config.llm_api_key:
        llm = make_llm(config.llm_url, config.llm_api_key, config.llm_model)
    telegram = Telegram(config.telegram_token)
    responder = Responder(load_rules(config.rules_path), Storage(config.db_path), llm)
    log.info("Бот запущен, нейросеть: %s", "включена" if llm else "выключена")

    offset = 0
    while True:
        try:
            for update in telegram.get_updates(offset):
                offset = update["update_id"] + 1
                try:
                    handle_update(update, telegram, responder, config.pause_minutes * 60)
                except Exception as error:
                    log.error("Ошибка обработки: %s", type(error).__name__)
        except KeyboardInterrupt:
            break
        except Exception as error:  # без текста ошибки, чтобы токен не попал в журнал
            log.error("Нет связи с Telegram: %s", type(error).__name__)
            time.sleep(5)


if __name__ == "__main__":
    main()
