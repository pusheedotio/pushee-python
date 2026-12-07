"""Cursor pages."""

from __future__ import annotations

from typing import Any, Callable, Dict, Generic, Iterator, List, Optional, TypeVar

T = TypeVar("T")


class Page(Generic[T]):
    """One page of a cursor list: ``data``, ``next_cursor`` and ``has_more``."""

    def __init__(self, data: List[T], next_cursor: Optional[str], raw: Optional[Dict[str, Any]] = None) -> None:
        self.data = data
        self.next_cursor = next_cursor
        self.raw: Dict[str, Any] = raw or {}

    @property
    def has_more(self) -> bool:
        return self.next_cursor is not None

    def __iter__(self) -> Iterator[T]:
        return iter(self.data)

    def __len__(self) -> int:
        return len(self.data)

    def __repr__(self) -> str:
        return "Page(items=%d, next_cursor=%r)" % (len(self.data), self.next_cursor)

    @classmethod
    def from_response(cls, response: Any) -> "Page[Any]":
        response = response or {}
        return cls(list(response.get("data") or []), response.get("next_cursor"), response)


def auto_paginate(fetch: Callable[[Optional[str]], Page[T]], cursor: Optional[str] = None) -> Iterator[T]:
    """Yield every item of every page, following ``next_cursor``."""
    while True:
        page = fetch(cursor)
        for item in page.data:
            yield item
        if not page.next_cursor or page.next_cursor == cursor:
            return
        cursor = page.next_cursor
