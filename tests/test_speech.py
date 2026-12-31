from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from vocea_sdk import (
    SpeechAudio,
    SpeechTranscribeResult,
    SpeechVoice,
    VoceaClient,
    premium_params,
    standard_params,
    studio_params,
)

from tests.conftest import (
    SPEECH,
    FakeApi,
    body_of,
    error,
    multipart_parts,
    query_of,
)

AUDIO: dict[str, Any] = {
    "id": "a1",
    "voiceId": None,
    "providerVoiceId": "pv1",
    "ttsModelId": "m1",
    "textContent": "Hola mundo",
    "characterCount": 10,
    "languageCode": "es",
    "durationSeconds": 1.2,
    "generationTimeMs": 800,
    "speakingRate": None,
    "temperature": None,
    "emotion": None,
    "audioUrl": "https://speech.test/api/v1/audios/a1/play.mp3",
    "createdAt": "2026-12-01T00:00:00.000Z",
    "balanceConsumed": 0.00045,
    "balanceAfter": 9.55,
    "campoNuevo": {"x": 1},
}
VOICE: dict[str, Any] = {
    "id": "v1",
    "name": "Mi voz",
    "status": "active",
    "failureReason": None,
    "cloneAudioDuration": 30.5,
    "languageCode": "es",
    "countryId": "c1",
    "regionId": None,
    "ageRange": "adult",
    "gender": "female",
    "country": {"id": "c1", "name": "Colombia", "code": "CO"},
    "region": None,
    "isPublicRequest": False,
    "isPublic": False,
    "publicRejectReason": None,
    "timesUsed": 3,
    "balanceEarnedTotal": 0,
    "hasSamplePreview": True,
    "lastUsedAt": None,
    "createdAt": "2026-12-01T00:00:00.000Z",
    "updatedAt": "2026-12-01T00:00:00.000Z",
    "deletedAt": None,
    "providers": [
        {
            "provider_id": "p1",
            "name": "inworld",
            "is_enabled": True,
            "is_cloned": True,
            "last_used_at": None,
            "has_sample_preview": True,
        }
    ],
    "isFavorited": True,
    "favoritesCount": 2,
    "warnings": [{"provider": "p2", "text": "no se pudo"}],
}


# -- audios ---------------------------------------------------------------


def test_generate_cuerpo_exacto_y_modelo(api: FakeApi, client: VoceaClient) -> None:
    api.post(f"{SPEECH}/audios/generate", httpx.Response(201, json=AUDIO))
    audio = client.speech.audios.generate(
        text="Hola mundo",
        language_code="es",
        provider_voice_id="pv1",
        tts_model_id="m1",
        speed=1.1,
        advanced_params=standard_params(60),
    )
    req = api.last("POST", f"{SPEECH}/audios/generate")
    assert body_of(req) == {
        "text": "Hola mundo",
        "language_code": "es",
        "provider_voice_id": "pv1",
        "tts_model_id": "m1",
        "speed": 1.1,
        "advanced_params": {"expressiveness": 60},
    }
    assert isinstance(audio, SpeechAudio)
    assert audio.text_content == "Hola mundo"
    assert audio.balance_consumed == 0.00045 and audio.balance_after == 9.55
    assert audio.audio_url.endswith("play.mp3")
    assert audio.raw["campoNuevo"] == {"x": 1}


def test_generate_minimo_no_envia_nada_mas(api: FakeApi, client: VoceaClient) -> None:
    api.post(f"{SPEECH}/audios/generate", httpx.Response(201, json=AUDIO))
    client.speech.audios.generate(text="x", language_code="es", voice_id="v1")
    assert body_of(api.api_requests[-1]) == {"text": "x", "language_code": "es", "voice_id": "v1"}


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"voice_id": "a", "provider_voice_id": "b"},
        {"voice_id": ""},
        {"provider_voice_id": ""},
        {"voice_id": "a", "speed": 2.0},
        {"voice_id": "a", "speed": 0.4},
    ],
)
def test_generate_argumentos_invalidos_sin_red(
    api: FakeApi, client: VoceaClient, kwargs: dict[str, Any]
) -> None:
    with pytest.raises(ValueError):
        client.speech.audios.generate(text="x", language_code="es", **kwargs)
    assert api.requests == []


