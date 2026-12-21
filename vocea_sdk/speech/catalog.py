from __future__ import annotations

from typing import List
from urllib.parse import quote

from .._http import Transport
from .._models import model_list
from .models import SpeechCountry, SpeechProvider, SpeechRegion


class ProvidersResource:
    """Proveedores de voz (Standard, Premium, Studio…): `speech:read`."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def list(self, *, timeout: float | None = None) -> List[SpeechProvider]:
        data = self._t.request("speech", "GET", "/providers", timeout=timeout)
        return model_list(SpeechProvider, data, "items")


class CountriesResource:
    """Países y regiones para los metadatos de las voces: `speech:read`."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def list(self, *, timeout: float | None = None) -> List[SpeechCountry]:
        data = self._t.request("speech", "GET", "/countries", timeout=timeout)
        return model_list(SpeechCountry, data, "items")

    def regions(self, country_id: str, *, timeout: float | None = None) -> List[SpeechRegion]:
        data = self._t.request(
            "speech",
            "GET",
            f"/countries/{quote(country_id, safe='')}/regions",
            timeout=timeout,
        )
        return model_list(SpeechRegion, data, "items")
