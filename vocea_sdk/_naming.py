"""Conversión de nombres del cable (camelCase de Speech) a snake_case."""

from __future__ import annotations

import re
from functools import lru_cache

_CAMEL = re.compile(r"(?<=[a-z0-9])([A-Z])")


@lru_cache(maxsize=2048)
def camel_to_snake(name: str) -> str:
    """`textContent` -> `text_content`; lo que ya es snake_case no cambia."""
    return _CAMEL.sub(r"_\1", name).lower()