def test_generate_voice_setting_obsoleto_se_conserva(api: FakeApi, client: VoceaClient) -> None:
    api.post(f"{SPEECH}/audios/generate", httpx.Response(201, json=AUDIO))
    client.speech.audios.generate(
        text="x", language_code="es", voice_id="v", voice_setting={"speakingRate": 1.2}
    )
    assert body_of(api.api_requests[-1])["voice_setting"] == {"speakingRate": 1.2}


def test_audios_list_get_delete(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/audios", {"items": [AUDIO], "total": 1, "page": 1, "limit": 20})
    api.get(f"{SPEECH}/audios/a1", AUDIO)
    api.route("DELETE", f"{SPEECH}/audios/a1", httpx.Response(204))
    page = client.speech.audios.list()
    assert api.api_requests[-1].url.query == b""
    assert page.items[0].id == "a1" and page.total == 1
    client.speech.audios.list(page=2, limit=5)
    assert query_of(api.api_requests[-1]) == {"page": "2", "limit": "5"}
    assert client.speech.audios.get("a1").character_count == 10
    assert client.speech.audios.delete("a1") is None
    assert api.api_requests[-1].method == "DELETE"


def test_audio_download_y_download_to(api: FakeApi, client: VoceaClient, tmp_path: Path) -> None:
    data = b"ID3" + b"\x00" * 3000
    api.get(
        f"{SPEECH}/audios/a1/download",
        httpx.Response(200, content=data, headers={"Content-Type": "audio/mpeg"}),
    )
    assert client.speech.audios.download("a1") == data
    dest = tmp_path / "out.mp3"
    assert client.speech.audios.download_to("a1", dest) == len(data)
    assert dest.read_bytes() == data
    buf = io.BytesIO()
    assert client.speech.audios.download_to("a1", buf) == len(data)
    assert buf.getvalue() == data
    assert api.api_requests[0].headers["accept"] == "*/*"


def test_download_error_llega_como_error_normal(api: FakeApi, client: VoceaClient) -> None:
    from vocea_sdk import NotFoundError

    api.get(f"{SPEECH}/audios/zz/download", error(404, {"statusCode": 404}))
    with pytest.raises(NotFoundError):
        client.speech.audios.download("zz")


def test_download_to_borra_el_archivo_parcial_si_falla(
    api: FakeApi, client: VoceaClient, tmp_path: Path
) -> None:
    def broken() -> Any:
        yield b"abc"
        raise httpx.ReadError("cortado")

    api.get(f"{SPEECH}/audios/a1/download", httpx.Response(200, content=broken()))
    dest = tmp_path / "x.mp3"
    with pytest.raises(httpx.ReadError):
        client.speech.audios.download_to("a1", dest)
    assert not dest.exists()


# -- stt --------------------------------------------------------------------


def test_transcribe_multipart_y_language_en_la_query(api: FakeApi, client: VoceaClient) -> None:
    api.post(
        f"{SPEECH}/stt/transcribe",
        httpx.Response(
            201,
            json={
                "transcript": "hola",
                "characterCount": 4,
                "balanceConsumed": 0.001,
                "durationMs": 900,
            },
        ),
    )
    out = client.speech.stt.transcribe(b"RIFFxxxx", language="en-US")
    req = api.last("POST", f"{SPEECH}/stt/transcribe")
    assert query_of(req) == {"language": "en-US"}
    ((name, filename, content),) = multipart_parts(req)
    assert (name, filename, content) == ("audio", "audio", b"RIFFxxxx")
    assert isinstance(out, SpeechTranscribeResult)
    assert out.transcript == "hola" and out.duration_ms == 900 and out.character_count == 4


def test_transcribe_sin_language_no_la_envia(
    api: FakeApi, client: VoceaClient, tmp_path: Path
) -> None:
    api.post(f"{SPEECH}/stt/transcribe", httpx.Response(201, json={"transcript": "x"}))
    f = tmp_path / "nota.mp3"
    f.write_bytes(b"abc")
    client.speech.stt.transcribe(f)
    req = api.api_requests[-1]
    assert query_of(req) == {}
    assert multipart_parts(req)[0][1] == "nota.mp3"
    client.speech.stt.transcribe(("grabacion.wav", io.BytesIO(b"zzz")))
    assert multipart_parts(api.api_requests[-1])[0][1:] == ("grabacion.wav", b"zzz")


def test_stt_list_y_delete(api: FakeApi, client: VoceaClient) -> None:
    tr = {
        "id": "t1",
        "transcript": "x",
        "characterCount": 1,
        "balanceConsumed": 0.1,
        "languageCode": "es-ES",
        "audioSizeBytes": 10,
        "durationMs": None,
        "createdAt": "z",
        "createdByUserId": "u",
        "organizationId": "o",
    }
    api.get(f"{SPEECH}/stt/transcriptions", {"items": [tr], "total": 1, "page": 1, "limit": 5})
    api.route("DELETE", f"{SPEECH}/stt/transcriptions/t1", httpx.Response(204))
    page = client.speech.stt.list_transcriptions(limit=5)
    assert query_of(api.api_requests[-1]) == {"limit": "5"}
    assert page.items[0].audio_size_bytes == 10 and page.items[0].created_by_user_id == "u"
    client.speech.stt.delete_transcription("t1")


# -- voces -----------------------------------------------------------------


def test_voice_modelo_completo(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/voices/v1", VOICE)
    v = client.speech.voices.get("v1")
    assert isinstance(v, SpeechVoice)
    assert v.country is not None and v.country.code == "CO" and v.region is None
    assert v.providers[0].provider_id == "p1" and v.providers[0].is_cloned is True
    assert v.warnings is not None and v.warnings[0].text == "no se pudo"
    assert (v.is_favorited, v.favorites_count, v.age_range, v.balance_earned_total) == (
        True,
        2,
        "adult",
        0,
    )


def test_voices_list_public_explore(api: FakeApi, client: VoceaClient) -> None:
    page = {"items": [VOICE], "total": 1, "page": 1, "limit": 5, "totalPages": 1}
    api.get(f"{SPEECH}/voices", page)
    api.get(f"{SPEECH}/voices/public", page)
    explore_voice = {
        "id": "pv1",
        "name": "Ana",
        "previewUrl": None,
        "source": "provider",
        "providerName": "inworld",
        "providerLabel": "Standard",
        "gender": "female",
        "languageCode": "es",
        "locale": "es-CO",
        "tags": ["warm"],
        "ageRange": None,
        "accent": None,
        "useCase": None,
        "description": None,
    }
    api.get(
        f"{SPEECH}/voices/explore", {"items": [explore_voice], "total": 1, "page": 1, "limit": 5}
    )
    assert client.speech.voices.list(limit=5).total_pages == 1
    client.speech.voices.list_public(
        page=1, limit=5, country_id="c", region_id="r", age_range="senior"
    )
    assert query_of(api.api_requests[-1]) == {
        "page": "1",
        "limit": "5",
        "countryId": "c",
        "regionId": "r",
        "ageRange": "senior",
    }
    ex = client.speech.voices.explore(
        language_code="es", gender="female", provider_id="p1", limit=5
    )
    assert query_of(api.api_requests[-1]) == {
        "languageCode": "es",
        "gender": "female",
        "providerId": "p1",
        "limit": "5",
    }
    assert ex.items[0].provider_name == "inworld" and ex.items[0].source == "provider"
    assert ex.items[0].preview_url is None and ex.items[0].tags == ["warm"]


def test_voice_sample(api: FakeApi, client: VoceaClient, tmp_path: Path) -> None:
    api.get(f"{SPEECH}/voices/v1/sample", httpx.Response(200, content=b"SAMPLE"))
    assert client.speech.voices.sample("v1", provider_id="p9") == b"SAMPLE"
    assert query_of(api.api_requests[-1]) == {"providerId": "p9"}
    dest = tmp_path / "s.mp3"
    assert client.speech.voices.sample_to("v1", dest) == 6
    assert dest.read_bytes() == b"SAMPLE"


def test_clone_multipart_con_dos_muestras_y_dos_providers(
    api: FakeApi, client: VoceaClient
) -> None:
    api.post(f"{SPEECH}/voices/clone", httpx.Response(201, json=VOICE))
    voice = client.speech.voices.clone(
        name="Mi voz",
        audio_sample=[("a.mp3", b"AAA"), ("b.wav", io.BytesIO(b"BBB"), "audio/wav")],
        provider_ids=["p1", "p2"],
        sample_text="hola",
        language_code="es",
    )
    parts = multipart_parts(api.last("POST", f"{SPEECH}/voices/clone"))
    assert ("name", None, b"Mi voz") in parts
    assert [p for p in parts if p[0] == "providerIds"] == [
        ("providerIds", None, b"p1"),
        ("providerIds", None, b"p2"),
    ]
    assert [p[1:] for p in parts if p[0] == "audio_sample"] == [
        ("a.mp3", b"AAA"),
        ("b.wav", b"BBB"),
    ]
    assert ("sample_text", None, b"hola") in parts and ("language_code", None, b"es") in parts
    assert voice.warnings is not None


def test_clone_una_sola_muestra_y_validaciones(api: FakeApi, client: VoceaClient) -> None:
    api.post(f"{SPEECH}/voices/clone", httpx.Response(201, json=VOICE))
    client.speech.voices.clone(name="n", audio_sample=b"X", provider_ids=["p"])
    parts = multipart_parts(api.api_requests[-1])
    assert [p[0] for p in parts] == ["name", "providerIds", "audio_sample"]
    with pytest.raises(ValueError):
        client.speech.voices.clone(name="n", audio_sample=b"X", provider_ids=[])
    with pytest.raises(ValueError):
        client.speech.voices.clone(name="n", audio_sample=[b"x"] * 21, provider_ids=["p"])
    with pytest.raises(ValueError):
        client.speech.voices.clone(name="n", audio_sample=[], provider_ids=["p"])


def test_voices_escritura(api: FakeApi, client: VoceaClient) -> None:
    api.route("PATCH", f"{SPEECH}/voices/v1", VOICE)
    api.route("PATCH", f"{SPEECH}/voices/v1/metadata", VOICE)
    api.route("PATCH", f"{SPEECH}/voices/v1/providers", VOICE)
    api.post(f"{SPEECH}/voices/v1/favorite", {"isFavorited": False})
    api.route("DELETE", f"{SPEECH}/voices/v1", httpx.Response(204))
    client.speech.voices.update("v1", name="Nuevo")
    assert body_of(api.api_requests[-1]) == {"name": "Nuevo"}
    client.speech.voices.update_metadata(
        "v1", country_id="c", new_country_name="Atlantis", age_range="young", new_region_name="R"
    )
    assert body_of(api.api_requests[-1]) == {
        "countryId": "c",
        "newCountryName": "Atlantis",
        "ageRange": "young",
        "newRegionName": "R",
    }
    client.speech.voices.update_providers("v1", {"p1": True, "p2": False})
    assert body_of(api.api_requests[-1]) == {"providers": {"p1": True, "p2": False}}
    fav = client.speech.voices.toggle_favorite("v1")
    assert fav.is_favorited is False and api.api_requests[-1].content == b""
    assert client.speech.voices.delete("v1") is None


def test_update_metadata_sin_campos(api: FakeApi, client: VoceaClient) -> None:
    with pytest.raises(ValueError):
        client.speech.voices.update_metadata("v1")
    assert api.requests == []


# -- catálogo ---------------------------------------------------------------


def test_models(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{SPEECH}/tts-models",
        [
            {
                "id": "m1",
                "name": "Std",
                "description": None,
                "providerId": "p1",
                "maxCharacters": 2000,
                "isActive": True,
                "sortOrder": 1,
                "createdAt": "z",
                "pricePerMillionUsd": 5,
            }
        ],
    )
    api.get(
        f"{SPEECH}/tts-models/m1",
        {
            "id": "m1",
            "name": "Std",
            "description": None,
            "isActive": True,
            "sortOrder": 1,
            "createdAt": "z",
        },
    )
    api.get(f"{SPEECH}/tts-models/languages", [{"code": "es", "name": "Español"}])
    api.get(f"{SPEECH}/tts-models/languages/lite", [{"code": "en", "name": "English"}])
    api.get(f"{SPEECH}/tts-models/config", {"full": True, "lite": False})
    (item,) = client.speech.models.list()
    assert (
        item.provider_id == "p1" and item.max_characters == 2000 and item.price_per_million_usd == 5
    )
    assert client.speech.models.get("m1").is_active is True
    assert client.speech.models.languages()[0].name == "Español"
    assert client.speech.models.lite_languages()[0].code == "en"
    cfg = client.speech.models.config()
    assert (cfg.full, cfg.lite) == (True, False)


def test_providers_y_countries(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{SPEECH}/providers",
        [{"id": "p1", "name": "inworld", "label": "Standard", "description": "d"}],
    )
    api.get(
        f"{SPEECH}/countries", [{"id": "c1", "code": "CO", "name": "Colombia", "isActive": True}]
    )
    api.get(
        f"{SPEECH}/countries/c1/regions",
        [{"id": "r1", "countryId": "c1", "name": "Antioquia", "isActive": True}],
    )
    assert client.speech.providers.list()[0].label == "Standard"
    assert client.speech.countries.list()[0].is_active is True
    (region,) = client.speech.countries.regions("c1")
    assert region.country_id == "c1" and region.name == "Antioquia"


def test_ids_con_caracteres_raros_se_escapan(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/audios/..%2F..%2Fx", AUDIO)
    client.speech.audios.get("../../x")


# -- expressive ----------------------------------------------------------------


def test_expressive_proveedor_fishaudio(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{SPEECH}/providers",
        [{"id": "p4", "name": "fishaudio", "label": "Expressive", "description": "d"}],
    )
    (provider,) = client.speech.providers.list()
    assert (provider.name, provider.label) == ("fishaudio", "Expressive")


def test_expressive_generate_envia_los_corchetes_sin_advanced_params(
    api: FakeApi, client: VoceaClient
) -> None:
    api.post(f"{SPEECH}/audios/generate", AUDIO)
    text = "[emocionado] Hola [susurrando] adiós"
    client.speech.audios.generate(text=text, language_code="es", provider_voice_id="pv1")
    sent = json.loads(api.last("POST", f"{SPEECH}/audios/generate").content)
    assert sent == {"text": text, "language_code": "es", "provider_voice_id": "pv1"}


# -- params --------------------------------------------------------------------


def test_params_por_calidad() -> None:
    assert standard_params() == {"expressiveness": 50}
    assert premium_params(pitch=-3, volume=80, emotion="happy") == {
        "pitch": -3,
        "volume": 80,
        "emotion": "happy",
    }
    assert studio_params(10, 20, 30) == {"stability": 10, "clarity": 20, "style": 30}


@pytest.mark.parametrize(
    "call",
    [
        lambda: standard_params(101),
        lambda: standard_params(-1),
        lambda: standard_params(5.5),  # type: ignore[arg-type]
        lambda: premium_params(pitch=13),
        lambda: premium_params(pitch=-13),
        lambda: premium_params(emotion="furious"),
        lambda: studio_params(stability=True),  # type: ignore[arg-type]
        lambda: studio_params(clarity=101),
    ],
)
def test_params_fuera_de_rango(call: Any) -> None:
    with pytest.raises(ValueError):
        call()
