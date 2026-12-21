from __future__ import annotations

import dataclasses

import pytest
from vocea_sdk import SpeechAudio, SpeechVoice
from vocea_sdk._naming import camel_to_snake
from vocea_sdk._upload import normalize_upload, normalize_uploads
from vocea_sdk.account.models import AccountMe
from vocea_sdk.calls.models import CallsMetrics, CallsWorkspaceSummary


@pytest.mark.parametrize(
    ("wire", "py"),
    [
        ("textContent", "text_content"),
        ("pricePerMillionUsd", "price_per_million_usd"),
        ("isFavorited", "is_favorited"),
        ("ttsModelId", "tts_model_id"),
        ("balanceConsumed", "balance_consumed"),
        ("already_snake", "already_snake"),
        ("id", "id"),
        ("created_at", "created_at"),
    ],
)
def test_camel_a_snake(wire: str, py: str) -> None:
    assert camel_to_snake(wire) == py


def test_modelo_tolera_campos_de_mas_y_conserva_raw() -> None:
    audio = SpeechAudio.from_dict({"id": "a", "textContent": "hola", "futuro": {"x": 1}})
    assert audio.text_content == "hola"
    assert audio.raw == {"id": "a", "textContent": "hola", "futuro": {"x": 1}}
    assert not hasattr(audio, "futuro")


def test_campos_que_faltan_quedan_en_none_y_no_es_error() -> None:
    audio = SpeechAudio.from_dict({"id": "a"})
    assert audio.audio_url is None and audio.balance_consumed is None


def test_raw_no_entra_en_eq_ni_en_repr() -> None:
    a = SpeechAudio.from_dict({"id": "a", "extra": 1})
    b = SpeechAudio.from_dict({"id": "a", "extra": 2})
    assert a == b
    assert "extra" not in repr(a) and "raw" not in repr(a)


def test_los_mapas_libres_no_se_convierten() -> None:
    me = AccountMe.from_dict({"id": "u", "terms": {"accepted_version": "1"}})
    assert me.terms.accepted_version == "1"
    tx_params = {"someKey": 1}
    from vocea_sdk import AccountTransaction

    assert AccountTransaction.from_dict({"description_params": tx_params}).description_params == {
        "someKey": 1
    }


def test_anidados_nulos_o_ausentes() -> None:
    v = SpeechVoice.from_dict({"id": "v", "country": None, "providers": None})
    assert v.country is None and v.providers is None and v.warnings is None


def test_palabra_reservada_from() -> None:
    m = CallsMetrics.from_dict({"from": "2026-01-01", "to": "2026-01-31"})
    assert m.from_ == "2026-01-01" and m.to == "2026-01-31"


def test_herencia_de_modelos() -> None:
    ws = CallsWorkspaceSummary.from_dict({"id": "w", "agent_count": 3, "country": {"code": "CO"}})
    assert ws.agent_count == 3 and ws.country.code == "CO"


def test_son_dataclasses_mutables() -> None:
    audio = SpeechAudio.from_dict({"id": "a"})
    assert dataclasses.is_dataclass(audio)
    audio.id = "b"
    assert audio.id == "b"


# -- subidas ----------------------------------------------------------------------


def test_upload_formas(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import io

    f = tmp_path / "voz.wav"
    f.write_bytes(b"WAV")
    assert normalize_upload(b"x") == ("audio", b"x", "application/octet-stream")
    assert normalize_upload(bytearray(b"x"))[1] == b"x"
    assert (
        normalize_upload(str(f)) == ("voz.wav", b"WAV", "audio/x-wav")
        or normalize_upload(f)[0] == "voz.wav"
    )
    assert normalize_upload(f)[:2] == ("voz.wav", b"WAV")
    assert normalize_upload(("a.mp3", b"1")) == ("a.mp3", b"1", "audio/mpeg")
    assert normalize_upload(("a.bin", io.BytesIO(b"2"), "x/y")) == ("a.bin", b"2", "x/y")
    with f.open("rb") as fh:
        assert normalize_upload(fh)[:2] == ("voz.wav", b"WAV")
    assert normalize_upload(b"c", default_name="import.csv", default_type="text/csv")[2:] == (
        "text/csv",
    )


def test_upload_tipos_invalidos() -> None:
    import io

    with pytest.raises(TypeError):
        normalize_upload(123)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        normalize_upload(io.StringIO("texto"))  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        normalize_upload(("a", b"x", "t", "extra"))  # type: ignore[arg-type]


def test_normalize_uploads_lista_o_una() -> None:
    assert len(normalize_uploads([b"a", b"b"])) == 2
    assert len(normalize_uploads(("x.mp3", b"a"))) == 1
    assert len(normalize_uploads(b"a")) == 1
