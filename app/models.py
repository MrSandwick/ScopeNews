from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from html import escape as html_escape
from typing import Literal


UpdateSourceName = Literal["steam", "steamdb"]


@dataclass(frozen=True, slots=True)
class UpdateItem:
    id: str
    title: str
    published_at: datetime | None
    description: str | None
    link: str | None
    source: UpdateSourceName


def trim_on_word_boundary(text: str, max_chars: int) -> str:
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    cut = text[: max_chars + 1]
    last_space = cut.rfind(" ")
    if last_space >= max(0, max_chars - 30):
        return cut[:last_space].rstrip()
    return text[:max_chars].rstrip()


def to_telegram_html_message(item: UpdateItem, *, max_description_chars: int = 900) -> str:
    title = html_escape(item.title.strip() or "CS2 update")

    parts: list[str] = [f"<b>{title}</b>"]

    if item.published_at is not None:
        parts.append(html_escape(item.published_at.isoformat(sep=" ", timespec="seconds")))

    if item.description:
        desc = " ".join(item.description.split())
        desc = trim_on_word_boundary(desc, max_description_chars)
        if desc:
            parts.append(html_escape(desc))

    if item.link:
        safe_link = html_escape(item.link.strip())
        parts.append(f'<a href="{safe_link}">View source</a>')

    parts.append(f"<i>Source: {html_escape(item.source)}</i>")

    return "\n".join(parts)

