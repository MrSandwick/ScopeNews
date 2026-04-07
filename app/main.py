from __future__ import annotations

import logging
import time

import httpx

from app.config import Config
from app.logger import setup_logging
from app.models import to_telegram_html_message
from app.notifier import TelegramNotifier
from app.services.cs2_updates import SteamApiNewsUpdateSource, SteamDbPatchnotesSource
from app.services.update_source import MultiSourceUpdateSource
from app.state import State, StateStore


class UpdateMonitorService:
    def __init__(
        self,
        *,
        source: MultiSourceUpdateSource,
        state_store: StateStore,
        notifier: TelegramNotifier,
        check_interval_seconds: int,
        logger: logging.Logger,
    ) -> None:
        self._source = source
        self._state_store = state_store
        self._notifier = notifier
        self._check_interval_seconds = check_interval_seconds
        self._logger = logger

    def run_forever(self) -> None:
        self._logger.info("Starting monitor loop (interval=%ss)", self._check_interval_seconds)

        while True:
            try:
                state = self._state_store.load()
                item = self._source.fetch_latest()

                if item is None:
                    self._logger.info("No update found.")
                elif state.last_sent_update_id == item.id:
                    self._logger.info("No new update (last_sent_update_id=%s).", state.last_sent_update_id)
                else:
                    self._logger.info("New update detected (id=%s, source=%s).", item.id, item.source)
                    msg = to_telegram_html_message(item)
                    self._notifier.send_message(msg)
                    self._state_store.save(State(last_sent_update_id=item.id))
                    self._logger.info("Notification sent and state persisted (id=%s).", item.id)
            except KeyboardInterrupt:
                self._logger.info("Received KeyboardInterrupt; shutting down.")
                return
            except Exception:
                self._logger.exception("Error during monitor cycle; will retry after sleep.")

            time.sleep(self._check_interval_seconds)


def main() -> None:
    logger = setup_logging()
    cfg = Config.load()

    logger.info("Config loaded (state_path=%s, interval=%ss).", cfg.state_path, cfg.check_interval_seconds)

    timeout = httpx.Timeout(connect=10.0, read=20.0, write=10.0, pool=10.0)
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        steam = SteamApiNewsUpdateSource(client=client)
        steamdb = SteamDbPatchnotesSource(client=client)
        source = MultiSourceUpdateSource(primary=steam, secondary=steamdb)

        state_store = StateStore(path=cfg.state_path)
        notifier = TelegramNotifier(client=client, bot_token=cfg.telegram_bot_token, chat_id=cfg.telegram_chat_id)

        service = UpdateMonitorService(
            source=source,
            state_store=state_store,
            notifier=notifier,
            check_interval_seconds=cfg.check_interval_seconds,
            logger=logger,
        )
        service.run_forever()


if __name__ == "__main__":
    main()

