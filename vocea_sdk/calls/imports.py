from __future__ import annotations

import json as jsonlib
from typing import List, Mapping

from .._http import Transport
from .._models import model_list
from .._upload import Upload, normalize_upload
from .models import CallsImport
from .reference import q, ws_path


class ImportsResource:
    """Importación de pedidos por CSV (`calls:write` para crear, `calls:read`)."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def create(
        self,
        workspace_id: str,
        campaign_id: str,
        *,
        file: Upload,
        data_declaration: Mapping[str, object],
        mapping: Mapping[str, object] | None = None,
        timeout: float | None = None,
    ) -> CallsImport:
        """Sube un CSV (≤5 MiB, ≤50 000 filas). `mapping` asigna columnas
        (`{"phone": "Teléfono", "external_id": "Pedido", "variables": {...}}`);
        `data_declaration` es obligatorio y no se rellena solo. Sin
        `Idempotency-Key`: no se reintenta tras enviar."""
        name, content, ctype = normalize_upload(
            file, default_name="import.csv", default_type="text/csv"
        )
        form = {"data_declaration": jsonlib.dumps(dict(data_declaration))}
        if mapping is not None:
            form["mapping"] = jsonlib.dumps(dict(mapping))
        data = self._t.request(
            "calls",
            "POST",
            ws_path(workspace_id, f"/campaigns/{q(campaign_id)}/import"),
            data=form,
            files=[("file", (name, content, ctype))],
            timeout=timeout,
        )
        return CallsImport.from_dict(data)

    def list(
        self,
        workspace_id: str,
        campaign_id: str,
        *,
        limit: int | None = None,
        timeout: float | None = None,
    ) -> List[CallsImport]:
        data = self._t.request(
            "calls",
            "GET",
            ws_path(workspace_id, f"/campaigns/{q(campaign_id)}/import"),
            query={"limit": limit},
            timeout=timeout,
        )
        return model_list(CallsImport, data, "imports")

    def get(
        self,
        workspace_id: str,
        campaign_id: str,
        batch_id: str,
        *,
        timeout: float | None = None,
    ) -> CallsImport:
        data = self._t.request(
            "calls",
            "GET",
            ws_path(workspace_id, f"/campaigns/{q(campaign_id)}/import/{q(batch_id)}"),
            timeout=timeout,
        )
        return CallsImport.from_dict(data)
