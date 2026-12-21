"""Reglas de reintento (§2.5 del diseño)."""

from __future__ import annotations

import random
import re
from datetime import timezone
from email.utils import parsedate_to_datetime

MAX_RETRY_AFTER_S = 60.0
_SAFE_METHODS = frozenset({"GET", "HEAD", "PUT"})
_SECONDS = re.compile(r"^\s*\d+\s*$")


def parse_retry_after(value: str | None, now: float) -> float | None:
    """`Retry-After` en segundos: entero o fecha HTTP. `None` si no vale."""
    if not value:
        return None
    if _SECONDS.match(value):
        return float(int(value))
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, when.timestamp() - now)


def backoff_delay(retry_number: int, rng: random.Random) -> float:
    """`min(8 s, 0,5 s × 2^n) × aleatorio[0,5; 1,0)`."""
    base = min(8.0, 0.5 * (2**retry_number))
    return base * (0.5 + rng.random() * 0.5)


def is_safe_method(method: str, has_idempotency_key: bool) -> bool:
    """¿Se puede repetir tras enviar? `GET`, `HEAD`, `PUT` o `POST` con clave."""
    method = method.upper()
    return method in _SAFE_METHODS or (method == "POST" and has_idempotency_key)
