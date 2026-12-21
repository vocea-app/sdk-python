from __future__ import annotations

from typing import Iterator
from urllib.parse import quote

from .._http import Transport
from .._pagination import paginate_numbered
from .._upload import Upload, normalize_upload
from .models import SpeechTranscribeResult, SpeechTranscription, SpeechTranscriptionPage


class SttResource:
    """Transcripción de audio (`speech:transcribe`; el listado, `speech:read`)."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def transcribe(
        self,
        audio: Upload,
        *,
        language: str | None = None,
        timeout: float | None = None,
    ) -> SpeechTranscribeResult:
        """Transcribe un audio (máx. 10 MB). `language` es BCP-47; si no se pasa
        no se envía y Speech usa `es-ES`. No se reintenta tras enviar."""
        name, content, ctype = normalize_upload(audio)
        data = self._t.request(
            "speech",
            "POST",
            "/stt/transcribe",
            query={"language": language},
            files=[("audio", (name, content, ctype))],
            timeout=timeout,
        )
        return SpeechTranscribeResult.from_dict(data)

    def list_transcriptions(
        self,
        *,
        page: int | None = None,
        limit: int | None = None,
        timeout: float | None = None,
    ) -> SpeechTranscriptionPage:
        data = self._t.request(
            "speech",
            "GET",
            "/stt/transcriptions",
            query={"page": page, "limit": limit},
            timeout=timeout,
        )
        return SpeechTranscriptionPage.from_dict(data)

    def list_transcriptions_all(self, *, limit: int = 100) -> Iterator[SpeechTranscription]:
        def fetch(page: int, size: int):  # type: ignore[no-untyped-def]
            p = self.list_transcriptions(page=page, limit=size)
            return p.items, p.total, p.limit

        return paginate_numbered(fetch, limit)

    def delete_transcription(self, transcription_id: str, *, timeout: float | None = None) -> None:
        """Borra una transcripción guardada (no devuelve el saldo consumido)."""
        self._t.request(
            "speech",
            "DELETE",
            f"/stt/transcriptions/{quote(transcription_id, safe='')}",
            timeout=timeout,
        )
