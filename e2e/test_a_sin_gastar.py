"""A. Sin gastar (siempre que haya clave)."""

from __future__ import annotations

import uuid

import pytest
from vocea_sdk import (
    AuthenticationError,
    InsufficientScopeError,
    NotFoundError,
    VoceaClient,
    VoceaProductUnavailableError,
)


def test_descubrimiento(vocea: VoceaClient) -> None:
    codes = {p.code: p.api_base_url for p in vocea.products()}
    assert {"speech", "calls"} <= set(codes)
    for code in ("speech", "calls"):
        assert codes[code].startswith("https://") and codes[code].endswith("/api/v1")
    if "qa-account" in vocea._transport.account_url:
        assert codes["speech"].startswith("https://qa-") and codes["calls"].startswith(
            "https://qa-"
        )


def test_cuenta(vocea: VoceaClient) -> None:
    me = vocea.account.me()
    assert len(me.organizations) == 1 and me.needs_organization is False
    org = vocea.account.organization_id()
    assert org == me.active_organization_id
    wallet = vocea.account.wallet.get()
    assert wallet.currency == "USD" and isinstance(wallet.available_usd, str)
    vocea.account.wallet.list_transactions(page_size=5)
    vocea.account.wallet.list_holds()
    vocea.account.wallet.list_workspaces()
    assert vocea.account.billing.list_packages()


def test_speech_lecturas(vocea: VoceaClient) -> None:
    s = vocea.speech
    models = s.models.list()
    assert models
    s.models.get(models[0].id)
    s.models.languages()
    s.models.lite_languages()
    s.models.config()
    assert s.providers.list()
    countries = s.countries.list()
    if countries:
        s.countries.regions(countries[0].id)
    s.voices.list(limit=5)
    s.voices.list_public(limit=5)
    assert s.voices.explore(limit=5).items
    s.audios.list(limit=5)
    s.stt.list_transcriptions(limit=5)


def test_calls_lecturas(vocea: VoceaClient) -> None:
    c = vocea.calls
    assert c.data_declaration().version
    c.templates.list()
    assert c.countries.list()
    c.workspaces.list()


def test_calls_lecturas_del_espacio(vocea: VoceaClient, workspace_id: str) -> None:
    c = vocea.calls
    ws = workspace_id
    assert c.workspaces.get(ws).id == ws
    c.agents.list(ws)
    c.voices.list(ws)
    c.metrics.get(ws)
    c.caller_ids.get(ws)
    c.schedule.get(ws)
    page = c.calls.list(ws, limit=5)
    if page.calls:
        c.calls.get(ws, page.calls[0].id)
    c.campaigns.list(ws)
    c.callbacks.list(ws)
    c.callbacks.pending_by_schedule(ws)
    c.notes.list(ws)


def test_clave_inventada_es_401() -> None:
    fake = "vca_" + "0" * 64
    with VoceaClient(api_key=fake, max_retries=0) as client:
        with pytest.raises(AuthenticationError):
            client.account.me()  # una sola petición: no gastar el cupo de fallos por IP


def test_clave_limitada(limited_key: str) -> None:
    with VoceaClient(api_key=limited_key, max_retries=0) as client:
        with pytest.raises(InsufficientScopeError) as info:
            client.speech.audios.generate(text="x", language_code="es", voice_id=str(uuid.uuid4()))
        assert info.value.required_scope == "speech:generate"
        with pytest.raises(InsufficientScopeError) as info2:
            client.account.wallet.get()
        assert info2.value.required_scope == "account:wallet.read"


def test_audio_inexistente(vocea: VoceaClient) -> None:
    with pytest.raises(NotFoundError):
        vocea.speech.audios.get(str(uuid.uuid4()))


def test_producto_inexistente(vocea: VoceaClient) -> None:
    with pytest.raises(VoceaProductUnavailableError):
        vocea.request("nope", "GET", "/x")
