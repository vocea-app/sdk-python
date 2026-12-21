"""Iteradores sobre los cuatro modelos de paginación (§2.6)."""

from __future__ import annotations

from typing import Callable, Iterator, Sequence, TypeVar

T = TypeVar("T")


def paginate_numbered(
    fetch: Callable[[int, int], tuple[Sequence[T] | None, int | None, int | None]],
    limit: int,
) -> Iterator[T]:
    """`page` desde 1 + `limit`/`page_size`. `fetch(page, size)` devuelve
    `(items, total, tamaño_efectivo)`. Para con `items` vacío o
    `page × tamaño ≥ total`."""
    page = 1
    while True:
        items, total, size = fetch(page, limit)
        if not items:
            return
        yield from items
        size = size if isinstance(size, int) and size > 0 else limit
        if total is not None and page * size >= total:
            return
        page += 1


def paginate_offset(
    fetch: Callable[[int, int], tuple[Sequence[T] | None, int | None, int | None]],
    limit: int,
) -> Iterator[T]:
    """`limit` + `offset`. Para con la lista vacía o `offset + len ≥ total`."""
    offset = 0
    while True:
        items, total, size = fetch(offset, limit)
        if not items:
            return
        yield from items
        if total is not None and offset + len(items) >= total:
            return
        offset += size if isinstance(size, int) and size > 0 else limit


def paginate_cursor(
    fetch: Callable[[str | None], tuple[Sequence[T] | None, str | None]],
) -> Iterator[T]:
    """`cursor` + `next_cursor`. Para cuando `next_cursor` es `null`."""
    cursor: str | None = None
    while True:
        items, cursor = fetch(cursor)
        yield from items or ()
        if not cursor:
            return
