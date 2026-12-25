"""Логика выбора ответа: сначала правила, затем нейросеть, затем запасной текст."""
import json
import logging
import re
from pathlib import Path

log = logging.getLogger(__name__)


def load_rules(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def match_rule(text: str, rules: list[dict]) -> str | None:
    """Ключевое слово должно стоять в начале слова: «цен» найдёт «цены», но не «оценка»."""
    lowered = text.lower()
    for rule in rules:
        for keyword in rule["keywords"]:
            if re.search(r"\b" + re.escape(keyword.lower()), lowered):
                return rule["answer"]
    return None


class Responder:
    def __init__(self, settings: dict, storage, llm=None):
        self.settings = settings
        self.storage = storage
        self.llm = llm  # функция list[dict] -> str или None

    def reply(self, chat_id: int, text: str) -> str:
        answer = match_rule(text, self.settings["rules"]) or self._ask_llm(chat_id, text)
        answer = answer or self.settings["fallback"]
        self.storage.add(chat_id, "user", text)
        self.storage.add(chat_id, "assistant", answer)
        return answer

    def _ask_llm(self, chat_id: int, text: str) -> str | None:
        if self.llm is None:
            return None
        messages = [{"role": "system", "content": self.settings["system_prompt"]}]
        messages += self.storage.history(chat_id)
        messages.append({"role": "user", "content": text})
        try:
            return self.llm(messages).strip() or None
        except Exception as error:  # сбой нейросети не должен останавливать бота
            log.warning("Ошибка нейросети: %s", type(error).__name__)
            return None
