"""Verificación de los webhooks de Calls (sin red y sin cliente).

Calls firma cada entrega:

    firma = hex(HMAC-SHA256(secreto, timestamp + "." + cuerpo_crudo))
    X-Vocea-Timestamp: segundos Unix del intento
    X-Vocea-Signature: "v1=<hex>"  o, durante una rotación, "v1=<nueva>,v1=<anterior>"

`payload` tiene que ser el cuerpo CRUDO, sin reserializar (Flask:
`request.get_data()`). Deduplica por `event.id` y responde `2xx` en menos de
10 s; el SDK no lo hace por ti.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from dataclasses import dataclass
from typing import Any, Mapping

from ._models import Model
from .errors import VoceaWebhookVerificationError

__all__ = ["CallsWebhookEvent", "EVENT_TYPES", "verify"]

# Para autocompletar; `type` es una cadena abierta.
EVENT_TYPES = (
    "call.started",
    "call.ended",
    "call.analysis_ready",
    "call.recording_ready",
    "order.updated",
    "campaign.paused",
    "campaign.completed",
    "data.changed",
    "callback.scheduled",
    "webhook.test",
)

_TIMESTAMP = re.compile(r"^\d{1,12}$")
_V1 = re.compile(r"^v1=([0-9a-f]{64})$")


@dataclass
class CallsWebhookEvent(Model):
    id: str
    type: str
    created_at: str
    workspace_id: str
    data: dict[str, Any]


def _header(headers: Mapping[str, str], name: str) -> str | None:
    wanted = name.lower()
    for key, value in headers.items():
        if key.lower() == wanted:
            return value
    return None


def verify(
    payload: bytes | str,
    headers: Mapping[str, str],
    secret: str,
    *,
    tolerance_seconds: float = 300,
    now: float | None = None,
) -> CallsWebhookEvent:
    """Verifica la firma y devuelve el evento.

    Raises:
        VoceaWebhookVerificationError: cabecera ausente o malformada, marca de
            tiempo fuera de tolerancia, ninguna firma coincide o cuerpo que no
            es un evento JSON. El mensaje nunca incluye el secreto.
    """
    timestamp = _header(headers, "X-Vocea-Timestamp")
    if timestamp is None or not _TIMESTAMP.fullmatch(timestamp):
        raise VoceaWebhookVerificationError(
            "falta X-Vocea-Timestamp o no es un entero de hasta 12 dígitos"
        )
    current = time.time() if now is None else now
    if abs(current - int(timestamp)) > tolerance_seconds:
        raise VoceaWebhookVerificationError("marca de tiempo fuera de tolerancia")
    signature_header = _header(headers, "X-Vocea-Signature")
    if signature_header is None:
        raise VoceaWebhookVerificationError("falta la cabecera X-Vocea-Signature")
    body = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
    expected = hmac.new(
        secret.encode("utf-8"), timestamp.encode("ascii") + b"." + body, hashlib.sha256
    ).hexdigest()
    matched = False
    for part in signature_header.split(","):
        found = _V1.fullmatch(part.strip())
        # Sin cortocircuito: todas las candidatas se comparan en tiempo constante.
        if found and hmac.compare_digest(found.group(1), expected):
            matched = True
    if not matched:
        raise VoceaWebhookVerificationError("la firma no coincide")
    try:
        data = json.loads(body)
    except ValueError as exc:
        raise VoceaWebhookVerificationError("el cuerpo no es JSON válido") from exc
    if not isinstance(data, dict):
        raise VoceaWebhookVerificationError("el cuerpo no es un evento (objeto JSON)")
    return CallsWebhookEvent.from_dict(data)
