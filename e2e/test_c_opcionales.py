"""C. Opcionales y explícitos."""

from __future__ import annotations

import os
import uuid

import pytest
from vocea_sdk import PermissionDeniedError, VoceaClient


@pytest.mark.skipif(not os.environ.get("VOCEA_E2E_CALL_TO"), reason="sin VOCEA_E2E_CALL_TO")
def test_llamada_real_idempotente(vocea: VoceaClient, workspace_id: str, spend: None) -> None:
    """Una llamada REAL a VOCEA_E2E_CALL_TO (el número del dueño); gasta un minuto."""
    c = vocea.calls
    voices = c.voices.list(workspace_id)
    agent = c.agents.create(
        workspace_id,
        name=f"sdk-e2e-call-{uuid.uuid4().hex[:6]}",
        voice_id=voices[0].id,
        prompt="Saluda, di que es una prueba del SDK y cuelga.",
        max_duration_s=60,
    )
    key = f"sdk-e2e-call-{uuid.uuid4()}"
    to = os.environ["VOCEA_E2E_CALL_TO"]
    first = c.calls.create(
        workspace_id, agent_id=agent.id, to=to, authorized=True, idempotency_key=key
    )
    again = c.calls.create(
        workspace_id, agent_id=agent.id, to=to, authorized=True, idempotency_key=key
    )
    assert first.replayed is False and again.replayed is True and again.id == first.id
    assert c.calls.get(workspace_id, first.id).id == first.id


@pytest.mark.skipif(os.environ.get("VOCEA_E2E_CHECKOUT") != "1", reason="sin VOCEA_E2E_CHECKOUT=1")
def test_checkout(vocea: VoceaClient) -> None:
    package = vocea.account.billing.list_packages()[0]
    checkout = vocea.account.billing.create_checkout(package.id)
    assert checkout.checkout_url.startswith("https://")


def test_grabacion(vocea: VoceaClient, workspace_id: str) -> None:
    """Hoy se espera 403 (P1: la clave entra como operador y las grabaciones piden
    owner). Cuando Calls lo arregle, debe dar `{url, expires_at}`."""
    page = vocea.calls.calls.list(workspace_id, limit=25)
    call = next((c for c in page.calls if c.has_recording), None)
    if call is None:
        pytest.skip("no hay una llamada con grabación")
    try:
        link = vocea.calls.calls.get_recording(workspace_id, call.id)
    except PermissionDeniedError:
        return  # pendiente en la API (P1)
    assert link.url.startswith("https://") and link.expires_at
