from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import httpx
from bs4 import BeautifulSoup

from app.models import UpdateItem


logger = logging.getLogger("cs2_update_monitor.sources.steam")


@dataclass(frozen=True, slots=True)
class SteamApiNewsUpdateSource:
    client: httpx.Client
    url: str = (
        "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"
        "?appid=730&count=5&maxlength=1000&format=json"
    )

    def fetch_latest(self) -> UpdateItem | None:
        logger.info("Primary source request: Steam Web API ISteamNews/GetNewsForApp (app 730).")
        resp = self.client.get(self.url)
        logger.info("Primary source response status: %s", resp.status_code)
        resp.raise_for_status()

        try:
            payload: dict[str, Any] = resp.json()
        except ValueError:
            logger.warning("Primary source returned malformed JSON; no items parsed.")
            return None

        appnews = payload.get("appnews") if isinstance(payload, dict) else None
        newsitems = appnews.get("newsitems") if isinstance(appnews, dict) else None

        if not isinstance(newsitems, list) or not newsitems:
            logger.info("Primary source returned no news items.")
            return None

        logger.info("Primary source returned %d news items.", len(newsitems))

        # Items are typically ordered newest-first, but sort defensively by date.
        def _item_timestamp(it: dict[str, Any]) -> int:
            t = it.get("date")
            return int(t) if isinstance(t, (int, float)) else 0

        latest = max((it for it in newsitems if isinstance(it, dict)), key=_item_timestamp, default=None)
        if latest is None:
            logger.info("Primary source returned newsitems but none were valid dicts.")
            return None

        gid = str(latest.get("gid") or "").strip()
        title = str(latest.get("title") or "").strip() or "CS2 update"
        url = str(latest.get("url") or "").strip() or None
        contents = str(latest.get("contents") or latest.get("contents_raw") or "").strip() or None

        ts = _item_timestamp(latest)
        published_at = (
            datetime.fromtimestamp(ts, tz=timezone.utc) if ts > 0 else None
        )

        if not gid:
            # Derive a deterministic id from title + timestamp + url.
            gid = f"{title}|{ts}|{url or ''}"

        item = UpdateItem(
            id=gid,
            title=title,
            published_at=published_at,
            description=contents,
            link=url,
            source="steam",
        )

        logger.info("Primary source selected latest item (id=%s, title=%s).", item.id, item.title)
        return item


@dataclass(frozen=True, slots=True)
class SteamDbPatchnotesSource:
    client: httpx.Client
    url: str = "https://steamdb.info/app/730/patchnotes/"

    def fetch_latest(self) -> UpdateItem | None:
        resp = self.client.get(
            self.url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/135.0.0.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://steamdb.info/",
            },
        )
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        # Look for the first patchnote link like /patchnotes/22589138/
        a = soup.select_one('a[href^="/patchnotes/"]')
        if not a or not a.get("href"):
            logger.info("SteamDB source returned no patchnote links.")
            return None

        href = a["href"].strip()
        m = re.search(r"/patchnotes/(\d+)/", href)
        patch_id = m.group(1) if m else href

        title = a.get_text(" ", strip=True) or "CS2 patchnotes"

        # Try to find a nearby time element.
        published_at = None
        time_el = a.find_parent().find("time") if a.find_parent() else None
        if time_el and time_el.get("datetime"):
            try:
                ts = int(time_el["datetime"])
                published_at = datetime.fromtimestamp(ts, tz=timezone.utc)
            except Exception:
                published_at = None

        # Snippet: try a nearby element with text (best-effort).
        snippet = None
        container = a.find_parent()
        if container:
            snippet_text = container.get_text(" ", strip=True)
            snippet_text = snippet_text.replace(title, "").strip()
            snippet = snippet_text or None

        link = f"https://steamdb.info{href}"

        item = UpdateItem(
            id=str(patch_id),
            title=title,
            published_at=published_at,
            description=snippet,
            link=link,
            source="steamdb",
        )
        logger.info("SteamDB source selected latest item (id=%s, title=%s).", item.id, item.title)
        return item

