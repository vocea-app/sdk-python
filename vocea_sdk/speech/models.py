"""Modelos de Speech. El cable usa camelCase; aquí todo es snake_case
(`textContent` -> `text_content`). Los importes son números, como los manda la
API."""

from __future__ import annotations

from dataclasses import dataclass

from .._models import Model


@dataclass
class SpeechAudio(Model):
    id: str
    voice_id: str | None
    provider_voice_id: str | None
    tts_model_id: str
    text_content: str
    character_count: int
    language_code: str
    duration_seconds: float | None
    generation_time_ms: int | None
    speaking_rate: float | None
    temperature: float | None
    emotion: str | None
    audio_url: str
    created_at: str
    # Solo al generar:
    balance_consumed: float | None
    balance_after: float | None


@dataclass
class SpeechAudioPage(Model):
    items: list[SpeechAudio]
    total: int
    page: int
    limit: int

    _nested = {"items": (SpeechAudio, True)}


@dataclass
class SpeechTranscribeResult(Model):
    transcript: str
    character_count: int
    balance_consumed: float
    duration_ms: int | None


@dataclass
class SpeechTranscription(Model):
    id: str
    transcript: str
    character_count: int
    balance_consumed: float
    language_code: str
    audio_size_bytes: int
    duration_ms: int | None
    created_at: str
    created_by_user_id: str
    organization_id: str


@dataclass
class SpeechTranscriptionPage(Model):
    items: list[SpeechTranscription]
    total: int
    page: int
    limit: int

    _nested = {"items": (SpeechTranscription, True)}


@dataclass
class SpeechVoiceProvider(Model):
    provider_id: str
    name: str | None
    is_enabled: bool
    is_cloned: bool
    last_used_at: str | None
    has_sample_preview: bool


@dataclass
class SpeechVoiceCountry(Model):
    id: str
    name: str
    code: str


@dataclass
class SpeechVoiceRegion(Model):
    id: str
    name: str


@dataclass
class SpeechCloneWarning(Model):
    provider: str
    text: str


@dataclass
class SpeechVoice(Model):
    id: str
    name: str
    status: str  # pending | active | failed
    failure_reason: str | None
    clone_audio_duration: float | None
    language_code: str | None
    country_id: str | None
    region_id: str | None
    age_range: str | None
    gender: str | None
    country: SpeechVoiceCountry | None
    region: SpeechVoiceRegion | None
    is_public_request: bool
    is_public: bool
    public_reject_reason: str | None
    times_used: int
    balance_earned_total: float
    has_sample_preview: bool
    last_used_at: str | None
    created_at: str
    updated_at: str
    deleted_at: str | None
    providers: list[SpeechVoiceProvider]
    is_favorited: bool | None
    favorites_count: int | None
    warnings: list[SpeechCloneWarning] | None  # solo al clonar

    _nested = {
        "country": (SpeechVoiceCountry, False),
        "region": (SpeechVoiceRegion, False),
        "providers": (SpeechVoiceProvider, True),
        "warnings": (SpeechCloneWarning, True),
    }


@dataclass
class SpeechVoicePage(Model):
    items: list[SpeechVoice]
    total: int
    page: int
    limit: int
    total_pages: int | None

    _nested = {"items": (SpeechVoice, True)}


@dataclass
class SpeechExploreVoice(Model):
    id: str
    name: str
    preview_url: str | None
    source: str  # provider | user
    provider_name: str | None
    provider_label: str | None
    gender: str | None
    language_code: str | None
    locale: str | None
    tags: list[str]
    age_range: str | None
    accent: str | None
    use_case: str | None
    description: str | None


@dataclass
class SpeechExplorePage(Model):
    items: list[SpeechExploreVoice]
    total: int
    page: int
    limit: int

    _nested = {"items": (SpeechExploreVoice, True)}


@dataclass
class SpeechFavoriteResult(Model):
    is_favorited: bool


@dataclass
class SpeechTtsModelListItem(Model):
    id: str
    name: str
    description: str | None
    provider_id: str
    max_characters: int
    is_active: bool
    sort_order: int
    created_at: str
    price_per_million_usd: float


@dataclass
class SpeechTtsModel(Model):
    id: str
    name: str
    description: str | None
    is_active: bool
    sort_order: int
    created_at: str


@dataclass
class SpeechLanguage(Model):
    code: str
    name: str


@dataclass
class SpeechTtsConfig(Model):
    full: bool
    lite: bool


@dataclass
class SpeechProvider(Model):
    id: str
    name: str
    label: str
    description: str | None


@dataclass
class SpeechCountry(Model):
    id: str
    code: str
    name: str
    is_active: bool


@dataclass
class SpeechRegion(Model):
    id: str
    country_id: str
    name: str
    is_active: bool
