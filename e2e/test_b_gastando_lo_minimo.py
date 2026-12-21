"""B. Gastando lo mínimo (VOCEA_E2E_SPEND=1) y limpiando lo que crea.

Nunca aquí: campaigns.start/resume, calls.create, imports.create, voices.clone,
billing.create_checkout (salvo los casos opcionales de test_c_opcionales.py).
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from vocea_sdk import BadRequestError, VoceaClient

pytestmark = pytest.mark.usefixtures("spend")


def _inworld_voice(vocea: VoceaClient) -> str:
    for voice in vocea.speech.voices.explore(language_code="es", limit=100).items:
        if voice.source == "provider" and voice.provider_name == "inworld":
            return voice.id
    pytest.skip("no hay voz de calidad standard (inworld) en el catálogo")


def test_generar_descargar_transcribir(vocea: VoceaClient) -> None:
    started = datetime.now(timezone.utc) - timedelta(seconds=30)
    audio = vocea.speech.audios.generate(
        text="Hola.", language_code="es", provider_voice_id=_inworld_voice(vocea)
    )
    try:
        assert audio.balance_consumed and audio.balance_consumed > 0
        assert vocea.speech.audios.get(audio.id).id == audio.id
        data = vocea.speech.audios.download(audio.id)
        assert len(data) > 0
        result = vocea.speech.stt.transcribe(data, language="es-ES")
        assert isinstance(result.transcript, str)
        newest = vocea.speech.stt.list_transcriptions(limit=5).items
        if newest:
            vocea.speech.stt.delete_transcription(newest[0].id)
        txs = vocea.account.wallet.list_transactions(
            product="speech", type="consumption", page_size=5
        ).items
        assert any(
            datetime.fromisoformat(t.created_at.replace("Z", "+00:00")) >= started for t in txs
        )
    finally:
        vocea.speech.audios.delete(audio.id)


def test_calls_agente_campana_y_pedido_sin_llamar_a_nadie(
    vocea: VoceaClient, workspace_id: str
) -> None:
    c = vocea.calls
    declaration = c.data_declaration()
    voices = c.voices.list(workspace_id)
    assert voices, "el espacio no tiene voces"
    name = f"sdk-e2e-{uuid.uuid4().hex[:8]}"
    agent = campaign = None
    skipped: str | None = None
    try:
        agent = c.agents.create(
            workspace_id,
            name=name,
            voice_id=voices[0].id,
            prompt="Agente de prueba del SDK. No llamar a nadie.",
            max_duration_s=60,
        )
        assert c.agents.get(workspace_id, agent.id).name == name
        agent = c.agents.replace(
            workspace_id, agent.id, name=name, voice_id=voices[0].id, max_duration_s=60
        )
        campaign = c.campaigns.create(workspace_id, name=name, agent_id=agent.id)
        assert campaign.status == "draft"
        order = {
            "external_id": f"e2e-{uuid.uuid4().hex[:8]}",
            "phone": os.environ.get("VOCEA_E2E_ORDER_PHONE", "+573000000000"),
        }
        key = f"sdk-e2e-{uuid.uuid4()}"
        acceptance = {"accepted": True, "version": declaration.version}
        try:
            first = c.orders.create(
                workspace_id,
                campaign.id,
                orders=[order],
                data_declaration=acceptance,
                idempotency_key=key,
            )
        except BadRequestError as exc:
            if exc.code.startswith("workspace_responsibility"):
                skipped = (
                    f"{exc.code}: el dueño debe aceptar la responsabilidad del espacio en la web"
                )
            else:
                raise
        else:
            assert first.replayed is False
            again = c.orders.create(
                workspace_id,
                campaign.id,
                orders=[order],
                data_declaration=acceptance,
                idempotency_key=key,
            )
            assert again.replayed is True
            assert c.orders.list(workspace_id, campaign.id).orders
    finally:
        if campaign is not None:
            c.campaigns.delete(workspace_id, campaign.id)
        if agent is not None:
            c.agents.delete(workspace_id, agent.id)
    if skipped:
        pytest.skip(skipped)
