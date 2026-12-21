from __future__ import annotations

from typing import List
from urllib.parse import quote

from .._http import Transport
from .._models import model_list
from .models import (
    SpeechLanguage,
    SpeechTtsConfig,
    SpeechTtsModel,
    SpeechTtsModelListItem,
)


class ModelsResource:
    """Modelos TTS. Con clave, el precio de `list()` es el de la organización."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def list(self, *, timeout: float | None = None) -> List[SpeechTtsModelListItem]:
        data = self._t.request("speech", "GET", "/tts-models", timeout=timeout)
        return model_list(SpeechTtsModelListItem, data, "items")

    def get(self, model_id: str, *, timeout: float | None = None) -> SpeechTtsModel:
        data = self._t.request(
            "speech", "GET", f"/tts-models/{quote(model_id, safe='')}", timeout=timeout
        )
        return SpeechTtsModel.from_dict(data)

    def languages(self, *, timeout: float | None = None) -> List[SpeechLanguage]:
        data = self._t.request("speech", "GET", "/tts-models/languages", timeout=timeout)
        return model_list(SpeechLanguage, data, "items")

    def lite_languages(self, *, timeout: float | None = None) -> List[SpeechLanguage]:
        data = self._t.request("speech", "GET", "/tts-models/languages/lite", timeout=timeout)
        return model_list(SpeechLanguage, data, "items")

    def config(self, *, timeout: float | None = None) -> SpeechTtsConfig:
        data = self._t.request("speech", "GET", "/tts-models/config", timeout=timeout)
        return SpeechTtsConfig.from_dict(data)
