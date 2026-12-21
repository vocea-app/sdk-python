from __future__ import annotations

from typing import Any, Iterator, Mapping, Sequence
from urllib.parse import quote

from .._http import Transport
from .._pagination import paginate_numbered
from .._upload import Upload, normalize_uploads
from .audios import PathOrFile, write_download
from .models import (
    SpeechExplorePage,
    SpeechExploreVoice,
    SpeechFavoriteResult,
    SpeechVoice,
    SpeechVoicePage,
)


def _q(value: str) -> str:
    return quote(value, safe="")


class VoicesResource:
    """Voces propias y públicas (`speech:read`; escribir pide `speech:voices.write`)."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    # -- listados -------------------------------------------------------

    def list(
        self,
        *,
        page: int | None = None,
        limit: int | None = None,
        timeout: float | None = None,
    ) -> SpeechVoicePage:
        """Voces de la organización (las favoritas primero)."""
        data = self._t.request(
            "speech",
            "GET",
            "/voices",
            query={"page": page, "limit": limit},
            timeout=timeout,
        )
        return SpeechVoicePage.from_dict(data)

    def list_all(self, *, limit: int = 100) -> Iterator[SpeechVoice]:
        def fetch(page: int, size: int):  # type: ignore[no-untyped-def]
            p = self.list(page=page, limit=size)
            return p.items, p.total, p.limit

        return paginate_numbered(fetch, limit)

    def list_public(
        self,
        *,
        page: int | None = None,
        limit: int | None = None,
        country_id: str | None = None,
        region_id: str | None = None,
        age_range: str | None = None,
        timeout: float | None = None,
    ) -> SpeechVoicePage:
        """Catálogo público. `age_range`: `young`, `adult` o `senior`."""
        data = self._t.request(
            "speech",
            "GET",
            "/voices/public",
            query={
                "page": page,
                "limit": limit,
                "countryId": country_id,
                "regionId": region_id,
                "ageRange": age_range,
            },
            timeout=timeout,
        )
        return SpeechVoicePage.from_dict(data)

    def list_public_all(
        self,
        *,
        limit: int = 100,
        country_id: str | None = None,
        region_id: str | None = None,
        age_range: str | None = None,
    ) -> Iterator[SpeechVoice]:
        def fetch(page: int, size: int):  # type: ignore[no-untyped-def]
            p = self.list_public(
                page=page,
                limit=size,
                country_id=country_id,
                region_id=region_id,
                age_range=age_range,
            )
            return p.items, p.total, p.limit

        return paginate_numbered(fetch, limit)

    def explore(
        self,
        *,
        language_code: str | None = None,
        gender: str | None = None,
        provider_id: str | None = None,
        page: int | None = None,
        limit: int | None = None,
        timeout: float | None = None,
    ) -> SpeechExplorePage:
        """Explora voces de proveedor y de usuarios. El `id` de las de
        `source == "provider"` es el `provider_voice_id` de `audios.generate`."""
        data = self._t.request(
            "speech",
            "GET",
            "/voices/explore",
            query={
                "languageCode": language_code,
                "gender": gender,
                "providerId": provider_id,
                "page": page,
                "limit": limit,
            },
            timeout=timeout,
        )
        return SpeechExplorePage.from_dict(data)

    def explore_all(
        self,
        *,
        language_code: str | None = None,
        gender: str | None = None,
        provider_id: str | None = None,
        limit: int = 100,
    ) -> Iterator[SpeechExploreVoice]:
        def fetch(page: int, size: int):  # type: ignore[no-untyped-def]
            p = self.explore(
                language_code=language_code,
                gender=gender,
                provider_id=provider_id,
                page=page,
                limit=size,
            )
            return p.items, p.total, p.limit

        return paginate_numbered(fetch, limit)

    def get(self, voice_id: str, *, timeout: float | None = None) -> SpeechVoice:
        data = self._t.request("speech", "GET", f"/voices/{_q(voice_id)}", timeout=timeout)
        return SpeechVoice.from_dict(data)

    # -- muestra --------------------------------------------------------

    def sample(
        self,
        voice_id: str,
        *,
        provider_id: str | None = None,
        timeout: float | None = None,
    ) -> bytes:
        """Los bytes de la muestra de una voz."""
        resp = self._t.send(
            "speech",
            "GET",
            f"/voices/{_q(voice_id)}/sample",
            query={"providerId": provider_id},
            accept="*/*",
            timeout=timeout,
        )
        return resp.content

    def sample_to(
        self,
        voice_id: str,
        dest: PathOrFile,
        *,
        provider_id: str | None = None,
        timeout: float | None = None,
    ) -> int:
        """Como `sample`, en streaming a una ruta o binario; devuelve los bytes."""
        return write_download(
            self._t,
            dest,
            product="speech",
            method="GET",
            path=f"/voices/{_q(voice_id)}/sample",
            query={"providerId": provider_id},
            timeout=timeout,
        )

    # -- escritura (speech:voices.write) -------------------------------

    def clone(
        self,
        *,
        name: str,
        audio_sample: Upload | Sequence[Upload],
        provider_ids: Sequence[str],
        sample_text: str | None = None,
        language_code: str | None = None,
        timeout: float | None = None,
    ) -> SpeechVoice:
        """Clona una voz (gratis). De 1 a 20 muestras de audio o vídeo (10 s a
        5 min en total); `provider_ids` (al menos uno, de `providers.list()`)
        viaja como partes repetidas `providerIds`. No se reintenta tras enviar."""
        if not provider_ids:
            raise ValueError("clone requiere al menos un provider_id")
        samples = normalize_uploads(audio_sample)
        if not 1 <= len(samples) <= 20:
            raise ValueError("clone admite de 1 a 20 muestras de audio")
        form: dict[str, Any] = {"name": name, "providerIds": list(provider_ids)}
        if sample_text is not None:
            form["sample_text"] = sample_text
        if language_code is not None:
            form["language_code"] = language_code
        data = self._t.request(
            "speech",
            "POST",
            "/voices/clone",
            data=form,
            files=[("audio_sample", s) for s in samples],
            timeout=timeout,
        )
        return SpeechVoice.from_dict(data)

    def update(self, voice_id: str, *, name: str, timeout: float | None = None) -> SpeechVoice:
        data = self._t.request(
            "speech",
            "PATCH",
            f"/voices/{_q(voice_id)}",
            json={"name": name},
            timeout=timeout,
        )
        return SpeechVoice.from_dict(data)

    def update_metadata(
        self,
        voice_id: str,
        *,
        country_id: str | None = None,
        region_id: str | None = None,
        age_range: str | None = None,
        new_country_name: str | None = None,
        new_region_name: str | None = None,
        timeout: float | None = None,
    ) -> SpeechVoice:
        """Fija el origen y el rango de edad de una voz. `new_country_name` y
        `new_region_name` crean la entrada si todavía no existe."""
        body = {
            key: value
            for key, value in (
                ("countryId", country_id),
                ("regionId", region_id),
                ("ageRange", age_range),
                ("newCountryName", new_country_name),
                ("newRegionName", new_region_name),
            )
            if value is not None
        }
        if not body:
            raise ValueError("update_metadata requiere al menos un campo")
        data = self._t.request(
            "speech",
            "PATCH",
            f"/voices/{_q(voice_id)}/metadata",
            json=body,
            timeout=timeout,
        )
        return SpeechVoice.from_dict(data)

    def update_providers(
        self,
        voice_id: str,
        providers: Mapping[str, bool],
        *,
        timeout: float | None = None,
    ) -> SpeechVoice:
        """Activa o desactiva la voz por proveedor: `{provider_id: activo}`."""
        data = self._t.request(
            "speech",
            "PATCH",
            f"/voices/{_q(voice_id)}/providers",
            json={"providers": dict(providers)},
            timeout=timeout,
        )
        return SpeechVoice.from_dict(data)

    def toggle_favorite(
        self, voice_id: str, *, timeout: float | None = None
    ) -> SpeechFavoriteResult:
        data = self._t.request(
            "speech", "POST", f"/voices/{_q(voice_id)}/favorite", timeout=timeout
        )
        return SpeechFavoriteResult.from_dict(data)

    def delete(self, voice_id: str, *, timeout: float | None = None) -> None:
        self._t.request("speech", "DELETE", f"/voices/{_q(voice_id)}", timeout=timeout)
