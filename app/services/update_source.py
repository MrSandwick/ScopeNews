from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging
from typing import Protocol

import httpx

from app.models import UpdateItem


logger = logging.getLogger("cs2_update_monitor.sources")


class UpdateSource(Protocol):
    def fetch_latest(self) -> UpdateItem | None:
        """Return the newest UpdateItem, or None if none available."""


@dataclass(frozen=True, slots=True)
class MultiSourceUpdateSource(UpdateSource):
    primary: UpdateSource
    secondary: UpdateSource

    def fetch_latest(self) -> UpdateItem | None:
        primary_item: UpdateItem | None = None
        secondary_item: UpdateItem | None = None

        try:
            primary_item = self.primary.fetch_latest()
            if primary_item is not None:
                logger.info(
                    "Primary source returned item (id=%s, title=%s).",
                    primary_item.id,
                    primary_item.title,
                )
            else:
                logger.info("Primary source returned no items.")
        except Exception:
            # Primary failures should not prevent fallback.
            logger.exception("Primary source failed; falling back to secondary only.")
            primary_item = None

        if primary_item is not None:
            secondary_item = _fetch_secondary_with_graceful_errors(self.secondary)
            final = _pick_newer(primary_item, secondary_item)
        else:
            # If primary produced nothing, rely purely on secondary but treat it as optional.
            secondary_item = _fetch_secondary_with_graceful_errors(self.secondary)
            final = secondary_item

        if final is not None:
            logger.info("Final selected item (id=%s, title=%s).", final.id, final.title)
        else:
            logger.info("No item selected from any source this cycle.")

        return final


def _fetch_secondary_with_graceful_errors(secondary: UpdateSource) -> UpdateItem | None:
    try:
        return secondary.fetch_latest()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code if exc.response is not None else None
        if status == 403:
            logger.warning(
                "SteamDB fallback skipped due to 403 Forbidden (access restrictions)."
            )
            return None
        if status == 429 or (status is not None and 500 <= status < 600):
            logger.warning(
                "SteamDB fallback temporarily unavailable (status %s); skipping this cycle.",
                status,
            )
            return None
        # Other HTTP errors bubble up to the monitor, which already guards the loop.
        raise
    except Exception:
        logger.exception("SteamDB fallback failed; skipping this cycle.")
        return None


def _item_sort_key(item: UpdateItem) -> tuple[int, datetime, str]:
    # Prefer items with a published date; otherwise fall back to id string.
    if item.published_at is None:
        return (0, datetime.min, item.id)
    return (1, item.published_at, item.id)


def _pick_newer(a: UpdateItem | None, b: UpdateItem | None) -> UpdateItem | None:
    if a is None:
        return b
    if b is None:
        return a
    return max(a, b, key=_item_sort_key)

