from __future__ import annotations

import uuid
from typing import Iterator, Mapping

from .._http import Transport
from .._pagination import paginate_offset
from .._unset import UNSET, Unset, drop_unset
from .models import CallsCall, CallsCallCreated, CallsCallDetail, CallsCallPage, CallsRecordingLink
from .reference import q, ws_path


class CallsResource:
    """Llamadas (`calls:read`; crear y cancelar piden `calls:write`; la
    grabación, `calls:recordings.read`)."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def list(
        self,
        workspace_id: str,
        *,
        limit: int | None = None,
        offset: int | None = None,
        timeout: float | None = None,
    ) -> CallsCallPage:
        data = self._t.request(
            "calls",
            "GET",
            ws_path(workspace_id, "/calls"),
            query={"limit": limit, "offset": offset},
            timeout=timeout,
        )
        return CallsCallPage.from_dict(data)

    def list_all(self, workspace_id: str, *, limit: int = 100) -> Iterator[CallsCall]:
        def fetch(offset: int, size: int):  # type: ignore[no-untyped-def]
            p = self.list(workspace_id, limit=size, offset=offset)
            return p.calls, p.total, p.limit

        return paginate_offset(fetch, limit)

    def get(
        self, workspace_id: str, call_id: str, *, timeout: float | None = None
    ) -> CallsCallDetail:
        """Detalle. El contenido (turnos, variables…) exige además
        `calls:transcripts.read`."""
        data = self._t.request(
            "calls", "GET", ws_path(workspace_id, f"/calls/{q(call_id)}"), timeout=timeout
        )
        return CallsCallDetail.from_dict(data)

    def create(
        self,
        workspace_id: str,
        *,
        agent_id: str,
        to: str,
        authorized: bool,
        from_number_id: str | None | Unset = UNSET,
        variables: Mapping[str, str] | Unset = UNSET,
        schedule: Mapping[str, str] | None | Unset = UNSET,
        idempotency_key: str | None = None,
        timeout: float | None = None,
    ) -> CallsCallCreated:
        """Llama a una persona de verdad y gasta saldo.

        `authorized` es obligatorio y el SDK no lo rellena: es la confirmación
        de que la persona autorizó la llamada (debe ser `True`). Con `schedule`
        (`{"local_date": "YYYY-MM-DD", "local_time": "HH:MM"}`) la llamada se
        programa. `from_number_id=None` es «automático». Se envía una
        `Idempotency-Key` (la tuya o un UUID v4 generado) y es la misma en todos
        los reintentos; vuelve en `idempotency_key`, y `replayed` dice si la API
        devolvió una llamada ya creada.
        """
        key = idempotency_key or str(uuid.uuid4())
        body = drop_unset(
            agent_id=agent_id,
            to=to,
            authorized=authorized,
            from_number_id=from_number_id,
            variables=variables,
            schedule=schedule,
        )
        data, headers = self._t.request_full(
            "calls",
            "POST",
            ws_path(workspace_id, "/calls"),
            json=body,
            idempotency_key=key,
            timeout=timeout,
        )
        result = CallsCallCreated.from_dict(data)
        result.idempotency_key = key
        result.replayed = headers.get("idempotency-replayed", "").lower() == "true"
        return result

    def cancel(
        self, workspace_id: str, call_id: str, *, timeout: float | None = None
    ) -> CallsCallCreated:
        data = self._t.request(
            "calls",
            "POST",
            ws_path(workspace_id, f"/calls/{q(call_id)}/cancel"),
            timeout=timeout,
        )
        result = CallsCallCreated.from_dict(data)
        result.replayed = False
        return result

    def get_recording(
        self,
        workspace_id: str,
        call_id: str,
        *,
        download: bool = False,
        timeout: float | None = None,
    ) -> CallsRecordingLink:
        """Enlace firmado (10 min por omisión) a la grabación; no se guarda.

        Pendiente en la API: hoy toda clave recibe `403 forbidden` aquí.
        """
        data = self._t.request(
            "calls",
            "GET",
            ws_path(workspace_id, f"/calls/{q(call_id)}/recording"),
            query={"download": "1" if download else None},
            timeout=timeout,
        )
        return CallsRecordingLink.from_dict(data)
