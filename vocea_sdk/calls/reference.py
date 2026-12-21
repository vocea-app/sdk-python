"""Datos de referencia de Calls: declaración de datos, plantillas, países,
espacios de trabajo, voces, métricas, números y horario."""

from __future__ import annotations

from typing import Any, List, Mapping, Sequence
from urllib.parse import quote

from .._http import Transport
from .._models import model_list
from .._unset import UNSET, Unset, drop_unset
from .models import (
    CallsAgent,
    CallsCallerIds,
    CallsCallSchedule,
    CallsCountry,
    CallsMetrics,
    CallsTemplate,
    CallsVoice,
    CallsWorkspace,
    CallsWorkspaceSummary,
)


def q(value: str) -> str:
    """Escapa un id para ir dentro de una ruta."""
    return quote(value, safe="")


def ws_path(workspace_id: str, suffix: str = "") -> str:
    return f"/workspaces/{q(workspace_id)}{suffix}"


class TemplatesResource:
    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def list(self, *, timeout: float | None = None) -> List[CallsTemplate]:
        data = self._t.request("calls", "GET", "/templates", timeout=timeout)
        return model_list(CallsTemplate, data, "templates")


class CountriesResource:
    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def list(self, *, timeout: float | None = None) -> List[CallsCountry]:
        data = self._t.request("calls", "GET", "/countries", timeout=timeout)
        return model_list(CallsCountry, data, "countries")


class WorkspacesResource:
    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def list(self, *, timeout: float | None = None) -> List[CallsWorkspaceSummary]:
        data = self._t.request("calls", "GET", "/workspaces", timeout=timeout)
        return model_list(CallsWorkspaceSummary, data, "workspaces")

    def get(self, workspace_id: str, *, timeout: float | None = None) -> CallsWorkspace:
        data = self._t.request("calls", "GET", ws_path(workspace_id), timeout=timeout)
        return CallsWorkspace.from_dict(data)


class AgentsResource:
    """Agentes de voz (`calls:read`; crear, reemplazar y borrar piden `calls:write`)."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def list(self, workspace_id: str, *, timeout: float | None = None) -> List[CallsAgent]:
        data = self._t.request("calls", "GET", ws_path(workspace_id, "/agents"), timeout=timeout)
        return model_list(CallsAgent, data, "agents")

    def get(self, workspace_id: str, agent_id: str, *, timeout: float | None = None) -> CallsAgent:
        data = self._t.request(
            "calls", "GET", ws_path(workspace_id, f"/agents/{q(agent_id)}"), timeout=timeout
        )
        return CallsAgent.from_dict(data)

    def create(
        self,
        workspace_id: str,
        *,
        name: str,
        voice_id: str,
        prompt: str | Unset = UNSET,
        backup_voice_id: str | None | Unset = UNSET,
        tools: Sequence[str] | Unset = UNSET,
        sample_variables: Mapping[str, str] | Unset = UNSET,
        max_duration_s: int | Unset = UNSET,
        speaking_rate: float | Unset = UNSET,
        capture_fields: Sequence[Mapping[str, Any]] | Unset = UNSET,
        analysis_fields: Sequence[Mapping[str, Any]] | Unset = UNSET,
        template_id: str | None | Unset = UNSET,
        timeout: float | None = None,
    ) -> CallsAgent:
        """Crea un agente. `tools` ∈ `confirmar_pedido`, `modificar_dato`,
        `cancelar_pedido`, `colgar`, `transferir_a_asesor`. `variable_settings`
        no existe: una clave que lo mande recibe `403 owner_only`."""
        body = drop_unset(
            name=name,
            prompt=prompt,
            voice_id=voice_id,
            backup_voice_id=backup_voice_id,
            tools=tools,
            sample_variables=sample_variables,
            max_duration_s=max_duration_s,
            speaking_rate=speaking_rate,
            capture_fields=capture_fields,
            analysis_fields=analysis_fields,
            template_id=template_id,
        )
        data = self._t.request(
            "calls", "POST", ws_path(workspace_id, "/agents"), json=body, timeout=timeout
        )
        return CallsAgent.from_dict(data)

    def replace(
        self,
        workspace_id: str,
        agent_id: str,
        *,
        name: str,
        voice_id: str,
        prompt: str | Unset = UNSET,
        backup_voice_id: str | None | Unset = UNSET,
        tools: Sequence[str] | Unset = UNSET,
        sample_variables: Mapping[str, str] | Unset = UNSET,
        max_duration_s: int | Unset = UNSET,
        speaking_rate: float | Unset = UNSET,
        capture_fields: Sequence[Mapping[str, Any]] | Unset = UNSET,
        analysis_fields: Sequence[Mapping[str, Any]] | Unset = UNSET,
        template_id: str | None | Unset = UNSET,
        timeout: float | None = None,
    ) -> CallsAgent:
        """`PUT`: reemplazo completo. Lo que no se pasa vuelve a su valor por
        omisión; pasa todos los campos que quieras conservar."""
        body = drop_unset(
            name=name,
            prompt=prompt,
            voice_id=voice_id,
            backup_voice_id=backup_voice_id,
            tools=tools,
            sample_variables=sample_variables,
            max_duration_s=max_duration_s,
            speaking_rate=speaking_rate,
            capture_fields=capture_fields,
            analysis_fields=analysis_fields,
            template_id=template_id,
        )
        data = self._t.request(
            "calls",
            "PUT",
            ws_path(workspace_id, f"/agents/{q(agent_id)}"),
            json=body,
            timeout=timeout,
        )
        return CallsAgent.from_dict(data)

    def delete(self, workspace_id: str, agent_id: str, *, timeout: float | None = None) -> None:
        """Borra un agente (`409 agent_in_use` si lo usa una campaña)."""
        self._t.request(
            "calls",
            "DELETE",
            ws_path(workspace_id, f"/agents/{q(agent_id)}"),
            timeout=timeout,
        )


class VoicesResource:
    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def list(self, workspace_id: str, *, timeout: float | None = None) -> List[CallsVoice]:
        data = self._t.request("calls", "GET", ws_path(workspace_id, "/voices"), timeout=timeout)
        return model_list(CallsVoice, data, "voices")


class MetricsResource:
    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def get(
        self,
        workspace_id: str,
        *,
        from_: str | None = None,
        to: str | None = None,
        tz: str | None = None,
        timeout: float | None = None,
    ) -> CallsMetrics:
        """Métricas del espacio. `from_`/`to` en `YYYY-MM-DD`, `tz` IANA; por
        omisión los últimos 30 días UTC (máximo 366)."""
        data = self._t.request(
            "calls",
            "GET",
            ws_path(workspace_id, "/metrics"),
            query={"from": from_, "to": to, "tz": tz},
            timeout=timeout,
        )
        return CallsMetrics.from_dict(data)


class CallerIdsResource:
    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def get(self, workspace_id: str, *, timeout: float | None = None) -> CallsCallerIds:
        data = self._t.request(
            "calls", "GET", ws_path(workspace_id, "/caller-ids"), timeout=timeout
        )
        return CallsCallerIds.from_dict(data)


class ScheduleResource:
    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def get(self, workspace_id: str, *, timeout: float | None = None) -> CallsCallSchedule:
        data = self._t.request(
            "calls", "GET", ws_path(workspace_id, "/call-schedule"), timeout=timeout
        )
        return CallsCallSchedule.from_dict(data)
