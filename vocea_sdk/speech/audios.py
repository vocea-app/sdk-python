from __future__ import annotations

import os
from typing import IO, Any, Iterator, Mapping, Union
from urllib.parse import quote

from .._http import Transport
from .._pagination import paginate_numbered
from .models import SpeechAudio, SpeechAudioPage

PathOrFile = Union[str, "os.PathLike[str]", IO[bytes]]


def write_download(transport: Transport, dest: PathOrFile, **send: Any) -> int:
    """Descarga en streaming a una ruta o a un binario abierto; devuelve los
    bytes escritos. Si la descarga falla a medias, el archivo parcial se borra."""
    resp = transport.send(stream=True, accept="*/*", **send)
    written = 0
    try:
        if hasattr(dest, "write"):
            for chunk in resp.iter_bytes():
                dest.write(chunk)
                written += len(chunk)
        else:
            path = os.fspath(dest)
            try:
                with open(path, "wb") as fh:
                    for chunk in resp.iter_bytes():
                        fh.write(chunk)
                        written += len(chunk)
            except BaseException:
                try:
                    os.remove(path)
                except OSError:
                    pass
                raise
    finally:
        resp.close()
    return written


class AudiosResource:
    """Audios generados (`speech:generate` para crear y borrar, `speech:read`
    para el resto)."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def generate(
        self,
        *,
        text: str,
        language_code: str,
        voice_id: str | None = None,
        provider_voice_id: str | None = None,
        tts_model_id: str | None = None,
        speed: float | None = None,
        advanced_params: Mapping[str, Any] | None = None,
        voice_setting: Mapping[str, Any] | None = None,
        timeout: float | None = None,
    ) -> SpeechAudio:
        """Genera un audio y cobra en la billetera de la organización.

        Exactamente uno de `voice_id` (voz clonada propia) o
        `provider_voice_id` (id de `speech.voices.explore()` con
        `source == "provider"`). `speed` va de 0.5 a 1.5. Construye
        `advanced_params` con `standard_params`, `premium_params` o
        `studio_params`. No se reintenta tras enviar: Speech no admite
        `Idempotency-Key` y repetir podría cobrar dos veces.

        Raises:
            ValueError: argumentos inválidos (sin red).
        """
        if voice_id == "" or provider_voice_id == "":
            raise ValueError(
                "voice_id y provider_voice_id no pueden ser una cadena vacía; omite el que no uses"
            )
        if (voice_id is None) == (provider_voice_id is None):
            raise ValueError("generate requiere voice_id o provider_voice_id, pero no ambos")
        if speed is not None and not 0.5 <= speed <= 1.5:
            raise ValueError(f"speed tiene que estar entre 0.5 y 1.5: {speed}")
        body: dict[str, Any] = {"text": text, "language_code": language_code}
        for key, value in (
            ("voice_id", voice_id),
            ("provider_voice_id", provider_voice_id),
            ("tts_model_id", tts_model_id),
            ("speed", speed),
            ("advanced_params", advanced_params),
            ("voice_setting", voice_setting),
        ):
            if value is not None:
                body[key] = value
        data = self._t.request("speech", "POST", "/audios/generate", json=body, timeout=timeout)
        return SpeechAudio.from_dict(data)

    def list(
        self,
        *,
        page: int | None = None,
        limit: int | None = None,
        timeout: float | None = None,
    ) -> SpeechAudioPage:
        data = self._t.request(
            "speech",
            "GET",
            "/audios",
            query={"page": page, "limit": limit},
            timeout=timeout,
        )
        return SpeechAudioPage.from_dict(data)

    def list_all(self, *, limit: int = 100) -> Iterator[SpeechAudio]:
        """Recorre todas las páginas."""

        def fetch(page: int, size: int):  # type: ignore[no-untyped-def]
            p = self.list(page=page, limit=size)
            return p.items, p.total, p.limit

        return paginate_numbered(fetch, limit)

    def get(self, audio_id: str, *, timeout: float | None = None) -> SpeechAudio:
        data = self._t.request(
            "speech", "GET", f"/audios/{quote(audio_id, safe='')}", timeout=timeout
        )
        return SpeechAudio.from_dict(data)

    def download(self, audio_id: str, *, timeout: float | None = None) -> bytes:
        """Los bytes del audio (`audio/mpeg`)."""
        resp = self._t.send(
            "speech",
            "GET",
            f"/audios/{quote(audio_id, safe='')}/download",
            accept="*/*",
            timeout=timeout,
        )
        return resp.content

    def download_to(self, audio_id: str, dest: PathOrFile, *, timeout: float | None = None) -> int:
        """Descarga en streaming a una ruta o a un binario abierto; devuelve los
        bytes escritos."""
        return write_download(
            self._t,
            dest,
            product="speech",
            method="GET",
            path=f"/audios/{quote(audio_id, safe='')}/download",
            timeout=timeout,
        )

    def delete(self, audio_id: str, *, timeout: float | None = None) -> None:
        self._t.request("speech", "DELETE", f"/audios/{quote(audio_id, safe='')}", timeout=timeout)
