"""HTTP-запросы к Telegram Bot API и нейросети (только стандартная библиотека)."""
import json
import urllib.request


def post_json(url: str, payload: dict, headers: dict | None = None, timeout: int = 60) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


class Telegram:
    def __init__(self, token: str, post=post_json):
        self.base = f"https://api.telegram.org/bot{token}/"
        self.post = post

    def get_updates(self, offset: int) -> list[dict]:
        payload = {
            "offset": offset,
            "timeout": 30,
            "allowed_updates": ["message", "business_message"],
        }
        return self.post(self.base + "getUpdates", payload)["result"]

    def send(self, chat_id: int, text: str, business_id: str | None = None) -> None:
        payload = {"chat_id": chat_id, "text": text[:4096]}
        if business_id:
            payload["business_connection_id"] = business_id
        self.post(self.base + "sendMessage", payload)


def make_llm(url: str, key: str, model: str, post=post_json):
    """Клиент для API, совместимого с форматом OpenAI (DeepSeek, OpenAI и другие)."""
    def ask(messages: list[dict]) -> str:
        data = post(url, {"model": model, "messages": messages},
                    {"Authorization": f"Bearer {key}"})
        return data["choices"][0]["message"]["content"]
    return ask
