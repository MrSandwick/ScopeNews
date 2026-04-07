from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True, slots=True)
class Config:
    telegram_bot_token: str
    telegram_chat_id: str
    check_interval_seconds: int
    state_path: Path

    @staticmethod
    def load() -> "Config":
        load_dotenv()

        token = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
        chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
        interval_raw = (os.getenv("CHECK_INTERVAL_SECONDS") or "60").strip()
        state_path_raw = (os.getenv("STATE_PATH") or "state.json").strip()

        if not token:
            raise ValueError("Missing TELEGRAM_BOT_TOKEN")
        if not chat_id:
            raise ValueError("Missing TELEGRAM_CHAT_ID")

        try:
            interval = int(interval_raw)
        except ValueError as e:
            raise ValueError("CHECK_INTERVAL_SECONDS must be an integer") from e
        if interval <= 0:
            raise ValueError("CHECK_INTERVAL_SECONDS must be > 0")

        return Config(
            telegram_bot_token=token,
            telegram_chat_id=chat_id,
            check_interval_seconds=interval,
            state_path=Path(state_path_raw),
        )

