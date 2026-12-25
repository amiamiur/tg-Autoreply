"""Настройки из переменных окружения и файла .env."""
import os
from dataclasses import dataclass
from pathlib import Path


def load_env(path: str = ".env") -> None:
    file = Path(path)
    if not file.exists():
        return
    for line in file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


@dataclass
class Config:
    telegram_token: str
    llm_api_key: str = ""
    llm_url: str = "https://api.deepseek.com/chat/completions"
    llm_model: str = "deepseek-chat"
    rules_path: str = "rules.json"
    db_path: str = "history.db"
    pause_minutes: int = 30

    @classmethod
    def from_env(cls) -> "Config":
        token = os.environ.get("TELEGRAM_TOKEN", "")
        if not token:
            raise SystemExit("Не задан TELEGRAM_TOKEN (см. .env.example)")
        defaults = cls(token)
        return cls(
            telegram_token=token,
            llm_api_key=os.environ.get("LLM_API_KEY", ""),
            llm_url=os.environ.get("LLM_URL") or defaults.llm_url,
            llm_model=os.environ.get("LLM_MODEL") or defaults.llm_model,
            rules_path=os.environ.get("RULES_PATH") or defaults.rules_path,
            db_path=os.environ.get("DB_PATH") or defaults.db_path,
            pause_minutes=int(os.environ.get("PAUSE_MINUTES") or defaults.pause_minutes),
        )
