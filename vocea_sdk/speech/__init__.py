"""Espacio de nombres `speech`: audios, transcripción, voces y catálogo."""

from __future__ import annotations

from .._http import Transport
from .audios import AudiosResource
from .catalog import CountriesResource, ProvidersResource
from .models import (
    SpeechAudio,
    SpeechAudioPage,
    SpeechCloneWarning,
    SpeechCountry,
    SpeechExplorePage,
    SpeechExploreVoice,
    SpeechFavoriteResult,
    SpeechLanguage,
    SpeechProvider,
    SpeechRegion,
    SpeechTranscribeResult,
    SpeechTranscription,
    SpeechTranscriptionPage,
    SpeechTtsConfig,
    SpeechTtsModel,
    SpeechTtsModelListItem,
    SpeechVoice,
    SpeechVoiceCountry,
    SpeechVoicePage,
    SpeechVoiceProvider,
    SpeechVoiceRegion,
)
from .models_res import ModelsResource
from .params import EMOCIONES, premium_params, standard_params, studio_params
from .stt import SttResource
from .voices import VoicesResource

__all__ = [
    "EMOCIONES",
    "Speech",
    "SpeechAudio",
    "SpeechAudioPage",
    "SpeechCloneWarning",
    "SpeechCountry",
    "SpeechExplorePage",
    "SpeechExploreVoice",
    "SpeechFavoriteResult",
    "SpeechLanguage",
    "SpeechProvider",
    "SpeechRegion",
    "SpeechTranscribeResult",
    "SpeechTranscription",
    "SpeechTranscriptionPage",
    "SpeechTtsConfig",
    "SpeechTtsModel",
    "SpeechTtsModelListItem",
    "SpeechVoice",
    "SpeechVoiceCountry",
    "SpeechVoicePage",
    "SpeechVoiceProvider",
    "SpeechVoiceRegion",
    "premium_params",
    "standard_params",
    "studio_params",
]


class Speech:
    """`vocea.speech`: `audios`, `stt`, `voices`, `models`, `providers`, `countries`."""

    def __init__(self, transport: Transport) -> None:
        self.audios = AudiosResource(transport)
        self.stt = SttResource(transport)
        self.voices = VoicesResource(transport)
        self.models = ModelsResource(transport)
        self.providers = ProvidersResource(transport)
        self.countries = CountriesResource(transport)
