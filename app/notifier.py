from __future__ import annotations

import random
import time
from dataclasses import dataclass

import httpx


class TelegramSendError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class TelegramNotifier:
    client: httpx.Client
    bot_token: str
    chat_id: str
    max_attempts: int = 5

    def send_message(self, html_message: str, *, disable_web_page_preview: bool = False) -> None:
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"

        payload = {
            "chat_id": self.chat_id,
            "text": html_message,
            "parse_mode": "HTML",
            "disable_web_page_preview": disable_web_page_preview,
        }

        last_exc: Exception | None = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                resp = self.client.post(url, data=payload)

                if resp.status_code == 429:
                    retry_after = _extract_retry_after_seconds(resp)
                    sleep_s = retry_after if retry_after is not None else _backoff_seconds(attempt)
                    time.sleep(sleep_s)
                    continue

                if resp.status_code >= 500:
                    time.sleep(_backoff_seconds(attempt))
                    continue

                resp.raise_for_status()

                data = resp.json()
                if not isinstance(data, dict) or not data.get("ok", False):
                    raise TelegramSendError(f"Telegram API error: {data!r}")
                return
            except (httpx.TimeoutException, httpx.NetworkError) as e:
                last_exc = e
                time.sleep(_backoff_seconds(attempt))
            except Exception as e:
                last_exc = e
                # For non-transient errors (bad token/chat id), don't spin forever.
                break

        raise TelegramSendError("Failed to send Telegram message") from last_exc


def _backoff_seconds(attempt: int) -> float:
    base = min(30.0, 1.5 ** max(0, attempt - 1))
    return base + random.random() * 0.25


def _extract_retry_after_seconds(resp: httpx.Response) -> float | None:
    try:
        data = resp.json()
        params = data.get("parameters") if isinstance(data, dict) else None
        retry_after = params.get("retry_after") if isinstance(params, dict) else None
        if isinstance(retry_after, (int, float)) and retry_after > 0:
            return float(retry_after)
    except Exception:
        return None
    return None

