"""Marcador «no enviar» para los parámetros opcionales de Calls.

Calls rechaza los campos desconocidos y distingue «ausente» de `null`
(`backup_voice_id=None` borra la voz de respaldo; no pasarlo la conserva). Por
eso `None` es un valor legítimo que viaja como `null` y `UNSET` es lo que no
se envía.
"""

from __future__ import annotations

import enum
from typing import Any, Final, Literal


class _Unset(enum.Enum):
    UNSET = "UNSET"

    def __repr__(self) -> str:
        return "UNSET"

    def __bool__(self) -> bool:
        return False


UNSET: Final = _Unset.UNSET
Unset = Literal[_Unset.UNSET]


def drop_unset(**fields: Any) -> dict[str, Any]:
    """Los campos dados, menos los que valen `UNSET`."""
    return {k: v for k, v in fields.items() if v is not _Unset.UNSET}
