"""Normalización de los archivos que se suben (multipart, §2.7)."""

from __future__ import annotations

import mimetypes
import os
from typing import IO, Any, Sequence, Tuple, Union

Upload = Union[
    bytes,
    bytearray,
    memoryview,
    IO[bytes],
    "os.PathLike[str]",
    str,
    Tuple[str, Union[bytes, IO[bytes]]],
    Tuple[str, Union[bytes, IO[bytes]], str],
]
"""Lo que acepta toda subida: bytes, un binario abierto, una ruta (`str` o
`PathLike`, se lee entera), o una tupla `(nombre, datos[, tipo])`."""

FilePart = Tuple[str, bytes, str]


def _read(data: Any) -> bytes:
    if isinstance(data, (bytes, bytearray, memoryview)):
        return bytes(data)
    if hasattr(data, "read"):
        content = data.read()
        if isinstance(content, str):
            raise TypeError("el archivo debe abrirse en modo binario")
        return bytes(content)
    raise TypeError(f"no se puede subir un objeto de tipo {type(data).__name__}")


def normalize_upload(
    upload: Upload,
    *,
    default_name: str = "audio",
    default_type: str = "application/octet-stream",
) -> FilePart:
    """`(nombre, bytes, tipo)`: el cuerpo se guarda en memoria para poder repetir
    el envío cuando los reintentos lo permiten."""
    name: str | None = None
    ctype: str | None = None
    data: Any = upload
    if isinstance(upload, tuple):
        if len(upload) == 2:
            name, data = upload
        elif len(upload) == 3:
            name, data, ctype = upload
        else:
            raise TypeError("la tupla debe ser (nombre, datos) o (nombre, datos, tipo)")
    elif isinstance(upload, (str, os.PathLike)):
        path = os.fspath(upload)
        name = os.path.basename(path)
        with open(path, "rb") as fh:
            data = fh.read()
    elif hasattr(upload, "read"):
        raw_name = getattr(upload, "name", None)
        if isinstance(raw_name, str) and raw_name:
            name = os.path.basename(raw_name)
    content = _read(data)
    name = name or default_name
    if ctype is None:
        ctype = mimetypes.guess_type(name)[0] or default_type
    return name, content, ctype


def normalize_uploads(
    uploads: Upload | Sequence[Upload],
    **kwargs: Any,
) -> list[FilePart]:
    """Una subida o varias. Una tupla de 2 o 3 elementos cuenta como UNA."""
    if isinstance(uploads, list):
        return [normalize_upload(u, **kwargs) for u in uploads]
    return [normalize_upload(uploads, **kwargs)]  # type: ignore[arg-type]
